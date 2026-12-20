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

VERSION = "v8.1-context-1"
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
    # No tokenizer is available here. Include chat-template and bounded retry
    # instruction allowance; reconcile against prompt_eval_count after inference.
    return 256 + (len(prompt.encode()) + len(text.encode()) + 2) // 3


def evidence_ids(facts):
    return {row.id for row in chat_guard.evidence_rows(facts)} if isinstance(facts, dict) else set()


def knowledge_ids(data):
    library = data.get("library") or {}
    notes={str(n["source"]) for n in library.get("notes", []) if isinstance(n,dict) and n.get("source")} if isinstance(library,dict) else set()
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
                            omitted_components=list(omitted), estimate_method="utf8_bytes_div3_plus_template_allowance")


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
        if payload.context != context or payload.prompt_hash != hashlib.sha256(prompt.encode()).hexdigest() or payload.estimate > context-min_answer-reasoning_reserve-SAFETY:
            raise IntegrationUnavailable("Ollama: compiled context mismatch")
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
        examples = library.get("examples")
        while isinstance(examples, list) and examples and not fits():
            examples.pop(); omitted.append("library.examples[-1]")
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
    # Explicit abstention instead of sending a misleading incomplete dossier.
    raise IntegrationUnavailable("Ollama: mandatory context exceeds configured capacity")
