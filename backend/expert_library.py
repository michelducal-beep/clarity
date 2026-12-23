"""Versioned, original, source-referenced research context. Not observations.

The legacy domain rank remains frozen for previous benchmark comparability.
Fine-grained expert records are retrieved independently on the active path.
"""
from collections import Counter
import csv
from functools import lru_cache
import hashlib
import json
from math import log
from pathlib import Path
import re
import chat_library
import expert_history

ROOT=Path(__file__).parent
VERSION="clarity-expert-1.0"
REVIEW="author_compiled_independent_review_pending"
SOURCES={
 "bls":"https://www.bls.gov/opub/hom/cpi/concepts.htm",
 "bls-labor":"https://www.bls.gov/cps/lfcharacteristics.htm",
 "fed":"https://www.federalreserve.gov/monetarypolicy/monetary-policy-what-are-its-goals-how-does-it-work.htm",
 "imf":"https://www.imf.org/en/publications/fandd/issues/series/back-to-basics/fiscal-policy",
 "bea":"https://www.bea.gov/data/gdp/gross-domestic-product",
 "sec":"https://www.sec.gov/about/reports-publications/beginners-guide-financial-statements",
 "sec-api":"https://www.sec.gov/search-filings/edgar-application-programming-interfaces",
 "valuation":"https://pages.stern.nyu.edu/adamodar/New_Home_Page/lectures/approach.html",
 "dcf":"https://pages.stern.nyu.edu/~adamodar/New_Home_Page/eqlect.htm",
 "terminal":"https://pages.stern.nyu.edu/adamodar/New_Home_Page/littlebook/terminalvalue.htm",
 "pb":"https://pages.stern.nyu.edu/adamodar/New_Home_Page/datafile/pbvdata.html",
 "investor":"https://www.investor.gov/introduction-investing/investing-basics/investment-products",
 "bonds":"https://www.investor.gov/introduction-investing/investing-basics/investment-products/bonds-or-fixed-income-products/bonds",
 "eia":"https://www.eia.gov/finance/markets/crudeoil/balance.php",
 "naic":"https://content.naic.org/glossary-insurance-terms",
 "sector":"https://pages.stern.nyu.edu/adamodar/New_Home_Page/datafile/psdata.html",
}
TOOLS={
 "macro":["macro"],"corporate":["fundamentals"],"valuation":["fundamentals","quotes"],
 "market":["history","news"],"assets":["asset_intelligence"],"sectors":["fundamentals","news"]
}
MODE_DOMAINS={
 "GENERAL_ECONOMICS":{"macro"}, "GENERAL_INVESTING":{"assets","valuation"},
 "ASSET_INVESTMENT_ANALYSIS":{"valuation","corporate","sectors"}, "CURRENT_MARKET_ANALYSIS":{"macro","market"},
 "EVENT_ANALYSIS":{"macro","market"}, "FUTURE_EVENT_ANALYSIS":{"market","macro"},
 "PORTFOLIO_ANALYSIS":{"assets","market"}, "INVESTMENT_SIMULATION":{"market","assets"},
}


def _rows(name, required):
    with (ROOT/name).open(encoding="utf-8",newline="") as src:
        reader=csv.DictReader(src,delimiter="|")
        if set(reader.fieldnames or [])!=set(required):raise ValueError("Invalid expert catalog schema")
        rows=list(reader)
    if any(set(r)!=set(required) or not all(isinstance(v,str) and v.strip() for v in r.values()) for r in rows):
        raise ValueError("Incomplete expert catalog record")
    return rows


@lru_cache(maxsize=1)
def catalog():
    cards={}
    rows=_rows("expert_cards.tsv","id domain source keywords problem method mechanism data calculation condition counterexample error limit".split())
    for r in rows:
        key=r["id"]
        if key in cards or not re.fullmatch(r"[a-z0-9-]+",key) or r["domain"] not in TOOLS or r["source"] not in SOURCES:
            raise ValueError("Invalid expert card")
        cards[key]=dict(id=key,domain=r["domain"],terms=r["keywords"],financial_problem=r["problem"],methodology=r["method"],
          economic_mechanism=r["mechanism"],required_data=r["data"],calculation=r["calculation"],applicability=r["condition"],
          counterexample=r["counterexample"],common_error=r["error"],limitations=r["limit"],
          source_references=[SOURCES[r["source"]]],source_role="methodological reference; original explanation, not a quotation or live financial evidence",
          review_status=REVIEW,version=VERSION)
    examples={}
    for r in _rows("expert_examples.tsv","card question fixture reference_answer negative_case check".split()):
        key=r["card"];card=cards[key];eid="example-"+key
        if eid in examples:raise ValueError("Duplicate expert example")
        examples[eid]=dict(id=eid,card_id=key,question=r["question"],intent=card["financial_problem"],required_evidence=card["required_data"],
          selected_tools=TOOLS[card["domain"]],source_context=card["source_references"],methodology=card["methodology"],
          fixture=r["fixture"],reference_answer=r["reference_answer"],positive_case=card["applicability"],
          negative_case=r["negative_case"],economic_explanation=card["economic_mechanism"],material_uncertainty=card["limitations"],
          unacceptable_answer=r["negative_case"],evaluation_criteria=r["check"],kind="synthetic_educational",
          review_status=REVIEW,version=VERSION)
    historical=json.loads((ROOT/"expert_history.json").read_text(encoding="utf-8"))
    recs=historical["records"]
    if len({r["id"] for r in recs})!=len(recs) or any(r["source"]!=expert_history.SOURCE or r["status"]!="official_table_observation" or r["date"]>=historical["cutoff_exclusive"] for r in recs):raise ValueError("Invalid historical records")
    if len(cards)<100 or len(examples)<60 or len(recs)<30:raise ValueError("Expert inventory incomplete")
    return cards,examples,recs


def rank(question,intents=(),mode=None):
    cards,_,_=catalog()
    def tokens(text):
        text=re.sub(r"(?i)\bp\s*/\s*([ebs])\b",r"p\1",text)
        return chat_library._words(text)-chat_library._STOP
    norm=tokens(question)
    keywords={i:tokens(c["terms"]) for i,c in cards.items()}
    hits={w:{i for i,terms in keywords.items() if any(chat_library._matches(w,t) for t in terms)} for w in norm}
    ranked=[]
    for i,c in cards.items():
        # Direct lexical evidence required; contextual mode alone must not
        # retrieve unrelated cards for arbitrary or adversarial questions.
        words=[w for w in norm if i in hits[w]]
        if not words:continue
        score=sum(1+log((len(cards)+1)/(len(hits[w])+1)) for w in sorted(words))
        # DCF is frequently a generic term shared by several specialized
        # cards. Rank the base method first unless scope explicitly names reversal.
        if i=="dcf" and "dcf" in norm and not norm & {"reverse","odwrotny","implied"}:score+=2.0
        if i=="reverse-dcf" and "dcf" in norm and not norm & {"reverse","odwrotny","implied"}:score*=0.65
        if c["domain"] in MODE_DOMAINS.get(mode,()):score+=0.7
        if c["domain"]=="valuation" and "valuation" in intents:score+=0.5
        ranked.append((score,i))
    price_vs_value=any(w.startswith("cen") for w in norm) and any(w.startswith("wartosc") for w in norm)
    if price_vs_value:
        ranked=[(99.0,"valuation-balance")]+[(s,i) for s,i in ranked if i!="valuation-balance"]
    if mode=="ASSET_INVESTMENT_ANALYSIS" and "thesis" in intents:
        # Force the correct problem framing for informal purchase inquiries.
        ranked=[(100.0,"valuation-balance")]+[(s,i) for s,i in ranked if i!="valuation-balance"]
    return sorted(ranked,key=lambda x:(-x[0],x[1]))


def retrieve(question,intents=(),mode=None):
    cards,examples,historical=catalog()
    ranked=rank(question,intents,mode)
    selected=[cards[i] for _,i in ranked[:3]]
    # Bounded compact context, fully versioned originals remain in catalog.
    packed=[{k:c[k] for k in ("id","financial_problem","methodology","economic_mechanism","calculation","applicability","counterexample","limitations","source_references","review_status")} for c in selected]
    ex=next((examples["example-"+i] for _,i in ranked[:5] if "example-"+i in examples),None)
    example=[{k:ex[k] for k in ("id","question","fixture","reference_answer","unacceptable_answer","evaluation_criteria","kind")}] if ex else []
    return dict(version=VERSION,expert_cards=packed,expert_examples=example,
                historical_cases=expert_history.retrieve(question,historical),
                policy="Karty i przykłady to metoda, nie bieżące dowody. Liczby przykładów są syntetyczne; nie przypisuj ich użytkownikowi ani spółce. Przypadki historyczne to datowane obserwacje stóp, nie badania przyczynowe ani zwroty rynkowe.")


def coverage():
    cards,examples,historical=catalog()
    files={p:hashlib.sha256((ROOT/p).read_bytes().replace(b"\r\n",b"\n")).hexdigest() for p in ("expert_cards.tsv","expert_examples.tsv","expert_history.json")}
    return dict(version=VERSION,review_status=REVIEW,card_count=len(cards),example_count=len(examples),historical_observation_count=len(historical),
                historical_causal_study_count=0,domains=dict(Counter(c["domain"] for c in cards.values())),
                sourced_card_count=sum(bool(c["source_references"]) for c in cards.values()),source_urls=sorted(set(SOURCES.values())),
                artifacts_sha256=files,actual_llm_delivery="pending",independent_review_count=0)
