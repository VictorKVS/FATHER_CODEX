"""Controlled public development experiment; no automatic approval or generated-code execution."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
import re
from typing import Any
import agent

ROOT = agent.ROOT
CATALOG = ROOT / "labs/catalog.json"
SOURCES = ROOT / "labs/sources.json"


def catalog() -> dict[str,dict]:
    entries = agent.read_json(CATALOG)
    agent.unique_ids([e["task"] for e in entries])
    for entry in entries:
        agent.validate(entry["task"],entry["cases"])
    return {entry["task"]["id"]:entry for entry in entries}


def prepare(root:Path, task_id:str, mode:str, model:str) -> str:
    entry = catalog()[task_id]
    return agent.prepare(root/task_id/mode,entry["task"],entry["cases"],
                         agent.read_json(SOURCES),agent.Ollama(model),mode)


def result(run:Path, entry:dict, mode:str) -> dict[str,Any]:
    row = {"task":entry["task"]["id"],"mode":mode,"state":"NOT_RUN",
           "passed":None,"total":len(entry["cases"]),"qualification":"NOT_QUALIFIED"}
    if not run.exists():
        return row
    try:
        if agent.read_json(run/"task.json") != entry["task"] or agent.read_json(run/"cases.json") != entry["cases"]:
            raise ValueError("Catalog mismatch")
        digest=agent.sha(agent.read_bytes(run/"plan-manifest.json"))
        agent.verify_plan(run,digest)
        meta=agent.read_json(run/"plan-meta.json")
        if meta.get("mode")!=mode:
            raise ValueError("Mode mismatch")
        selected=agent.retrieve(entry["task"]["query"],agent.read_json(SOURCES)) if mode=="rag" else []
        if agent.read_json(run/"sources.json")!=selected or agent.read_bytes(run/"system.txt").decode()!=agent.experiment_system(mode):
            raise ValueError("Prompt or corpus mismatch")
        row.update(state="REVIEW_REQUIRED",identity=meta.get("identity"),
                   design_seconds=meta.get("design_seconds"),design_metrics=meta.get("design_metrics",{}))
        if not (run/"candidate-manifest.json").exists():
            return row
        record=agent.verify_candidate(run)
        if record.get("mode")!=mode or record.get("identity")!=row["identity"]:
            raise ValueError("Candidate provenance mismatch")
        row.update(state="CANDIDATE_NOT_TESTED",code_seconds=record.get("code_seconds"),
                   code_metrics=record.get("code_metrics",{}))
        if not (run/"verification.json").exists():
            return row
        report=agent.read_json(run/"verification.json")
        if any(report.get(k)!=v for k,v in record.items() if k!="verification"):
            raise ValueError("Report provenance mismatch")
        observations=report["cases"]
        expected=entry["cases"]
        if [x["id"] for x in observations]!=[x["id"] for x in expected]:
            raise ValueError("Incomplete or reordered observations")
        count=0
        for x,c in zip(observations,expected):
            if x["status"] not in ("PASS","FAIL") or x["requirements"]!=c["requirements"]:
                raise ValueError("Invalid observation")
            if x["status"]=="PASS":
                observed=x.get("observed")
                if x.get("exit_code")!=0 or not isinstance(observed,dict) or observed.get("unchanged") is not True or agent.encode(observed.get("result"))!=agent.encode(c["expected"]):
                    raise ValueError("Inconsistent PASS")
                count+=1
        state="PASS" if count==len(expected) else "FAIL"
        if state!=report["verification"] or not row["identity"] or not re.fullmatch(r"sha256:[a-f0-9]{64}",str(report.get("image_id",""))) or report.get("worker_sha256")!=agent.sha(agent.WORKER.encode()):
            raise ValueError("Incomplete verification provenance")
        row.update(state=state,passed=count,image_id=report["image_id"],
                   verification_sha256=agent.sha(agent.read_bytes(run/"verification.json")))
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
        row.update(state="INVALID_EVIDENCE",passed=None,error=str(exc))
    return row


def report(root:Path) -> dict:
    rows=[result(root/id/mode,entry,mode) for id,entry in catalog().items() for mode in agent.MODES]
    complete=all(r["state"] in ("PASS","FAIL") for r in rows)
    identities={agent.encode(r["identity"]) for r in rows if r.get("identity")}
    images={r["image_id"] for r in rows if r.get("image_id")}
    comparable=complete and len(identities)==len(images)==1
    aggregate={}
    if comparable:
        for mode in agent.MODES:
            subset=[r for r in rows if r["mode"]==mode]
            passed=sum(r["passed"] for r in subset)
            total=sum(r["total"] for r in subset)
            aggregate[mode]={"passed":passed,"total":total,"pass_rate":round(passed/total,4)}
    return {"qualification":"NOT_QUALIFIED","experiment":"public-dev",
            "catalog_sha256":agent.sha(agent.read_bytes(CATALOG)),
            "corpus_sha256":agent.sha(agent.read_bytes(SOURCES)),
            "comparable":comparable,"aggregate":aggregate,"rows":rows,
            "limitations":"Local unsigned reports, not independent qualification; functional tests only. Repeat trials and review needed."}


def main()->int:
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    p=sub.add_parser("prepare")
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--task",choices=list(catalog()),required=True)
    p.add_argument("--mode",choices=agent.MODES,required=True)
    p.add_argument("--model",default="qwen3:8b")
    p=sub.add_parser("report")
    p.add_argument("--root",type=Path,required=True)
    try:
        args=parser.parse_args()
        if args.action=="prepare":
            digest=prepare(args.root,args.task,args.mode,args.model)
            print("REVIEW_REQUIRED:",args.root/args.task/args.mode)
            print("Approval SHA-256:",digest)
        else:
            print(agent.encode(report(args.root)).decode())
        return 0
    except (OSError,ValueError,TypeError,KeyError) as exc:
        print(f"STOPPED / NOT_QUALIFIED: {exc}",file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())
