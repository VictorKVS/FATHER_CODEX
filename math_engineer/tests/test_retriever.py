import math
import unittest
import agent
import retriever

def card(id, words, acl="public", review="reviewed"):
    return dict(id=id,title=words,keywords="",claim="evidence",locator="p1",origin="test",limitations="none",acl=acl,review=review)

class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.cards=[dict(card("a","alpha"),keywords="alpha"),dict(card("b","beta"),keywords="beta")]
    def test_empty(self):
        self.assertEqual(retriever.bm25("",self.cards),[])
        self.assertEqual(retriever.bm25("alpha",[]),[])
    def test_formula(self):
        score=retriever.bm25("alpha",self.cards)[0]["score"]
        self.assertAlmostEqual(score,math.log(2)*4.4/3.2)
    def test_acl(self):
        extra=dict(self.cards[0],id="x",acl="private")
        candidate=dict(self.cards[0],id="y",review="candidate")
        self.assertEqual(retriever.bm25("alpha",self.cards),retriever.bm25("alpha",self.cards+[extra,candidate]))
    def test_order(self):
        same=dict(self.cards[0],id="z")
        self.assertEqual([r["id"] for r in retriever.bm25("alpha",[same,self.cards[0]])],["a","z"])
    def test_invalid(self):
        with self.assertRaises(ValueError):retriever.bm25("alpha",self.cards,0)
        with self.assertRaises(ValueError):retriever.bm25("alpha",self.cards*2)
    def test_metrics(self):
        self.assertEqual(retriever.metrics(["x","a"],{"a","b"},2),{"precision":0.5,"recall":0.5,"rr":0.5})
    def test_benchmark(self):
        r=retriever.evaluate(agent.read_json(agent.ROOT/"labs/sources.json"),agent.read_json(agent.ROOT/"labs/retrieval_gold.json"),5)
        self.assertEqual(len(r["rows"]),5)
        self.assertEqual(set(r["mean"]),{"baseline","bm25"})
