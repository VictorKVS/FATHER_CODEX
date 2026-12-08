"""Experimental lexical retrieval; does not change production agent ranking."""
from collections import Counter
import math
import re
import agent

def tokens(value):
    return re.findall(r"[^\W_]+",value.casefold())

def bm25(query,cards,k=5):
    if type(k) is not int or not 1<=k<=50:
        raise ValueError("Invalid k")
    if not isinstance(cards,list) or len(cards)>5000 or not all(isinstance(c,dict) for c in cards):
        raise ValueError("Invalid corpus")
    agent.unique_ids(cards)
    fields=("id","title","locator","origin","keywords","claim","limitations","acl","review")
    docs=[]
    for c in cards:
        if c.get("acl")!="public" or c.get("review")!="reviewed":continue
        if not all(agent.nonempty(c.get(f)) for f in fields):continue
        card={f:c[f] for f in fields}
        if len(agent.encode(card))>4096:continue
        words=tokens(" ".join(card[f] for f in ("title","keywords","claim")))
        if words:docs.append((card,Counter(words),len(words)))
    q=set(tokens(query))
    if not q or not docs:return []
    n=len(docs); avg=sum(d[2] for d in docs)/n
    df=Counter(t for _,counts,_ in docs for t in counts if t in q)
    scores=[]
    for card,counts,dl in docs:
        score=sum(math.log1p((n-df[t]+0.5)/(df[t]+0.5))*counts[t]*2.2/(counts[t]+1.2*(0.25+0.75*dl/avg)) for t in sorted(q) if counts[t])
        if score:scores.append(dict(id=card["id"],score=score,card=card))
    return sorted(scores,key=lambda r:(-r["score"],r["id"]))[:k]

def metrics(ids,relevant,k):
    ids=ids[:k]
    if len(ids)!=len(set(ids)) or not relevant or k<=0:raise ValueError("Invalid relevance data")
    hits=len(set(ids)&relevant)
    return dict(precision=hits/k,recall=hits/len(relevant),rr=next((1/i for i,x in enumerate(ids,1) if x in relevant),0.0))

def evaluate(cards,gold,k=5):
    if not gold:raise ValueError("Empty benchmark")
    rows=[]
    for case in gold:
        relevant=set(case["relevant"])
        b=[c["id"] for c in agent.retrieve(case["query"],cards,k)]
        m=[c["id"] for c in bm25(case["query"],cards,k)]
        rows.append(dict(query=case["query"],baseline=metrics(b,relevant,k),bm25=metrics(m,relevant,k),baseline_ids=b,bm25_ids=m))
    mean={mode:{metric:sum(r[mode][metric] for r in rows)/len(rows) for metric in ("precision","recall","rr")} for mode in ("baseline","bm25")}
    return dict(status="DEV_ONLY / NOT_QUALIFIED",k=k,rows=rows,mean=mean,corpus_sha256=agent.sha(agent.encode(cards)),gold_sha256=agent.sha(agent.encode(gold)))

if __name__=="__main__":
    print(agent.encode(evaluate(agent.read_json(agent.ROOT/"labs/sources.json"),agent.read_json(agent.ROOT/"labs/retrieval_gold.json"))).decode())
