"""One final context compiler. Budget estimates are conservative, not token counts.

Only explicitly optional data is pruned. Mandatory evidence is never silently
removed. A packet that cannot fit fails closed before contacting the model.
"""
from copy import deepcopy
import hashlib
import json
import os

import chat_guard
from transport import IntegrationUnavailable

VERSION = "expert-context-2"
# Process-local conservative calibration keyed by the configured model.
# It contains only aggregate byte/token ratios, no prompt content.
_CALIBRATION = {}
SAFETY = 256


def capacity():
    # Owner must benchmark alternatives; never auto-increase GPU allocation.
    raw = os.getenv("CLARITY_AI_CONTEXT", "8192")
    if raw not in {"4096", "8192", "12288"}:
        raise IntegrationUnavailable("Ollama: unsupported configured context")
    return int(raw)


def encoded(data):
    return json.dumps(data, allow_nan=False, ensure_ascii=False, separators=(",", ":"))


def estimate(prompt, text):
    # Start with the legacy bilingual heuristic and only increase it when
    # actual runtime receipts show the model needs a larger budget.
    import math
    n=len(prompt.encode())+len(text.encode())
    ratio=max(1/3,_CALIBRATION.get(os.getenv("OLLAMA_MODEL",""),1/3))
    return 256+math.ceil(n*ratio)


def observe_tokens(model,prompt,text,count):
    """Model-reported input count; monotone conservative calibration with margin.
    A token count alone cannot prove Ollama did not truncate the input."""
    n=len(prompt.encode())+len(text.encode())
    if not isinstance(model,str) or not model or type(count) is not int or count<=0 or n<64:return
    ratio=min(2.0,1.15*count/n)
    _CALIBRATION[model]=max(_CALIBRATION.get(model,1/3),ratio)


def evidence_ids(facts):
    return {row.id for row in chat_guard.evidence_rows(facts)} if isinstance(facts, dict) else set()


def knowledge_ids(data):
    library = data.get("library") or {}
    notes={str(n["source"]) for n in library.get("notes", []) if isinstance(n,dict) and n.get("source")} if isinstance(library,dict) else set()
    for group in ("expert_cards","expert_examples","historical_cases"):
        if isinstance(library,dict):
            notes.update(str(r["id"]) for r in library.get(group,[]) if isinstance(r,dict) and r.get("id"))
    analytical=data.get("analytical_context") or {}
    mechanisms=analytical.get("sector_mechanisms",[]) if isinstance(analytical,dict) else []
    notes.update("sector:"+str(n["id"]) for n in mechanisms if isinstance(n,dict) and n.get("id"))
    return sorted(notes)


class Packet(dict):
    """Final payload plus redacted receipt; normal mapping for callers/tests."""
    def __init__(self, data, prompt, context, omitted, original_ids, original_knowledge, original_records):
        super().__init__(data)
        self.text = encoded(data)
        self.prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()
        self.context = context
        self.estimate = estimate(prompt, self.text)
        self.omitted = omitted
        delivered = evidence_ids(data.get("facts"))
        self.receipt = dict(version=VERSION, included_evidence_ids=sorted(delivered),
                            omitted_evidence_ids=sorted(original_ids-delivered),
                            included_fact_keys=sorted(data.get("facts", {})) if isinstance(data.get("facts"), dict) else [],
                            omitted_fact_keys=sorted(original_records-set(data.get("facts", {}))) if isinstance(data.get("facts"), dict) else [],
                            delivered_knowledge_ids=knowledge_ids(data),
                            omitted_knowledge_ids=sorted(set(original_knowledge)-set(knowledge_ids(data))),
                            omitted_components=list(omitted), estimate_method="utf8_bytes_calibrated_monotone_plus_template_allowance")


# Optional raw paths already summarized by the server's deterministic engines.
# Retain dates/as_of and typed units; never remove scalar facts through this list.
_BULK = {"dates", "portfolio_index", "benchmark_index", "rolling_correlation",
         "recent_index", "trace", "paths", "correlation_matrix", "covariance_matrix"}


def _project_bulk(value, path, omitted):
    if isinstance(value, dict):
        for k in list(value):
            loc = f"{path}.{k}"
            if k in _BULK and isinstance(value[k], (dict, list)):
                value.pop(k)
                omitted.append(loc)
            elif k == "history" and isinstance(value[k], list) and len(value[k]) > 2 and all(isinstance(r, dict) and "end" in r for r in value[k]):
                # Annual periods: retain complete two latest records, never
                # retain a bare number without its period/provenance.
                value[k] = value[k][-2:]
                omitted.append(loc + "[:-2]")
            else:
                _project_bulk(value[k], loc, omitted)
    elif isinstance(value, list):
        for i, item in enumerate(value):
            _project_bulk(item, f"{path}[{i}]", omitted)


def compile_context(prompt, payload, *, context=None, min_answer=768, reasoning_reserve=0):
    context = capacity() if context is None else context
    if context not in {4096, 8192, 12288}:
        raise IntegrationUnavailable("Ollama: unsupported configured context")
    if isinstance(payload, Packet):
        # A previous stage or queued request may have raised the calibration
        # since this packet was compiled. Never reuse a stale lower estimate.
        updated=max(payload.estimate,estimate(prompt,payload.text))
        if payload.context != context or payload.prompt_hash != hashlib.sha256(prompt.encode()).hexdigest() or updated > context-min_answer-reasoning_reserve-SAFETY:
            raise IntegrationUnavailable("Ollama: compiled context mismatch")
        payload.estimate=updated
        return payload
    data = deepcopy(payload)
    original_ids = evidence_ids(data.get("facts"))
    original_knowledge = knowledge_ids(data)
    original_records = set(data.get("facts", {})) if isinstance(data.get("facts"), dict) else set()
    omitted=[]
    limit = min(7100 if context == 8192 else context, context - min_answer - reasoning_reserve - SAFETY)
    def fits():
        return estimate(prompt, encoded(data)) <= limit
    def finish():
        return Packet(data, prompt, context, omitted, original_ids, original_knowledge, original_records)
    if fits():
        return finish()
    # Only optional enrichments; keep the question, current scope, essential
    # facts, receipt manifest, top methodology and most recent follow-up.
    if "specialist_reports" in data:
        data.pop("specialist_reports"); omitted.append("specialist_reports")
    if fits(): return finish()
    library = data.get("library")
    if isinstance(library, dict):
        for group in ("examples","expert_examples"):
            examples=library.get(group)
            while isinstance(examples,list) and examples and not fits():
                examples.pop(); omitted.append(f"library.{group}[-1]")
    if fits(): return finish()
    previous=data.get("previous")
    while isinstance(previous, list) and len(previous)>1 and not fits():
        previous.pop(0); omitted.append("previous[0]")
    if fits(): return finish()
    _project_bulk(data.get("facts"), "facts", omitted)
    if fits(): return finish()
    context_data=data.get("context")
    if isinstance(context_data, dict) and "articles" in data and "event" in data:
        related=context_data.get("related")
        while isinstance(related, list) and related and not fits():
            related.pop(); omitted.append("context.related[-1]")
        # Never discard the applicable sector mechanism or article evidence.
    if fits(): return finish()
    if isinstance(library, dict):
        notes=library.get("notes")
        while isinstance(notes, list) and len(notes)>1 and not fits():
            notes.pop(); omitted.append("library.notes[-1]")
    if fits(): return finish()
    if isinstance(library,dict):
        cards=library.get("expert_cards")
        while isinstance(cards,list) and len(cards)>1 and not fits():
            cards.pop(); omitted.append("library.expert_cards[-1]")
    if fits(): return finish()
    # Explicit abstention instead of sending a misleading incomplete dossier.
    raise IntegrationUnavailable("Ollama: mandatory context exceeds configured capacity")


def staged_contexts(prompt,payload,*,context=None,min_answer=768,max_stages=3):
    """Bounded partition of whole evidence records after normal compilation fails.

    A source record stays intact, except explicitly keyed multi-asset tool
    records can be partitioned by asset without changing receipt paths.
    Never substitute a model-written summary for original evidence. Stage
    results are partial views, not a joined/cross-stage valuation.
    """
    context=capacity() if context is None else context
    facts=payload.get("facts")
    if not isinstance(facts,dict) or not facts:
        raise IntegrationUnavailable("Ollama: no partitionable evidence")
    groups=[];unsent=[]
    def build(group):
        data={k:deepcopy(v) for k,v in payload.items() if k not in {"facts","evidence_receipts"}}
        data["facts"]=group
        receipts=chat_guard.manifest(group,limit=8)
        if receipts:data["evidence_receipts"]=receipts
        return compile_context(prompt,data,context=context,min_answer=min_answer)
    def merge(a,b):
        result=deepcopy(a)
        for k,v in b.items():
            if k in result:
                result[k].update(v)
            else:result[k]=v
        return result
    current={}
    for key,row in facts.items():
        try:
            build({key:row})
            atomic=[{key:row}]
        except IntegrationUnavailable:
            if key.startswith(("tool_fundamentals_","tool_history_")) and isinstance(row,dict) and len(row)>1 and all(isinstance(v,dict) for v in row.values()):
                atomic=[{key:{asset:value}} for asset,value in row.items()]
            else:
                unsent.append(key);continue
        for atom in atomic:
            try:build(atom)
            except IntegrationUnavailable:
                sub=list(atom[key]) if isinstance(atom[key],dict) and len(atom[key])==1 else []
                unsent.append(key+("." +sub[0] if sub else ""));continue
            candidate=merge(current,atom)
            try:build(candidate)
            except IntegrationUnavailable:
                if current:groups.append(current)
                current=atom
            else:current=candidate
    if current:groups.append(current)
    for group in groups[max_stages:]:
        unsent.extend(group)
    packets=[build(group) for group in groups[:max_stages]]
    actual=set().union(*(evidence_ids(p["facts"]) for p in packets))
    manifest=dict(stage_count=len(packets),unsent_records=sorted(set(unsent)),
                  omitted_evidence_ids=sorted(evidence_ids(facts)-actual),
                  included_evidence_ids=sorted(actual),status="staged_partial")
    return packets,manifest
