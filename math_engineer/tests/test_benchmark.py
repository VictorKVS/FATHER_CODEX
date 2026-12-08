import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import agent
import benchmark

class MockBrain:
    name="mock:non-llm"
    def __init__(self):
        self.digest="a"*64
        self.messages=[]
    def identity(self):
        return {"digest":self.digest,"model":"fake","ollama_version":"test"}
    def design(self,payload):
        self.messages.append(payload)
        return {k:"review required" for k in agent.DESIGN_FIELDS if k!="source_ids"} | {
            "source_ids":[c["id"] for c in payload["sources"]]}
    def code(self,payload):
        self.messages.append(payload)
        return {"code":"def solve(*args): return None"}

class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.catalog=benchmark.catalog()
        self.entry=self.catalog["LAB-BINARY-001"]
        self.sources=agent.read_json(benchmark.SOURCES)

    def test_catalog_and_sources(self):
        self.assertEqual(len(self.catalog),5)
        self.assertEqual(sum(len(x["cases"]) for x in self.catalog.values()),30)
        for e in self.catalog.values():
            self.assertTrue(agent.retrieve(e["task"]["query"],self.sources))

    def test_oracles(self):
        for key,e in self.catalog.items():
            for c in e["cases"]:
                a=c["args"]
                if "BINARY" in key:
                    got=next((i for i,v in enumerate(a[0]) if v==a[1]),-1)
                elif "DEDUP" in key:
                    got=[v for i,v in enumerate(a[0]) if v not in a[0][:i]]
                elif "BFS" in key:
                    g,s,t=a
                    dist=[len(g)+1]*len(g);dist[s]=0
                    for _ in g:
                        for u,ns in enumerate(g):
                            for v in ns:dist[v]=min(dist[v],dist[u]+1)
                    got=dist[t] if dist[t]<=len(g) else -1
                elif "UNION" in key:
                    # sample endpoints and midpoint of each subinterval, then reconstruct coverage
                    src=a[0]; got=[]
                    points=sorted({v for pair in src for v in pair})
                    for j,x in enumerate(points):
                        if not any(l<=x<=r for l,r in src):continue
                        if got and j and any(l<= (points[j-1]+x)/2 <=r for l,r in src):
                            got[-1][1]=x
                        else:got.append([x,x])
                else:
                    got=hashlib.sha256(bytes.fromhex("".join(a[0]))).hexdigest()
                self.assertEqual(got,c["expected"],(key,c["id"]))

    def test_modes_and_no_oracle(self):
        for mode in agent.MODES:
            brain=MockBrain()
            run=self.root/mode
            digest=agent.prepare(run,self.entry["task"],self.entry["cases"],self.sources,brain,mode)
            agent.implement(run,digest,brain)
            for message in brain.messages:
                self.assertNotIn("cases",message)
                self.assertNotIn("expected",json.dumps(message))
                self.assertEqual(bool(message["sources"]),mode=="rag")
            self.assertEqual(agent.read_json(run/"plan-meta.json")["mode"],mode)

    def test_drift_stops_implementation(self):
        brain=MockBrain()
        run=self.root/"run"
        digest=agent.prepare(run,self.entry["task"],self.entry["cases"],self.sources,brain)
        brain.digest="b"*64
        with self.assertRaisesRegex(ValueError,"identity"):
            agent.implement(run,digest,brain)
        self.assertFalse((run/"candidate.py").exists())

    def test_plain_rejects_invented_source(self):
        class Invented(MockBrain):
            def design(self,p):
                return super().design(p)|{"source_ids":["FAKE"]}
        with self.assertRaises(ValueError):
            agent.prepare(self.root/"run",self.entry["task"],self.entry["cases"],self.sources,Invented(),"plain")

    def test_report_not_run(self):
        r=benchmark.report(self.root)
        self.assertFalse(r["comparable"])
        self.assertFalse(r["aggregate"])
        self.assertTrue(all(row["state"]=="NOT_RUN" and row["passed"] is None for row in r["rows"]))
        self.assertEqual(len(r["rows"]),15)

    def test_report_evidence_gate(self):
        run=self.root/self.entry["task"]["id"]/"rag"
        brain=MockBrain()
        digest=agent.prepare(run,self.entry["task"],self.entry["cases"],self.sources,brain)
        self.assertEqual(benchmark.result(run,self.entry,"rag")["state"],"REVIEW_REQUIRED")
        agent.implement(run,digest,brain)
        self.assertEqual(benchmark.result(run,self.entry,"rag")["state"],"CANDIDATE_NOT_TESTED")
        record=agent.read_json(run/"candidate-manifest.json")
        # Synthetic malformed report: not actual execution.
        agent.put_json(run/"verification.json",record|{"verification":"PASS","cases":[],"image_id":"fake"})
        self.assertEqual(benchmark.result(run,self.entry,"rag")["state"],"INVALID_EVIDENCE")
        self.assertFalse(benchmark.report(self.root)["comparable"])

    def test_comparable_aggregate_synthetic_only(self):
        # Synthetic trusted test-double records, never actual model or Docker results.
        for key,e in self.catalog.items():
            for mode in agent.MODES:
                run=self.root/key/mode
                brain=MockBrain()
                digest=agent.prepare(run,e["task"],e["cases"],self.sources,brain,mode)
                record=agent.implement(run,digest,brain)
                observations=[{"id":c["id"],"requirements":c["requirements"],"status":"PASS",
                               "exit_code":0,"observed":{"result":c["expected"],"unchanged":True}}
                              for c in e["cases"]]
                agent.put_json(run/"verification.json",record|{"verification":"PASS","cases":observations,
                    "image_id":"sha256:"+"c"*64,"worker_sha256":agent.sha(agent.WORKER.encode())})
        r=benchmark.report(self.root)
        self.assertTrue(r["comparable"])
        self.assertEqual(r["aggregate"]["rag"]["passed"],30)
        path=self.root/"LAB-BINARY-001"/"rag"/"verification.json"
        report=agent.read_json(path)
        report["cases"][0]["observed"]["result"]=999
        path.write_bytes(agent.encode(report))
        self.assertFalse(benchmark.report(self.root)["comparable"])

    def test_metadata_adapter(self):
        brain=agent.Ollama("qwen3:8b")
        with patch.object(brain,"local_json",side_effect=[{"models":[{"name":"qwen3:8b","digest":"f"*64}]},{"version":"test"}]):
            self.assertEqual(brain.identity()["digest"],"f"*64)

