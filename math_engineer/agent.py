"""A small, evidence-first local programmer workflow. No generated code runs on the host."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Protocol

ROOT = Path(__file__).resolve().parent
MAX_BYTES = 512 * 1024
MAX_REPLY = 256 * 1024
PLAN_FILES = ("task.json", "cases.json", "sources.json", "design.json", "system.txt", "plan-meta.json")
MODES = ("plain", "prompt", "rag")
PLAIN_SYSTEM = "Ты программист Python. Выполни контракт задачи. Не выдумывай источники или результаты испытаний. Код только solve, без I/O, сети и побочных эффектов. Возвращай JSON заданной структуры."
DESIGN_FIELDS = ("specification", "preconditions", "postconditions", "invariant",
                 "termination", "alternatives", "selected_algorithm", "complexity",
                 "architecture", "requirement_trace", "limitations", "source_ids")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bytes(path: Path) -> bytes:
    with path.open("rb") as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"File too large: {path.name}")
    return data


def read_json(path: Path) -> Any:
    return json.loads(read_bytes(path))


def encode(obj: Any) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def put(path: Path, data: bytes) -> None:
    if len(data) > MAX_BYTES:
        raise ValueError("Artifact too large")
    with path.open("xb") as handle:
        handle.write(data)


def put_json(path: Path, obj: Any) -> None:
    put(path, encode(obj))


def nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def unique_ids(items: list[dict]) -> set[str]:
    ids = [item.get("id") for item in items]
    if not all(nonempty(i) for i in ids) or len(ids) != len(set(ids)):
        raise ValueError("Invalid or duplicate IDs")
    return set(ids)


def validate(task: dict, cases: list) -> None:
    if not isinstance(task, dict) or set(task) != {"id", "title", "query", "signature", "requirements", "constraints"}:
        raise ValueError("Invalid task fields")
    if not all(nonempty(task[k]) for k in ("id", "title", "query", "signature")):
        raise ValueError("Missing task text")
    if not task["signature"].startswith("solve("):
        raise ValueError("MVP expects solve")
    reqs = task["requirements"]
    if not isinstance(reqs, list) or not reqs or len(reqs) > 40 or not all(isinstance(r, dict) and set(r) == {"id", "text"} and nonempty(r["text"]) for r in reqs):
        raise ValueError("Invalid requirements")
    ids = unique_ids(reqs)
    if not isinstance(task["constraints"], list) or not task["constraints"] or not all(nonempty(s) for s in task["constraints"]):
        raise ValueError("Missing constraints")
    if not isinstance(cases, list) or not 1 <= len(cases) <= 30:
        raise ValueError("Expected 1–30 oracle cases")
    coverage = set()
    for case in cases:
        if not isinstance(case, dict) or set(case) != {"id", "requirements", "args", "expected"}:
            raise ValueError("Invalid case fields")
        links = case["requirements"]
        if not isinstance(case["args"], list) or not isinstance(links, list) or not links or not all(nonempty(r) and r in ids for r in links):
            raise ValueError("Invalid case links or args")
        coverage.update(links)
        if len(encode(case)) > 8192:
            raise ValueError("Case exceeds 8 KiB")
    unique_ids(cases)
    if coverage != ids:
        raise ValueError("Uncovered requirement IDs (links alone do not prove coverage)")


def tokens(value: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", value.casefold()))


def retrieve(query: str, cards: list[dict], limit: int = 5) -> list[dict]:
    if not isinstance(cards, list) or len(cards) > 5000 or not all(isinstance(c, dict) for c in cards):
        raise ValueError("Invalid corpus")
    unique_ids(cards)
    wanted = tokens(query)
    scored = []
    for card in cards:
        if card.get("acl") != "public" or card.get("review") != "reviewed":
            continue
        if not all(nonempty(card.get(k)) for k in ("title", "locator", "origin", "keywords", "claim", "limitations")):
            continue
        score = len(wanted & tokens(card["keywords"] + " " + card["title"]))
        if score:
            projected = {k: card[k] for k in ("id", "title", "locator", "origin", "keywords", "claim", "limitations", "acl", "review")}
            if len(encode(projected)) <= 4096:
                scored.append((-score, card["id"], projected))
    return [item[2] for item in sorted(scored)[:limit]]


class Brain(Protocol):
    name: str
    def design(self, payload: dict) -> dict: ...
    def code(self, payload: dict) -> dict: ...


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Redirect denied")


class Ollama:
    def __init__(self, model: str):
        if not re.fullmatch(r"[A-Za-z0-9._:/-]{1,100}", model):
            raise ValueError("Invalid model name")
        self.model = model
        self.name = "ollama:" + model
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        self.last_metrics: dict = {}

    def local_json(self, path: str) -> dict:
        if path not in ("/api/tags", "/api/version"):
            raise ValueError("Endpoint denied")
        with self.opener.open("http://127.0.0.1:11434" + path, timeout=15) as response:
            raw = response.read(MAX_REPLY + 1)
        if len(raw) > MAX_REPLY:
            raise ValueError("Metadata response too large")
        return json.loads(raw)

    def identity(self) -> dict:
        name = self.model if ":" in self.model.rsplit("/",1)[-1] else self.model + ":latest"
        records = [m for m in self.local_json("/api/tags")["models"] if m.get("name") == name]
        if len(records) != 1:
            raise ValueError("Model must already be installed and uniquely identified")
        digest = records[0].get("digest", "")
        version = self.local_json("/api/version").get("version")
        if not re.fullmatch(r"(?:sha256:)?[a-f0-9]{64}", digest) or not nonempty(version):
            raise ValueError("Model identity unavailable")
        return {"model":name,"digest":digest.removeprefix("sha256:"),"ollama_version":version,
                "options":{"temperature":0,"num_predict":4096,"num_ctx":8192}}


    def request(self, payload: dict, instruction: str) -> dict:
        system = payload["system"]
        data = {k: v for k, v in payload.items() if k != "system"}
        if len(encode(data)) > 20000:
            raise ValueError("Context exceeds MVP 20 KB budget; reduce task or source cards")
        request = urllib.request.Request(
            "http://127.0.0.1:11434/api/chat",
            data=encode({"model": self.model, "stream": False, "format": "json",
                         "options": {"temperature": 0, "num_predict": 4096, "num_ctx": 8192},
                         "messages": [{"role": "system", "content": system + "\n" + instruction},
                                      {"role": "user", "content": encode(data).decode()}]}),
            headers={"Content-Type": "application/json"}, method="POST")
        with self.opener.open(request, timeout=300) as response:
            raw = response.read(MAX_REPLY + 1)
        if len(raw) > MAX_REPLY:
            raise ValueError("Model response too large")
        answer = json.loads(raw)
        self.last_metrics = {k:answer[k] for k in ("total_duration","load_duration","prompt_eval_count",
                            "prompt_eval_duration","eval_count","eval_duration")
                             if type(answer.get(k)) is int and answer[k]>=0}
        if answer.get("done") is not True:
            raise ValueError("Incomplete model response")
        result = json.loads(answer["message"]["content"])
        if not isinstance(result, dict):
            raise ValueError("Expected JSON object")
        return result

    def design(self, payload: dict) -> dict:
        return self.request(payload, "Return a JSON object with exactly these keys: " + ", ".join(DESIGN_FIELDS) +
                            ". All fields are nonempty strings except source_ids, an array of provided IDs.")

    def code(self, payload: dict) -> dict:
        return self.request(payload, 'Return exactly {"code": "complete Python source"}; no Markdown.')


class Demo:
    """Deterministic, authored fixture; never represents actual LLM output."""
    name = "demo:authored-fixture"

    def design(self, payload: dict) -> dict:
        if payload["task"]["id"] != "LAB-BINARY-001":
            raise ValueError("Demo only supports LAB-BINARY-001")
        return {
            "specification": "Найти min {i: values[i] == target}, иначе -1.",
            "preconditions": "Массив целых чисел не убывает.",
            "postconditions": "Первый индекс совпадения либо -1; вход неизменён.",
            "invariant": "0 <= lo <= hi <= n; элементы с индексом < lo меньше target; с индексом >= hi не меньше target.",
            "termination": "При lo < hi целочисленная неотрицательная мера hi-lo строго уменьшается.",
            "alternatives": "Линейный перебор O(n); библиотечный bisect_left; явный lower_bound для лаборатории.",
            "selected_algorithm": "Lower bound на полуинтервале с последующей проверкой равенства.",
            "complexity": "O(log(n+1)) времени (для n>=1), O(1) дополнительной памяти.",
            "architecture": "Чистая функция solve, без зависимостей.",
            "requirement_trace": "R1: предусловие; R2: минимальность по инварианту; R3: деление интервала.",
            "limitations": "Не проверяется сортировка; доказательство и асимптотика требуют ревью.",
            "source_ids": ["LAB-ASM-01", "PY310-BISECT"],
        }

    def code(self, payload: dict) -> dict:
        if payload["task"]["id"] != "LAB-BINARY-001":
            raise ValueError("Demo only supports LAB-BINARY-001")
        return {"code": """def solve(values: list[int], target: int) -> int:
    lo, hi = 0, len(values)
    while lo < hi:
        mid = lo + (hi - lo) // 2
        if values[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo if lo < len(values) and values[lo] == target else -1
"""}


def check_design(design: dict, cards: list[dict], require_source: bool = True) -> None:
    if not isinstance(design, dict) or set(design) != set(DESIGN_FIELDS):
        raise ValueError("Invalid design fields")
    if not all(nonempty(design[k]) for k in DESIGN_FIELDS if k != "source_ids"):
        raise ValueError("Incomplete design")
    refs = design["source_ids"]
    if not isinstance(refs, list) or (require_source and not refs) or (not require_source and refs) or not all(nonempty(r) and r in {c["id"] for c in cards} for r in refs):
        raise ValueError("SOURCE_REQUIRED or unknown source ID")


def manifest(run: Path, names: tuple[str, ...]) -> dict:
    return {"files": {name: sha(read_bytes(run/name)) for name in names}}


def brain_identity(brain: Brain) -> dict | None:
    method = getattr(brain,"identity",None)
    return method() if callable(method) else None


def experiment_system(mode: str) -> str:
    if mode not in MODES:
        raise ValueError("Unknown experiment mode")
    system = PLAIN_SYSTEM if mode == "plain" else read_bytes(ROOT/"profiles/system.txt").decode()
    if mode != "rag":
        system += "\nЭКСПЕРИМЕНТ без источников: source_ids должен быть пуст. Не имитируй доказательства из литературы."
    return system


def prepare(run: Path, task: dict, cases: list, cards: list, brain: Brain, mode: str = "rag") -> str:
    validate(task, cases)
    if mode not in MODES:
        raise ValueError("Unknown experiment mode")
    if mode != "rag" and isinstance(brain, Demo):
        raise ValueError("Demo is not a model comparison")
    selected = retrieve(task["query"], cards) if mode == "rag" else []
    if mode == "rag" and not selected:
        raise ValueError("SOURCE_REQUIRED")
    system = experiment_system(mode)
    identity = brain_identity(brain)
    start = time.monotonic()
    design = brain.design({"task": task, "sources": selected, "system": system})
    elapsed = round(time.monotonic()-start,3)
    if brain_identity(brain) != identity:
        raise ValueError("Model identity changed during design")
    check_design(design, selected, mode == "rag")
    run.mkdir(parents=True, exist_ok=False)
    for name, value in (("task.json",task),("cases.json",cases),("sources.json",selected),
                        ("design.json",design),("plan-meta.json",{"brain":brain.name,"qualification":"NOT_QUALIFIED",
                         "mode":mode,"identity":identity,"design_seconds":elapsed,
                         "design_metrics":getattr(brain,"last_metrics",{})})):
        put_json(run/name, value)
    put(run/"system.txt",system.encode())
    data = encode(manifest(run,PLAN_FILES))
    put(run/"plan-manifest.json",data)
    return sha(data)


def verify_plan(run: Path, approved: str) -> dict:
    raw = read_bytes(run/"plan-manifest.json")
    if not re.fullmatch(r"[0-9a-f]{64}", approved) or sha(raw) != approved or json.loads(raw) != manifest(run,PLAN_FILES):
        raise ValueError("Approval mismatch or plan modified")
    task, cases, selected = (read_json(run/name) for name in ("task.json","cases.json","sources.json"))
    validate(task,cases)
    mode = read_json(run/"plan-meta.json").get("mode","rag")
    if mode not in MODES or (mode != "rag" and selected):
        raise ValueError("Invalid experiment mode/sources")
    check_design(read_json(run/"design.json"),selected,mode=="rag")
    return task


def implement(run: Path, approved: str, brain: Brain) -> dict:
    task = verify_plan(run,approved)
    if (run/"candidate.py").exists() or (run/"candidate-manifest.json").exists():
        raise ValueError("Candidate already exists; use new run")
    meta = read_json(run/"plan-meta.json")
    if meta["brain"] != brain.name or meta.get("identity") != brain_identity(brain):
        raise ValueError("Brain identity changed; prepare a new plan")
    start = time.monotonic()
    response = brain.code({"task":task,"design":read_json(run/"design.json"),
                           "sources":read_json(run/"sources.json"),
                           "system":read_bytes(run/"system.txt").decode()})
    elapsed = round(time.monotonic()-start,3)
    if meta.get("identity") != brain_identity(brain):
        raise ValueError("Model identity changed during implementation")
    if not isinstance(response, dict) or set(response) != {"code"} or not nonempty(response["code"]):
        raise ValueError("Invalid code response")
    code = response["code"].encode()
    if len(code) > 65536:
        raise ValueError("Candidate too large")
    put(run/"candidate.py",code)
    result = {"approved_plan_sha256":approved,"candidate_sha256":sha(code),"brain":brain.name,
              "verification":"NOT_RUN","qualification":"NOT_QUALIFIED","mode":meta.get("mode","rag"),
              "identity":meta.get("identity"),"code_seconds":elapsed,"code_metrics":getattr(brain,"last_metrics",{})}
    put_json(run/"candidate-manifest.json",result)
    return result


def verify_candidate(run: Path) -> dict:
    record = read_json(run/"candidate-manifest.json")
    verify_plan(run,record["approved_plan_sha256"])
    if sha(read_bytes(run/"candidate.py")) != record["candidate_sha256"]:
        raise ValueError("Candidate modified")
    return record


# Worker sees only candidate and input; assertions/expected values remain on host.
WORKER = """import json, sys
from candidate import solve
args = json.loads(sys.stdin.readline())
before = json.dumps(args, sort_keys=True)
value = solve(*args)
print(json.dumps({"result": value, "unchanged": before == json.dumps(args, sort_keys=True)}, allow_nan=False))
"""


def docker_command(image: str, name: str, directory: Path) -> list[str]:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9./:_@-]{0,200}",image) or "," in str(directory):
        raise ValueError("Invalid local image or mount path")
    return ["docker","run","--rm","--name",name,"--pull=never","--network=none",
            "--read-only","--cap-drop=ALL","--security-opt=no-new-privileges",
            "--memory=128m","--memory-swap=128m","--cpus=0.5","--pids-limit=32",
            "--user=65534:65534","--log-driver=none","--mount",
            f"type=bind,source={directory.resolve()},target=/work,readonly",
            "-i","--workdir=/work","--entrypoint=python",image,"-B","worker.py"]


def run_case(image: str, directory: Path, case: dict) -> dict:
    name = "father-codex-" + uuid.uuid4().hex
    cmd = docker_command(image,name,directory)
    started = time.monotonic()
    buf = bytearray()
    overflow = threading.Event()
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as proc:
        def collect():
            assert proc.stdout is not None
            while chunk := proc.stdout.read(4096):
                if len(buf)+len(chunk) > 16384:
                    overflow.set()
                    proc.kill()
                    return
                buf.extend(chunk)
        reader = threading.Thread(target=collect,daemon=True)
        reader.start()
        try:
            assert proc.stdin is not None
            try:
                proc.stdin.write(encode(case["args"]).replace(b"\n",b" ") + b"\n")
                proc.stdin.close()
            except BrokenPipeError:
                pass
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        finally:
            reader.join(timeout=3)
            if proc.returncode != 0 or overflow.is_set() or reader.is_alive():
                try:
                    subprocess.run(["docker","rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10,check=False)
                except (OSError,subprocess.TimeoutExpired):
                    pass
    result = {"id":case["id"],"requirements":case["requirements"],"elapsed_seconds":round(time.monotonic()-started,3),
              "exit_code":proc.returncode,"output_sha256":sha(bytes(buf)),"status":"FAIL","command":cmd}
    if proc.returncode == 0 and not overflow.is_set() and not reader.is_alive():
        try:
            observed = json.loads(buf)
            result["observed"] = observed
            if isinstance(observed,dict) and set(observed)=={"result","unchanged"} and observed["unchanged"] is True and encode(observed["result"])==encode(case["expected"]):
                result["status"]="PASS"
        except (ValueError,TypeError):
            pass
    return result


def verify(run: Path, image: str) -> dict:
    record = verify_candidate(run)
    if (run/"verification.json").exists():
        raise ValueError("Verification exists; use a new run")
    cases = read_json(run/"cases.json")
    # Validate before passing any argument to Docker.
    docker_command(image,"validation",run)
    # Pin local image ID; do not pull an image.
    inspected = subprocess.run(["docker","image","inspect","--format","{{.Id}}",image],
                               capture_output=True,text=True,timeout=15,check=True)
    image_id = inspected.stdout.strip()
    if not re.fullmatch(r"sha256:[a-f0-9]{64}",image_id):
        raise ValueError("Invalid image ID")
    with tempfile.TemporaryDirectory(prefix="codex-worker-") as tmp:
        folder = Path(tmp)
        folder.chmod(0o755)
        put(folder/"candidate.py",read_bytes(run/"candidate.py"))
        put(folder/"worker.py",WORKER.encode())
        results = [run_case(image_id,folder,c) for c in cases]
    report = {**record,"verification":"PASS" if all(r["status"]=="PASS" for r in results) else "FAIL",
              "image_id":image_id,"worker_sha256":sha(WORKER.encode()),"cases":results,
              "limitations":"Functional JSON cases only. No proof of complexity, security or independent qualification."}
    put_json(run/"verification.json",report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action",required=True)
    for action in ("prepare","implement","verify"):
        p = sub.add_parser(action)
        p.add_argument("--run",type=Path,required=True)
        if action != "verify":
            p.add_argument("--model",default="qwen3:8b")
            p.add_argument("--demo",action="store_true")
        if action=="prepare":
            p.add_argument("--mode",choices=MODES,default="rag",help="plain/prompt are experimental controls only")
            p.add_argument("--task",type=Path,default=ROOT/"examples/task.json")
            p.add_argument("--cases",type=Path,default=ROOT/"examples/cases.json")
            p.add_argument("--sources",type=Path,default=ROOT/"profiles/sources.json")
        elif action=="implement":
            p.add_argument("--approve",required=True)
        else:
            p.add_argument("--image",required=True,help="Preinstalled local Python Docker image; never pulled")
    args = parser.parse_args()
    try:
        if args.action=="verify":
            report = verify(args.run,args.image)
            print(encode(report).decode())
            return 0 if report["verification"]=="PASS" else 1
        brain = Demo() if args.demo else Ollama(args.model)
        if args.action=="prepare":
            digest = prepare(args.run,read_json(args.task),read_json(args.cases),read_json(args.sources),brain,args.mode)
            print("REVIEW_REQUIRED. Review task, cases, design and sources. Approval SHA-256:",digest)
        else:
            print(encode(implement(args.run,args.approve,brain)).decode())
        return 0
    except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as exc:
        print(f"STOPPED / NOT_QUALIFIED: {exc}",file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
