"""Consolidated V8.1 owner acceptance using existing private chat/news pipeline.

No mocked inference, provider credentials in reports, or production database.
"""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from collections import Counter

import httpx
from dotenv import load_dotenv
import providers
import context_builder
import news_v2_acceptance
import news_acceptance
import live
import live_market
import live_profiles
import economic_calendar
import newsroom
import news_events
import store
import chat_evidence
import portfolio_chat
import ai_acceptance_review
from v7_actual_acceptance import CASE_FILE, CASE_SHA256

ROOT=Path(__file__).resolve().parents[1]
CASE_PATH=Path(__file__).with_name("v81_acceptance_cases.json")
CASE_SHA256_V81="2b5c46edf6cde8ac52ab2b09ce5688f5aad9751f9aa93b6e534bc0a75e61ca76"
PROVIDERS=("EODHD_API_KEY","TWELVE_DATA_API_KEY","SEC_USER_AGENT","COINGECKO_API_KEY","MARKETAUX_API_KEY","FRED_API_KEY")
RUBRIC={"factual_numerical_accuracy":25,"economic_reasoning":20,"evidence_coverage":15,"direct_usefulness":15,
        "balanced_analysis":10,"uncertainty":5,"communication":10}


def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def app_commit():
    try:
        return subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True,timeout=5,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.SubprocessError):
        return None



def application_fingerprint():
    paths=sorted([*ROOT.glob("backend/*.py"),*ROOT.glob("backend/*.json"),*ROOT.glob("backend/*.tsv"),*ROOT.glob("src/*.tsx"),*ROOT.glob("src/*.ts"),ROOT/"package-lock.json",ROOT/"backend/requirements.txt"])
    h=hashlib.sha256()
    for path in paths:
        h.update(path.relative_to(ROOT).as_posix().encode());h.update(b"\0");h.update(path.read_bytes().replace(b"\r\n",b"\n"));h.update(b"\0")
    return h.hexdigest()


def system_memory():
    try:
        if os.name=="nt":
            import ctypes
            class Memory(ctypes.Structure):
                _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ("total","available","page_total","page_available","virtual_total","virtual_available","extended")]
            info=Memory();info.length=ctypes.sizeof(info)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):raise OSError()
            return dict(status="measured",total_bytes=int(info.total),available_bytes=int(info.available))
        page=os.sysconf("SC_PAGE_SIZE")
        return dict(status="measured",total_bytes=page*os.sysconf("SC_PHYS_PAGES"),available_bytes=page*os.sysconf("SC_AVPHYS_PAGES"))
    except (OSError,ValueError,AttributeError):return {"status":"not_available"}


async def preflight():
    model=os.getenv("OLLAMA_MODEL","")
    result=dict(application_commit=app_commit(),application_fingerprint=application_fingerprint(),ram=system_memory(),model_configured=bool(model),model_tag=model or None,
                provider_configuration={k:bool(os.getenv(k)) for k in PROVIDERS},market_cap_opt_in=os.getenv("CLARITY_AI_MARKET_CAP")=="1",gpu=news_v2_acceptance.device_metrics(),
                requested_context=context_builder.capacity(),requested_thinking=os.getenv("CLARITY_AI_THINK")=="1",
                status="BLOCKED_EXTERNAL")
    try:
        async with httpx.AsyncClient(timeout=5,trust_env=False) as client:
            base=providers.model_url()
            async def get(path):
                r=await client.get(base+path);r.raise_for_status();return r.json()
            result["ollama_version"]=(await get("/api/version")).get("version")
            tag=next((x for x in (await get("/api/tags")).get("models",[]) if x.get("name")==model),None)
            if not model or not tag or not model.lower().startswith("qwen3:8b"):
                result["reason"]="Configured reference Qwen3 8B not installed";return result
            r=await client.post(base+"/api/show",json={"model":model});r.raise_for_status();show=r.json()
            limits={k:v for k,v in show.get("model_info",{}).items() if k.endswith(".context_length") and type(v) is int}
            active=next((x for x in (await get("/api/ps")).get("models",[]) if x.get("name")==model or x.get("model")==model),{})
            result.update(model_digest=tag.get("digest"),quantization=show.get("details",{}).get("quantization_level"),
                          supported_context=limits,capabilities=show.get("capabilities",[]),
                          placement={k:active.get(k) for k in ("size","size_vram","context_length")},
                          status="PREFLIGHT_OK" if tag.get("digest") else "BLOCKED_EXTERNAL")
            if limits and result["requested_context"]>min(limits.values()):
                result.update(status="BLOCKED_EXTERNAL",reason="Configured context exceeds model-reported capability")
    except (httpx.HTTPError,ValueError,TypeError,KeyError,providers.IntegrationUnavailable) as exc:
        result["reason"]=type(exc).__name__
    return result


def cases(mode):
    raw=CASE_PATH.read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(raw).hexdigest()!=CASE_SHA256_V81:
        raise ValueError("Frozen V8.1 development corpus changed")
    result=json.loads(raw)
    # Verify original V7 battery still matches its baseline.
    if hashlib.sha256(CASE_FILE.read_bytes().replace(b"\r\n",b"\n")).hexdigest()!=CASE_SHA256:
        raise ValueError("V7 baseline dataset changed")
    if len({r["question"] for r in result})!=len(result) or len(result)<100:
        raise ValueError("V8.1 case corpus is incomplete")
    if mode=="Smoke":
        result=[r for r in result if r.get("smoke")]
        if len(result)!=12: raise ValueError("Smoke must contain 12 distinct cases")
    return result,hashlib.sha256(raw).hexdigest()


def redact(value):
    # Only fixture holdings and public data are evaluated. Defence in depth:
    # strip configured secret values even if accidentally returned by a provider.
    secrets=[os.getenv(k) for k in PROVIDERS if k!="SEC_USER_AGENT" and len(os.getenv(k,""))>=8]
    if isinstance(value,str):
        for secret in secrets: value=value.replace(secret,"[REDACTED]")
        return value
    if isinstance(value,dict): return {k:redact(v) for k,v in value.items() if k.lower() not in chat_evidence.PRIVATE}
    if isinstance(value,list): return [redact(v) for v in value]
    return value


def write(path,report):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(redact(report),ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    tmp.replace(path)


async def evaluate_case(case,previous):
    q=case["question"]
    row=dict(id=case["id"],question=q,expected_mode=case.get("expected_mode"),expected_tools=case.get("expected_tools"),
             reference_requirements=case.get("requirements"),independent_review={"scores":{k:None for k in RUBRIC},"critical_error":None,"status":"pending"})
    start=time.monotonic()
    try:
        req=live.AnalyticalQuestion(question=q,revision="v81-acceptance",visible_positions={"AAPL":2,"BTC":0.1} if case.get("portfolio") else {},previous=previous[-4:] if case.get("followup") else [])
        answer=await live.chat(req)
        trace=answer.get("diagnostics",{});meta=trace.get("synthesis",{})
        evidence=redact(answer.get("sources",{}))
        complete=bool(meta.get("status")=="complete" and meta.get("stop")=="stop" and (meta.get("generated_tokens") or 0)>0 and trace.get("outcome")=="completed_synthesis")
        row.update(answer=answer.get("answer"),response_status=answer.get("status"),actual_mode=trace.get("mode"),
                   evidence_snapshot=evidence,evidence_hash=digest(evidence),diagnostics=trace,completed_generation=complete,
                   actual_generation_attempt=bool(meta.get("request_started") or meta.get("request_ms") is not None),outcome=trace.get("outcome","direct_or_unclassified"))
    except Exception as exc:
        row.update(response_status="error",error_type=type(exc).__name__,completed_generation=False,actual_generation_attempt=False,outcome="error")
    row["elapsed_ms"]=round((time.monotonic()-start)*1000)
    row["answer_sha256"]=ai_acceptance_review.answer_hash(row.get("answer"))
    return row


def metrics(rows,planned):
    attempted=len(rows); actual=sum(bool(r.get("actual_generation_attempt")) for r in rows)
    complete=sum(bool(r.get("completed_generation")) for r in rows)
    truncation=sum(any(t.get("stop") in {"length","context_overrun"} for t in r.get("diagnostics",{}).get("inference",[]) if t.get("profile") in {"analysis","report","simple"}) for r in rows if r.get("actual_generation_attempt"))
    labeled_intent=[r for r in rows if r.get("expected_mode")]
    labeled_tools=[r for r in rows if isinstance(r.get("expected_tools"),list)]
    expected=selected=relevant=0
    for r in labeled_tools:
        target=set(r["expected_tools"])
        used={t["tool"] for t in r.get("diagnostics",{}).get("tools",[]) if t.get("tool")}
        expected+=len(target);selected+=len(used);relevant+=len(target&used)
    return dict(planned=planned,attempted=attempted,remaining=planned-attempted,actual_generation_attempts=actual,completed_generations=complete,
                intent_labeled_count=len(labeled_intent),intent_accuracy=sum(r.get("actual_mode")==r["expected_mode"] for r in labeled_intent)/len(labeled_intent) if labeled_intent else None,
                tool_labeled_count=len(labeled_tools),essential_tool_recall=relevant/expected if expected else None,tool_precision=relevant/selected if selected else None,
                fallback_rate=sum(r.get("outcome")=="fallback" for r in rows)/attempted if attempted else None,
                truncation_rate=truncation/actual if actual else None,truncation_denominator=actual,
                outcomes=dict(Counter(r.get("outcome") for r in rows)),independent_review_count=0,independent_mean_quality=None)


async def run_questions(args,report):
    planned,sha=cases(args.mode);report["dataset_sha256"]=sha
    report["dataset_type"]="authored development/replay corpus; not independently frozen holdout"
    report["metrics"]=metrics([],len(planned));report["rubric"]=RUBRIC;report["rows"]=[]
    if report["preflight"]["status"]!="PREFLIGHT_OK" or not args.allow_provider_requests:
        report["status"]="BLOCKED_EXTERNAL";report["reason"]="Actual local model and explicit provider authorization required";return
    identity={k:report["preflight"].get(k) for k in ("application_commit","application_fingerprint","model_digest","requested_context","requested_thinking")}
    report["resume_identity"]=identity
    if args.resume and args.report.exists():
        prior=json.loads(args.report.read_text(encoding="utf-8"))
        if prior.get("dataset_sha256")!=sha or prior.get("resume_identity")!=identity or prior.get("mode")!=args.mode:
            raise ValueError("Resume identity mismatch")
        report["rows"]=prior["rows"]
        if [r["id"] for r in report["rows"]]!=[r["id"] for r in planned[:len(report["rows"])]]:raise ValueError("Resume case sequence mismatch")
    deadline=time.monotonic()+args.max_minutes*60
    previous=[r["question"] for r in report["rows"][-4:]]
    for case in planned[len(report["rows"]):]:
        if time.monotonic()>=deadline:break
        try:
            async with asyncio.timeout(max(1,deadline-time.monotonic())):
                row=await evaluate_case(case,previous)
        except TimeoutError:
            row=dict(id=case["id"],question=case["question"],outcome="evaluation_deadline",response_status="error",actual_generation_attempt=False,completed_generation=False)
        report["rows"].append(row);previous.append(case["question"])
        report["metrics"]=metrics(report["rows"],len(planned))
        report["status"]="IN_PROGRESS";write(args.report,report)
    report["metrics"]=metrics(report["rows"],len(planned))
    report["status"]="AWAITING_INDEPENDENT_REVIEW" if report["metrics"]["remaining"]==0 else "PAUSED"


async def run_news(args,report):
    if not args.allow_provider_requests:
        report.update(status="BLOCKED_EXTERNAL",reason="Explicit provider authorization required");return
    for source in ["fed","ecb"]+(["sec"] if os.getenv("SEC_USER_AGENT") else [])+(["marketaux"] if os.getenv("MARKETAUX_API_KEY") else []):
        await newsroom.poll_source(source)
    report["news_coverage"]=newsroom.coverage()
    report["calendar_fetch"]=await economic_calendar.refresh()
    report["calendar"]=economic_calendar.upcoming()
    report["fomc_fetch"]=await economic_calendar.refresh_fomc()
    report["fomc_calendar"]=economic_calendar.fomc_upcoming()
    if report["preflight"]["status"]=="PREFLIGHT_OK":
        report["semantic"]=await news_acceptance.model_examples(public_events=store.records(news_events.EVENTS))
    else:report["semantic"]={"status":"BLOCKED_EXTERNAL","evaluated":0}
    report["status"]="AWAITING_INDEPENDENT_REVIEW" if report["semantic"].get("evaluated",0) else "BLOCKED_EXTERNAL"


def compare(args,report):
    if not args.baseline or not args.candidate: raise ValueError("Compare requires two reports")
    a,b=(json.loads(p.read_text(encoding="utf-8")) for p in (args.baseline,args.candidate))
    matching=a.get("dataset_sha256")==b.get("dataset_sha256") and a.get("dataset_sha256") is not None and a.get("preflight",{}).get("model_digest")==b.get("preflight",{}).get("model_digest") and a.get("preflight",{}).get("model_digest") is not None
    rows_a={r["id"]:r for r in a.get("rows",[])};rows_b={r["id"]:r for r in b.get("rows",[])}
    common=[i for i in rows_a.keys()&rows_b.keys() if rows_a[i].get("evidence_hash") and rows_a[i]["evidence_hash"]==rows_b[i].get("evidence_hash")]
    report.update(status="AWAITING_INDEPENDENT_REVIEW" if matching and common else "BLOCKED_COMPARABILITY",matched_evidence_cases=len(common),matching_dataset_and_model=matching,independent_score=None)
    # Blind reviewer pairs only for identical evidence. Deterministic order
    # derived from ID, not response length or quality.
    report["pairs"]=[dict(id=i,question=rows_a[i]["question"],answers=[rows_a[i].get("answer"),rows_b[i].get("answer")] if int(hashlib.sha256(i.encode()).hexdigest(),16)%2 else [rows_b[i].get("answer"),rows_a[i].get("answer")]) for i in sorted(common)] if matching else []


async def compare_arms(case,previous,checkpoint=None,*,matched_evidence_only=False):
    """Run full live pipeline once to obtain exact packed public/fixture evidence.
    Compare three isolated arms against this same packet, without feeding
    answers between arms. Hidden reasoning is never stored."""
    captured={}
    def capture(prompt,packet):
        captured.update(prompt=prompt,packet=packet)
    token=portfolio_chat.acceptance_packet_observer.set(capture)
    try:full=await evaluate_case(case,previous)
    finally:portfolio_chat.acceptance_packet_observer.reset(token)
    row=dict(id=case["id"],question=case["question"],full_pipeline=full,arms={},
             status="incomplete")
    if checkpoint:checkpoint(row)
    packet=captured.get("packet")
    if packet is None:
        row["reason"]="No single compiled pipeline context; comparison not possible";return row
    facts=packet["facts"];shared_hash=digest(facts)
    row["packed_evidence_sha256"]=shared_hash
    row["packed_evidence"]=facts
    base_prompt="Odpowiedz po polsku jako analityk ekonomiczny. Nie wymyślaj faktów ani źródeł. Oddziel obserwację, interpretację i scenariusz."
    # Base arm intentionally has no verified evidence. Other arms must
    # retain exactly the same evidence as full pipeline, not merely same tools.
    common=dict(question=case["question"],facts=facts)
    if packet.get("evidence_receipts"):common["evidence_receipts"]=packet["evidence_receipts"]
    example_context={k:packet.get("library",{}).get(k,[]) for k in ("expert_examples","examples")}
    arms = [("base_qwen",dict(question=case["question"],facts={})), ("verified_evidence",common)]
    if matched_evidence_only:
        import expert_library
        reference = expert_library.retrieve(case["question"], packet.get("intent", []), mode=packet.get("analytical_mode"))
        example_context.update(expert_examples=reference.get("expert_examples", [])[:1],
                               expert_cards=reference.get("expert_cards", [])[:2])
        arms.pop(0)
    arms.append(("evidence_and_examples", dict(common, library=dict(example_context, policy="Przykłady wyłącznie syntetyczne; ich liczby nie są dowodami."))))
    for label,request in arms:
        rec=dict(status="not_started",actual_generation=False,answer=None)
        start=time.monotonic();ctx=providers.ollama_trace.set(())
        try:
            packed=providers.prepare_context(base_prompt,request)
            rec["evidence_hash"]=digest(packed["facts"])
            if label!="base_qwen" and rec["evidence_hash"]!=shared_hash:
                rec["status"]="incomparable_context";continue
            if label=="evidence_and_examples" and not any(packed.get("library",{}).get(k) for k in example_context):
                rec["status"]="no_example_delivered";continue
            rec["answer"]=await providers.local_completion(providers.config("OLLAMA_MODEL"),base_prompt,packed,None)
            trace=list(providers.ollama_trace.get())
            meta=trace[-1] if trace else {}
            rec.update(status=meta.get("status","unmeasured"),actual_generation=bool(meta.get("request_started")),
                       completed=meta.get("status")=="complete" and meta.get("stop")=="stop" and (meta.get("generated_tokens") or 0)>0,
                       context_receipt=packed.receipt,inference=trace,answer_sha256=ai_acceptance_review.answer_hash(rec["answer"]))
            if matched_evidence_only:
                from chat_guard import validate
                rec["claim_validation"] = validate(rec["answer"], facts, presented=packed["facts"])
                rec["claim_validation"] += portfolio_chat.asset_defects(
                    rec["answer"], facts, scenario=any(k.startswith("tool_asset_scenario_") for k in facts))
        except (ValueError,TypeError,TimeoutError,providers.IntegrationUnavailable) as exc:
            trace=list(providers.ollama_trace.get())
            rec.update(status="unavailable",error_type=type(exc).__name__,inference=trace,actual_generation=any(x.get("request_started") for x in trace))
        except asyncio.CancelledError:
            trace=list(providers.ollama_trace.get())
            rec.update(status="cancelled",inference=trace,actual_generation=any(x.get("request_started") for x in trace))
            raise
        finally:
            rec["elapsed_ms"]=round((time.monotonic()-start)*1000)
            row["arms"][label]=rec
            providers.ollama_trace.reset(ctx)
            if checkpoint:checkpoint(row)
    if full.get("completed_generation") and all(r.get("completed") for r in row["arms"].values()):
        row["status"]="observed_three_arm_comparison" if matched_evidence_only else "observed_four_arm_comparison"
    return row


async def run_comparison(args,report):
    planned,sha=cases(args.comparison_set)
    report.update(dataset_sha256=sha,comparison_set=args.comparison_set,rows=[],rubric=RUBRIC,
                  status="BLOCKED_EXTERNAL",review_status="independent_review_pending")
    if report["preflight"]["status"]!="PREFLIGHT_OK" or not args.allow_provider_requests:
        report["reason"]="Actual local model and explicit provider authorization required";return
    identity={k:report["preflight"].get(k) for k in ("application_commit","application_fingerprint","model_digest","requested_context","requested_thinking")}
    report["resume_identity"]=identity
    if args.resume and args.report.exists():
        prior=json.loads(args.report.read_text(encoding="utf-8"))
        if prior.get("resume_identity")!=identity or prior.get("dataset_sha256")!=sha or prior.get("comparison_set")!=args.comparison_set:
            raise ValueError("Comparison resume identity mismatch")
        report["rows"]=prior["rows"]
        if [r["id"] for r in report["rows"]]!=[r["id"] for r in planned[:len(report["rows"])]]:raise ValueError("Comparison resume sequence mismatch")
    deadline=time.monotonic()+args.max_minutes*60
    previous=[r["question"] for r in report["rows"][-4:]]
    for case in planned[len(report["rows"]):]:
        if time.monotonic()>=deadline:break
        progress=dict(id=case["id"],question=case["question"],status="in_progress",arms={})
        report["rows"].append(progress)
        def checkpoint(row):
            progress.update(row)
            report["status"]="IN_PROGRESS";write(args.report,report)
        checkpoint(progress)
        try:
            async with asyncio.timeout(max(1,deadline-time.monotonic())):row=await compare_arms(case,previous,checkpoint)
        except TimeoutError:
            row=dict(progress,status="evaluation_deadline")
        report["rows"][-1]=row;previous.append(case["question"])
        report["status"]="IN_PROGRESS";write(args.report,report)
    report["comparison_metrics"]=dict(planned=len(planned),attempted=len(report["rows"]),complete_four_arms=sum(r["status"]=="observed_four_arm_comparison" for r in report["rows"]))
    report["status"]="AWAITING_INDEPENDENT_REVIEW" if len(report["rows"])==len(planned) else "PAUSED"


async def execute(args):
    report=dict(mode=args.mode,preflight=await preflight(),status="NOT_RELEASE_READY",release_ready=False)
    if args.mode=="Preflight":report["status"]=report["preflight"]["status"]
    elif args.mode=="Compare":
        if args.run_comparison:await run_comparison(args,report)
        else:compare(args,report)
    elif args.mode=="Review":
        if not args.candidate or not args.reviewer_report:raise ValueError("Review requires candidate and reviewer report")
        candidate=json.loads(args.candidate.read_text(encoding="utf-8"))
        reviews=json.loads(args.reviewer_report.read_text(encoding="utf-8"))
        report["review_summary"]=ai_acceptance_review.evaluate_report(candidate,reviews,RUBRIC)
        report["status"]="REVIEW_IMPORTED_NOT_CERTIFIED"
    elif args.mode=="News":
        try:
            async with asyncio.timeout(args.max_minutes*60):await run_news(args,report)
        except TimeoutError:report["status"]="PAUSED"
    else:await run_questions(args,report)
    return report


def main():
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=["Preflight","Smoke","Full","News","Compare","Review"],default="Preflight")
    p.add_argument("--report",type=Path,required=True);p.add_argument("--allow-provider-requests",action="store_true");p.add_argument("--resume",action="store_true")
    p.add_argument("--run-comparison",action="store_true");p.add_argument("--comparison-set",choices=["Smoke","Full"],default="Smoke")
    p.add_argument("--reviewer-report",type=Path)
    p.add_argument("--max-minutes",type=int,default=180);p.add_argument("--baseline",type=Path);p.add_argument("--candidate",type=Path)
    args=p.parse_args()
    if not 1<=args.max_minutes<=720:p.error("max-minutes must be 1..720")
    load_dotenv(Path(__file__).with_name(".env"));load_dotenv(ROOT/".env")
    with tempfile.TemporaryDirectory(prefix="clarity-v81-") as tmp:
        os.environ["CLARITY_DB"]=str(Path(tmp)/"acceptance.sqlite");os.environ["DATABASE_URL"]=""
        with news_v2_acceptance.GPUSampler() as sampler:report=asyncio.run(execute(args))
        report["gpu_samples"]=sampler.report()
    write(args.report,report);print(report["status"])
    return 0 if report["status"] in {"PREFLIGHT_OK","AWAITING_INDEPENDENT_REVIEW","REVIEW_IMPORTED_NOT_CERTIFIED"} else 2


if __name__=="__main__":raise SystemExit(main())
