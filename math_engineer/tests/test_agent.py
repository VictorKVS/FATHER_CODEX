import copy
import json
import tempfile
import unittest
from pathlib import Path
import agent

ROOT = Path(__file__).resolve().parents[1]

class AgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.run = Path(self.temp.name) / "run"
        self.task = agent.read_json(ROOT / "examples/task.json")
        self.cases = agent.read_json(ROOT / "examples/cases.json")
        self.sources = agent.read_json(ROOT / "profiles/sources.json")

    def prepare(self, model=None):
        return agent.prepare(self.run, self.task, self.cases, self.sources, model or agent.Demo())

    def test_invalid_contract(self):
        self.task["requirements"] = []
        with self.assertRaises(ValueError): self.prepare()

    def test_uncovered_requirement(self):
        self.cases[-1]["requirements"] = ["R2"]
        with self.assertRaises(ValueError): self.prepare()

    def test_public_reviewed_retrieval(self):
        hidden = dict(self.sources[0], id="PRIVATE", acl="private")
        self.assertEqual([c["id"] for c in agent.retrieve(self.task["query"], self.sources+[hidden])], ["LAB-ASM-01", "PY310-BISECT"])

    def test_no_source(self):
        self.task["query"] = "zzzz"
        with self.assertRaisesRegex(ValueError, "SOURCE_REQUIRED"): self.prepare()

    def test_fabricated_source(self):
        class Bad(agent.Demo):
            def design(self, payload):
                return dict(super().design(payload), source_ids=["FAKE"])
        with self.assertRaises(ValueError): self.prepare(Bad())

    def test_approval_gate(self):
        self.prepare()
        with self.assertRaises(ValueError): agent.implement(self.run, "wrong", agent.Demo())
        self.assertFalse((self.run/"candidate.py").exists())

    def test_tamper_oracle(self):
        digest = self.prepare()
        (self.run/"cases.json").write_text("[]")
        with self.assertRaises(ValueError): agent.implement(self.run, digest, agent.Demo())

    def test_tamper_design(self):
        digest = self.prepare()
        (self.run/"design.json").write_text("{}")
        with self.assertRaises(ValueError): agent.implement(self.run, digest, agent.Demo())

    def test_no_oracle_leak_and_candidate(self):
        class Spy(agent.Demo):
            def design(self, payload):
                if "expected" in json.dumps(payload): raise AssertionError("oracle leak")
                return super().design(payload)
            def code(self, payload):
                if "expected" in json.dumps(payload): raise AssertionError("oracle leak")
                return super().code(payload)
        digest = self.prepare(Spy())
        out = agent.implement(self.run, digest, Spy())
        self.assertEqual(out["qualification"], "NOT_QUALIFIED")
        self.assertTrue((self.run/"candidate.py").is_file())
        self.assertEqual(out["verification"], "NOT_RUN")

    def test_untrusted_source_not_executed(self):
        class Bad(agent.Demo):
            def code(self, payload): return {"code":"raise RuntimeError('must never execute')"}
        digest = self.prepare()
        agent.implement(self.run, digest, Bad())
        self.assertTrue((self.run/"candidate.py").exists())

    def test_oracle_independent_fixture(self):
        def oracle(values, target):
            return next((i for i,v in enumerate(values) if v == target), -1)
        for c in self.cases:
            self.assertEqual(oracle(*c["args"]), c["expected"])
        # Deliberate mutant: returns last duplicate instead of first.
        def mutant(values, target):
            return next((i for i in range(len(values)-1,-1,-1) if values[i] == target), -1)
        self.assertTrue(any(mutant(*c["args"]) != c["expected"] for c in self.cases))

    def test_authored_demo_fixture_against_oracle(self):
        # Only the hardcoded local Demo fixture, never arbitrary model output.
        scope = {}
        source = agent.Demo().code({"task": self.task})["code"]
        exec(compile(source, "<trusted-demo-fixture>", "exec"), scope)
        solve = scope["solve"]
        for case in self.cases:
            args = copy.deepcopy(case["args"])
            self.assertEqual(solve(*args),case["expected"])
            self.assertEqual(args,case["args"])
        import itertools
        for size in range(7):
            for values in itertools.combinations_with_replacement(range(-2,3),size):
                for target in range(-3,4):
                    expected = next((i for i,v in enumerate(values) if v == target),-1)
                    self.assertEqual(solve(list(values),target), expected)

    def test_tampered_code(self):
        digest = self.prepare()
        agent.implement(self.run,digest,agent.Demo())
        (self.run/"candidate.py").write_text("pass")
        with self.assertRaises(ValueError): agent.verify_candidate(self.run)

    def test_docker_command_isolation(self):
        cmd = agent.docker_command("python:3.10-slim", "abc", self.run)
        for opt in ("--network=none","--read-only","--cap-drop=ALL","--pull=never","--security-opt=no-new-privileges"):
            self.assertIn(opt,cmd)
        self.assertNotIn("--privileged",cmd)

if __name__ == "__main__": unittest.main()
