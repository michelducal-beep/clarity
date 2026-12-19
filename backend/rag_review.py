"""V6 RAG review harness: frozen multi-label external corpus, no ranker tuning.
The caller supplies independently reviewed labels. This program does not certify
reviewer independence and cannot establish actual LLM RAG ablation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import time
import chat_library

DOMAINS={n["domain"] for n in chat_library.NOTES}


def evaluate(raw, expected_sha):
    canonical=raw.replace(b"\r\n",b"\n")
    actual=hashlib.sha256(canonical).hexdigest()
    if actual!=expected_sha:
        raise ValueError("Frozen review corpus hash mismatch")
    rows=json.loads(canonical)
    if not isinstance(rows,list) or not rows:
        raise ValueError("Expected fixed list of reviewed cases")
    seen=set()
    ids=set()
    results=[]
    for row in rows:
        uid,q,labels,split,reviewer=(row[k] for k in ("case_id","question","relevant_domains","split","reviewer"))
        if (not all(isinstance(v,str) and v.strip() for v in (uid,q,reviewer))
                or uid in ids or q.casefold().strip() in seen or split not in ("development","holdout")
                or not isinstance(labels,list) or any(not isinstance(x,str) or x not in DOMAINS for x in labels)
                or len(set(labels))!=len(labels)):
            raise ValueError("Invalid or duplicate review case")
        if len(q)>8192:
            raise ValueError("Query exceeds retrieval budget")
        ids.add(uid);seen.add(q.casefold().strip())
        started=time.perf_counter()
        ranked=[note["domain"] for _,note in chat_library.rank(q,[])]
        delivered=[n["source"].rsplit("#",1)[-1] for n in chat_library.retrieve(q,[])["notes"]]
        elapsed=(time.perf_counter()-started)*1000
        relevant=set(labels)
        results.append(dict(case_id=uid,split=split,reviewer=reviewer,relevant_domains=labels,
            retrieved=ranked[:5],delivered=delivered,elapsed_ms=elapsed,
            recall_at_3=len(relevant.intersection(ranked[:3]))/len(relevant) if relevant else None,
            recall_at_5=len(relevant.intersection(ranked[:5]))/len(relevant) if relevant else None,
            delivered_recall=len(relevant.intersection(delivered))/len(relevant) if relevant else None,
            retrieved_count=len(ranked[:5]),retrieved_relevant=len(relevant.intersection(ranked[:5])),
            delivered_count=len(delivered),delivered_relevant=len(relevant.intersection(delivered)),
            correct_abstention=not ranked if not relevant else None))
    groups={}
    for split in ("development","holdout"):
        selected=[r for r in results if r["split"]==split]
        pos=[r for r in selected if r["relevant_domains"]]
        neg=[r for r in selected if not r["relevant_domains"]]
        def precision(kind):
            n=sum(r[kind+"_count"] for r in selected)
            return sum(r[kind+"_relevant"] for r in selected)/n if n else None
        groups[split]=dict(positive=len(pos),negative=len(neg),
            **{metric:statistics.mean(r[metric] for r in pos) if pos else None
               for metric in ("recall_at_3","recall_at_5","delivered_recall")},
            retrieved_precision=precision("retrieved"),delivered_precision=precision("delivered"),
            correct_abstention=sum(r["correct_abstention"] for r in neg)/len(neg) if neg else None,
            median_ms=statistics.median(r["elapsed_ms"] for r in selected) if selected else None)
    return dict(corpus_sha256=actual,review_status="reviewer_declared_independence_not_verified",
                method="multi-label macro recall, micro precision, abstention; actual delivered note domains",
                groups=groups,cases=results,actual_llm_ablation="not_measured")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("corpus",type=Path)
    parser.add_argument("--expected-sha256",required=True)
    args=parser.parse_args()
    print(json.dumps(evaluate(args.corpus.read_bytes(),args.expected_sha256),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
