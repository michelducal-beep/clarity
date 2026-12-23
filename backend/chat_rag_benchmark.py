"""Reproducible, internally authored retrieval benchmark; no model, no network."""
import hashlib
import json
import statistics
import time
from pathlib import Path

import chat_library

FROZEN_SHA256="8f30f2c4aea1eaeb53f52f2377fa23103adca98aff63c754979ec0c190a53665"


def verified_corpus(raw):
    # Git on Windows can materialize identical UTF-8 content with CRLF.
    # Canonicalize ONLY line endings; content and annotations are still frozen.
    canonical=raw.replace(b"\r\n",b"\n")
    if hashlib.sha256(canonical).hexdigest()!=FROZEN_SHA256:
        raise ValueError("Frozen retrieval labels changed")
    return json.loads(canonical)


def evaluate():
    corpus=verified_corpus(Path(__file__).with_name("chat_rag_cases.json").read_bytes())
    cases=[(q,d,"development" if i<5 else "holdout")
           for d,queries in corpus["domains"].items() for i,q in enumerate(queries)]
    if len(cases)+len(corpus["negatives"])!=200 or len({q for q,_,_ in cases})!=len(cases):
        raise ValueError("Invalid benchmark size")
    result={"version":corpus["version"],"sha256":FROZEN_SHA256,"labeling":"internal authored, not independent",
            "positive_queries":len(cases),"negative_queries":len(corpus["negatives"])}
    for name,fn in (("baseline",chat_library.legacy_rank),("candidate",chat_library.rank)):
        evaluated=[]; times=[]
        for q,d,split in cases:
            start=time.perf_counter()
            ranking=[n["domain"] for _,n in fn(q,[])]
            times.append((time.perf_counter()-start)*1000)
            rank=ranking.index(d)+1 if d in ranking else None
            evaluated.append((rank,split,d))
        metrics={}
        for split in ("all","development","holdout"):
            positions=[r for r,s,_ in evaluated if s==split or split=="all"]
            metrics[split]={"n":len(positions),**{f"recall_at_{k}":sum(r is not None and r<=k for r in positions)/len(positions) for k in (1,3,5)},
                "mrr":sum(1/r for r in positions if r)/len(positions)}
        metrics["negative_abstentions"]=sum(not fn(q,[]) for q in corpus["negatives"])
        metrics["p50_ms"]=statistics.median(times)
        metrics["misses_at_5"]=[{"index":i,"domain":d,"split":s,"rank":r} for i,(r,s,d) in enumerate(evaluated) if r is None or r>5]
        result[name]=metrics
    # A rank-at-k result is not proof of what fits into the synthesis budget.
    delivered=[]
    for q,d,split in cases:
        actual=[n["source"].rsplit("#",1)[-1] for n in chat_library.retrieve(q,[])["notes"]]
        delivered.append((d in actual,split,len(actual)))
    result["delivered_context"]={}
    for split in ("all","development","holdout"):
        subset=[(hit,count) for hit,s,count in delivered if split=="all" or split==s]
        result["delivered_context"][split]={"n":len(subset),"expected_domain_present":sum(hit for hit,_ in subset)/len(subset),
            "average_notes":statistics.mean(count for _,count in subset)}
    result["delivered_context"]["negative_abstentions"]=sum(not chat_library.retrieve(q,[])["notes"] for q in corpus["negatives"])
    result["delivered_context"]["precision"]="not measurable from single expected domain labels"
    return result


if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2,ensure_ascii=False))
