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
    paths=sorted([*ROOT.glob("backend/*.py"),*ROOT.glob("backend/*.json"),*ROOT.glob("src/*.tsx"),*ROOT.glob("src/*.ts"),ROOT/"package-lock.json",ROOT/"backend/requirements.txt"])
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
                provider_configuration={k:bool(os.getenv(k)) for k in PROVIDERS},gpu=news_v2_acceptance.device_metrics(),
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
    return row


def metrics(rows,planned):
    attempted=len(rows); actual=sum(bool(r.get("actual_generation_attempt")) for r in rows)
    complete=sum(bool(r.get("completed_generation")) for r in rows)
    truncation=sum(any(t.get("stop") in {"length","context_overrun"} for t in r.get("diagnostics",{}).get("inference",[]) if t.get("profile") in {"analysis","report","simple"}) for r in rows if r.get("actual_generation_attempt"))
    return dict(planned=planned,attempted=attempted,remaining=planned-attempted,actual_generation_attempts=actual,completed_generations=complete,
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


async def execute(args):
    report=dict(mode=args.mode,preflight=await preflight(),status="NOT_RELEASE_READY",release_ready=False)
    if args.mode=="Preflight":report["status"]=report["preflight"]["status"]
    elif args.mode=="Compare":compare(args,report)
    elif args.mode=="News":
        try:
            async with asyncio.timeout(args.max_minutes*60):await run_news(args,report)
        except TimeoutError:report["status"]="PAUSED"
    else:await run_questions(args,report)
    return report


def main():
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=["Preflight","Smoke","Full","News","Compare"],default="Preflight")
    p.add_argument("--report",type=Path,required=True);p.add_argument("--allow-provider-requests",action="store_true");p.add_argument("--resume",action="store_true")
    p.add_argument("--max-minutes",type=int,default=180);p.add_argument("--baseline",type=Path);p.add_argument("--candidate",type=Path)
    args=p.parse_args()
    if not 1<=args.max_minutes<=720:p.error("max-minutes must be 1..720")
    load_dotenv(Path(__file__).with_name(".env"));load_dotenv(ROOT/".env")
    with tempfile.TemporaryDirectory(prefix="clarity-v81-") as tmp:
        os.environ["CLARITY_DB"]=str(Path(tmp)/"acceptance.sqlite");os.environ["DATABASE_URL"]=""
        with news_v2_acceptance.GPUSampler() as sampler:report=asyncio.run(execute(args))
        report["gpu_samples"]=sampler.report()
    write(args.report,report);print(report["status"])
    return 0 if report["status"] in {"PREFLIGHT_OK","AWAITING_INDEPENDENT_REVIEW"} else 2


if __name__=="__main__":raise SystemExit(main())
