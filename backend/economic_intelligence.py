"""Public, versioned qualitative knowledge and explainable impact v2.
References are educational priors, NOT empirical estimates, verified edges,
or event-specific predictions. Portfolio exposure remains a separate input.
"""
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import store
import transmission

VERSION="economic-impact-v2.1"
LIBRARY_VERSION="sector-mechanisms-2"
ARCHIVE="economic_mechanisms_v1"
LEVELS=("unknown","low","moderate","high","very_high")

@lru_cache(maxsize=1)
def library():
    rows=json.loads(Path(__file__).with_name("sector_mechanisms.json").read_text())
    for row in rows:
        row.update(version=LIBRARY_VERSION,validation_status="reference_unvalidated",
                   evidence_type="editorial_conditional_mechanism",updated="2026-12-19",
                   limitations=["No empirical effect size or verified asset relationship",
                                "Source provides background, not independent review of this mechanism"])
    return rows

def seed():
    rows=library()
    records={r["id"]+":"+LIBRARY_VERSION:r for r in rows}
    missing=set(records)-set(store.batch(ARCHIVE,records))
    if missing:
        store.archive(ARCHIVE,{k:records[k] for k in missing})
    return rows

def _words(text):
    return set(re.findall(r"[^\W_]+",str(text).casefold()))

def related(event, registry=None, *, limit=5, cutoff=None, persist=False):
    """Use public category, terms and known sector labels only. No weights."""
    registry=registry or {}
    title=event.get("title","")
    text=" ".join([title,*[r.get("excerpt","") for r in event.get("article_evidence",[])[:4]]])
    tokens=_words(text)
    labels=set(event.get("categories") or [event.get("category")])
    # Broaden retrieval only. These aliases never create an issuer edge,
    # alter archived categories or supply empirical evidence.
    if tokens & {"retailers", "retailer", "retailing"}:
        tokens.add("retail")
    if tokens & {"commodity", "commodities", "surowce", "surowców"}:
        labels.add("commodities")
    if tokens & {"technology", "technologies", "technologia", "technologii"}:
        labels.add("technology")
    if re.search(r"\b(central bank|bank centralny)\b", text, re.I):
        labels.add("monetary")
    symbols={x.get("symbol") for x in event.get("tags",[])}
    symbols.update(x for x in registry if x.casefold() in tokens)
    sectors=set()
    for k,item in registry.items():
        if k in symbols or item.get("ticker") in symbols:
            if item.get("sector"):
                sectors.add(item["sector"].casefold())
    cutoff=cutoff or datetime.fromisoformat(event["published"])
    hits=[]
    for row in seed() if persist else library():
        # General reference predates event. The editorial card was written
        # now, so never use it as an empirical historical observation.
        if row["source_date"]>cutoff.date().isoformat():
            continue
        overlap=labels.intersection(row["topics"])
        matches=len(tokens.intersection(row["keywords"]))
        sector=row["sector"].casefold() in sectors
        if not overlap or not (sector or matches or row["sector"]=="Asset class" and matches):
            continue
        hits.append((4*sector+min(4,matches)+len(overlap),row["id"],row))
    return [r for _,_,r in sorted(hits,key=lambda t:(-t[0],t[1]))[:limit]]

# Severity concerns the type/scope of the reported event, NOT portfolio weights.
# Ordered categorical rules intentionally stay conservative and auditable.

def task_mechanisms(question, facts, mode, limit=2):
    """Reuse the existing conditional sector library for public chat.
    Method selection is not evidence that an issuer has a particular exposure.
    """
    if mode not in {"ASSET_INVESTMENT_ANALYSIS","EVENT_ANALYSIS","GENERAL_ECONOMICS","CURRENT_MARKET_ANALYSIS","FUTURE_EVENT_ANALYSIS"}:
        return []
    import unicodedata
    def plain(text):
        return unicodedata.normalize("NFKD",str(text).lower().replace("ł","l")).encode("ascii","ignore").decode()
    text=plain(question);words=set(re.findall(r"[a-z0-9]+",text))
    # Explicit sector words and verified provider registry descriptors only.
    descriptors=[]
    for key,payload in facts.items():
        if key.startswith("tool_fundamentals_") and isinstance(payload,dict):
            for profile in payload.values():
                if isinstance(profile,dict):
                    reg=profile.get("registry") or {}
                    descriptors.extend(str(reg.get(k) or "") for k in ("industry","sector","ticker","name"))
    descriptor_text=plain(" ".join(descriptors))
    words.update(re.findall(r"[a-z0-9]+",descriptor_text))
    aliases={"chip-supply":r"nvid|nvda|chip|polprzewodnik|semiconductor", "bank-rates":r"bank|jpmorgan|jpm\b|depozyt", "life-insurance":r"ubezpiecze.*zyci|life insurance", "property-insurance":r"ubezpiecz|insurance|reasekur", "bond-rate":r"obligac|bond|duration", "crypto-venue":r"bitcoin|btc|kryptowalut|crypto", "fund-exposure":r"etf|fundusz indeks|index fund"}
    matches=[]
    for card in library():
        keywords={plain(k) for k in card["keywords"]}
        n=len(words&keywords)
        explicit=bool(re.search(aliases.get(card["id"],r"(?!)"),text+" "+descriptor_text))
        if not (n or explicit):continue
        matches.append((n+3*explicit,card))
    return [{k:r[k] for k in ("id","description","condition","countercase","watch","source","source_date","validation_status")} for _,r in sorted(matches,key=lambda x:(-x[0],x[1]["id"]))[:limit]]

RULES=(
    ("systemic_failure",4,r"\b(bank run|systemic crisis|sovereign default|emergency rate decision|systemic banking crisis)\b"),
    ("business_continuity",4,r"\b(bankruptcy|insolvency|ceases operations|going concern|revokes? license)\b"),
    ("market_access",3,r"\b(export controls?|export ban|trade embargo|sanctions?|market access ban)\b"),
    ("material_guidance",3,r"\b(cuts? (?:annual |full.year )?(?:revenue |profit )?(?:guidance|forecast|outlook)|profit warning|raises? (?:annual |full.year )?(?:revenue |profit )?(?:guidance|forecast|outlook))\b"),
    ("policy_decision",3,r"\b(fed|ecb|central bank|boe|boj)\b.{0,80}\b(cuts?|raises?|hikes?|holds?|keeps?|leaves?|decision)\b"),
    ("major_earnings",2,r"\b(quarterly results|earnings|annual results|10-q|10-k|results above|results below)\b"),
    ("material_transaction",3,r"\b(acquisition|merger|takeover|buyout)\b"),
    ("economic_release",2,r"\b(inflation|cpi|payrolls?|unemployment|gdp)\b"),
    ("routine",1,r"\b(conference|webinar|product update|software update|minor update|conference presentation)\b"),
)
def assessment(event):
    title=event["title"]
    match=next(((key,level) for key,level,pattern in RULES if re.search(pattern,title,re.I)),("insufficient_scale_evidence",0))
    reason,level=match
    # Global scale is not identical to issuer scale. A severe issuer event
    # alone does not establish a systemic shock.
    global_level=level if reason in ("systemic_failure","policy_decision","economic_release") else 2 if reason=="market_access" else 0
    return dict(version=VERSION,calibration="uncalibrated_ordinal_heuristic",
                rule=reason,global_level=LEVELS[global_level],event_level=LEVELS[level],
                event_grade=level,global_grade=global_level,financial_scale=None,
                sector_level=LEVELS[level] if re.search(r"\b(sector|industry|industries|banking system|entire market)\b",title,re.I) else "unknown",
                confidence="official_source_report" if event.get("quality")=="official" else "source_report_unverified",
                direction="unknown",urgency="review" if level>=3 else "unknown",
                horizon="unknown",limitations=["Type-based severity, not measured economic loss or price change"])

def enrich(event,weights,registry,held=None):
    a=assessment(event)
    candidates=[]
    channel = transmission.note(event)
    conflict = bool(event.get("possible_conflicting_events"))
    a.update(transmission=channel, conflicting_reports=conflict,
             surprise={"status": "no_verified_consensus", "standardized": None},
             return_evidence="C", expected_return=None)
    held=set(weights) if held is None else set(held)
    claims=(event.get("semantic") or {}).get("claims",[])
    for key,link in event.get("evidence",{}).items():
        if key not in held or key not in registry or (key in weights and weights[key]<=0):
            continue
        r=registry[key]
        matching=[c for c in claims if c.get("kind")=="hypothesis" and c.get("subject") and str(c["subject"]).casefold() in {key.casefold(),str(r.get("ticker","")).casefold(),str(r.get("name","")).casefold()}]
        directions={c.get("direction","uncertain") for c in matching}
        direction=next(iter(directions)) if len(directions)==1 else "mixed" if directions else "unknown"
        if conflict or len(directions) > 1:
            direction = "mixed" if directions else "unknown"
        horizons = {c.get("horizon", "unknown") for c in matching}
        documented = link.get("evidence") not in (None, "headline_match", "article mention")
        grade=a["event_grade"] if link["kind"]=="direct" else min(a["event_grade"],2)
        candidates.append(dict(asset_id=key,ticker=r.get("ticker",key),name=r.get("name",key),sector=r.get("sector"),
            weight=weights.get(key),level=LEVELS[grade],grade=grade,direction=direction,
            direction_status="unverified_hypothesis" if matching else "unknown",
            relationship=link["kind"],evidence=link.get("evidence"),path=link.get("path"),
            link_fraction=link.get("fraction"),confidence_status="documented_link_not_event_effect",
            horizon=next(iter(horizons)) if len(horizons)==1 and not conflict else "unknown",
            qualitative_level="B" if documented and channel and not conflict else "C",
            transmission_id=channel["id"] if channel else None,
            reason="Rozbieżne przesłanki. Kierunek wymaga weryfikacji." if conflict or len(directions)>1 else
            matching[0]["statement"] if matching else
            ("Dopasowanie nazwy lub symbolu w nagłówku." if link.get("evidence")=="headline_match" else
             "Instrument oznaczony przez dostawcę." if link["kind"]=="direct" else
             "Udział w składzie ETF znanym w dniu publikacji." if link.get("relationship")=="holdings" else "Istnieje udokumentowane powiązanie pośrednie. Skala zmiany ceny nie jest znana."),
            evidence_ids=sorted({c["article_id"] for c in matching}),))
    candidates.sort(key=lambda r:(-r["grade"],-(r["weight"] or 0),r["asset_id"]))
    # Severity and verified relevance are primary; weights only break ties.
    # No undocumented position is inserted in the asset map.
    a.update(portfolio_level=LEVELS[max((r["grade"] for r in candidates),default=0)],
             portfolio_exposure=event.get("exposure"),
             affected_assets=candidates[:5],affected_count=len(candidates),
             ranking_group=2 if candidates else 1 if a["global_grade"]>=2 else 0,
             risk_share=None)
    return a

def ranking(event):
    a=event["impact_v2"]
    return (a["ranking_group"],max((r["grade"] for r in a["affected_assets"]),default=a["global_grade"]),
            a["event_grade"],event.get("effective_publication",event["published"]),event["id"])

def presentation(event,history,scenario_context,mechanisms):
    """Additive six-section model, usable without UI change or inference.
    Only individual validated claims go into the AI note; no new prose from
    an ungrounded model field. Unavailable model is explicitly not AI.
    """
    sem=event.get("semantic") or {}
    facts=[c for c in sem.get("claims",[]) if c["kind"]=="fact_reported"]
    hypotheses=[c for c in sem.get("claims",[]) if c["kind"]=="hypothesis"]
    parts=[c["statement"] for c in hypotheses[:2]]
    parts.extend(c["countercase"] for c in hypotheses[:1] if c.get("countercase"))
    note=" ".join(parts)
    words=len(note.split())
    a=event["impact_v2"]
    return dict(version="news-detail-v2",revision=event.get("revision"),
        sections={
            "what_happened":{"headline":event["title"],"source_reports":facts,"status":"reported_not_independently_verified"},
            "why_it_matters":{"transmission":a.get("transmission"),"note":note or None,"note_status":"unverified_ai_hypothesis" if note else "awaiting_or_missing_ai",
                              "words":words,"target_words":[60,100],"portfolio_exposure":a["portfolio_exposure"],
                              "impact":a["portfolio_level"],"mechanisms":mechanisms},
            "affected_assets":a["affected_assets"],
            "what_could_happen":{"conditional":scenario_context,"forecast":False},
            "what_to_watch":{"items":list(dict.fromkeys([r["watch"] for r in mechanisms]+[c["countercase"] for c in hypotheses if c.get("countercase")]))[:5],
                             "status":"conditional_reference" if mechanisms else "no_reference"},
            "sources_and_details":{"articles":event.get("article_evidence",[]),"historical_data":history,
                                   "methodology":VERSION,"limits":a["limitations"],"semantic_status":event.get("analysis_status")}},
        limitations=["No trade instruction; general mechanisms are not forecasts",
                     "No AI summary when no validated model hypothesis exists"])
