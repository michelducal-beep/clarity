"""Frozen fine-grained retrieval evaluator. Independently authored corpora can
use the same schema; labels do not influence ranking. Delivery is compiled
context, not proof of actual model consumption."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean
import context_builder
import expert_library


def evaluate(raw,sha):
    canonical=raw.replace(b"\r\n",b"\n")
    if hashlib.sha256(canonical).hexdigest()!=sha:raise ValueError("Frozen review dataset changed")
    cases=json.loads(canonical)
    cards,examples,historical=expert_library.catalog()
    valid=set(cards)|set(examples)|{r["id"] for r in historical}
    if not isinstance(cases,list) or not cases:raise ValueError("Nonempty case list required")
    rows=[];ids=set();questions=set()
    for c in cases:
        key,q,labels=c["id"],c["question"],c["relevant_cards"]
        if not isinstance(key,str) or not isinstance(q,str) or not q.strip() or len(q)>6000 or key in ids or q.strip().casefold() in questions or not isinstance(labels,list) or len(labels)!=len(set(labels)) or not set(labels)<=set(cards):
            raise ValueError("Invalid reviewed retrieval case")
        for group in ("relevant_examples","relevant_historical_cases"):
            if not isinstance(c.get(group,[]),list) or not set(c.get(group,[]))<=valid:raise ValueError("Unknown evidence label")
        ids.add(key);questions.add(q.strip().casefold())
        rank=[i for _,i in expert_library.rank(q,c.get("intents",[]),c.get("mode"))]
        lib=expert_library.retrieve(q,c.get("intents",[]),c.get("mode"))
        packet=context_builder.compile_context("Analiza finansowa. Używaj bieżących dowodów, metody nie są faktami.",{
            "question":q,"facts":c.get("controlled_facts",{}),"library":lib},context=c.get("context",8192))
        expected=set(labels);delivered=set(packet.receipt["delivered_knowledge_ids"])
        source_labels=c.get("relevant_source_urls")
        actual_sources={u for i in delivered if i in cards for u in cards[i]["source_references"]}
        if source_labels is not None and (not isinstance(source_labels,list) or not all(isinstance(u,str) and u.startswith("https://") for u in source_labels)):
            raise ValueError("Invalid source labels")
        rows.append(dict(id=key,expected_cards=labels,ranked=rank[:5],delivered=sorted(delivered),
                         recall_at_3=len(expected&set(rank[:3]))/len(expected) if expected else None,
                         recall_at_5=len(expected&set(rank[:5]))/len(expected) if expected else None,
                         delivered_card_recall=len(expected&delivered)/len(expected) if expected else None,
                         delivered_example_recall=len(set(c["relevant_examples"])&delivered)/len(c["relevant_examples"]) if c.get("relevant_examples") else None,
                         delivered_historical_recall=len(set(c["relevant_historical_cases"])&delivered)/len(c["relevant_historical_cases"]) if c.get("relevant_historical_cases") else None,
                         source_precision=len(actual_sources&set(source_labels))/len(actual_sources) if source_labels is not None and actual_sources else None,
                         selected_count=len(rank[:5]),selected_relevant=len(expected&set(rank[:5])),
                         correct_abstention=not rank if not expected else None))
    selected=sum(r["selected_count"] for r in rows)
    def avg(k):
        vals=[r[k] for r in rows if r[k] is not None];return mean(vals) if vals else None
    return dict(dataset_sha256=sha,scope="compiled card/example/historical delivery; not LLM ablation or independently verified review",
                cases=len(rows),recall_at_3=avg("recall_at_3"),recall_at_5=avg("recall_at_5"),
                delivered_knowledge_recall=avg("delivered_card_recall"),delivered_example_recall=avg("delivered_example_recall"),
                delivered_historical_recall=avg("delivered_historical_recall"),
                relevant_card_precision_at_5=sum(r["selected_relevant"] for r in rows)/selected if selected else None,
                source_precision=avg("source_precision"),rows=rows)


def main():
    p=argparse.ArgumentParser();p.add_argument("corpus",type=Path);p.add_argument("--expected-sha256",required=True)
    args=p.parse_args();print(json.dumps(evaluate(args.corpus.read_bytes(),args.expected_sha256),ensure_ascii=False,indent=2))


if __name__=="__main__":main()
