"""Owner-only real local inference and authorized-provider probe. No mocks, private ledger or cloud model."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import tempfile
from collections import Counter

import httpx
from dotenv import load_dotenv
import live
import providers
from news_v2_acceptance import GPUSampler, device_metrics

ROOT=Path(__file__).resolve().parents[1]
CASE_FILE=Path(__file__).with_name("v7_acceptance_cases.json")
CASE_SHA256="52d8c8f06a2fabb9ce87f7f40ea721d4abd891c9763b13ece202794e74b99f87"

async def run():
    data=CASE_FILE.read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(data).hexdigest()!=CASE_SHA256:
        raise ValueError("Frozen V7 acceptance dataset changed")
    cases=json.loads(data)
    report=dict(status="BLOCKED_EXTERNAL", target=100, planned=len(cases)*3,
                attempted=0,actual_complete_inferences=0,independent_quality_score=None,
                frozen_sha256=hashlib.sha256(data).hexdigest(),
                dataset_type="authored regression battery, not independent holdout",
                gpu=device_metrics(),rows=[],fallback_rate=None,truncation_rate=None,
                provider_data="authorized live adapters only; no fictional market values")
    model=os.getenv("OLLAMA_MODEL","")
    report["model_configured"]=bool(model)
    if not model.lower().startswith("qwen3:8b"):
        report["reason"]="Configured Qwen3 8B is unavailable"
        return report
    try:
        async with httpx.AsyncClient(timeout=5,trust_env=False) as client:
            response=await client.get(providers.model_url()+"/api/tags")
            response.raise_for_status()
            if model not in {m["name"] for m in response.json()["models"]}:
                report["reason"]="Configured model not installed"
                return report
    except (httpx.HTTPError,ValueError,KeyError,providers.IntegrationUnavailable):
        report["reason"]="Local Ollama unavailable"
        return report
    # Fixed institution/company questions; modes use no private user quantities.
    # Demo: example weights only for news; public chat sees no owned positions.
    for scope,positions in (("empty",{}),("controlled_test_book",{"AAPL":2,"BTC":0.1}),("demo",{})):
        prior=[]
        for i,(question,expected) in enumerate(cases):
            row=dict(mode=scope,case=i,question=question,expected_mode=expected)
            try:
                req=live.AnalyticalQuestion(question=question,revision="v7-acceptance",visible_positions=positions,previous=prior[-4:] if i<3 else [])
                reply=await live.chat(req)
                trace=reply.get("diagnostics",{})
                synthesis=trace.get("synthesis",{})
                row.update(answer=reply.get("answer"),status=reply.get("status"),actual_mode=trace.get("mode"),
                           outcome=trace.get("outcome"),inference=synthesis,tools=trace.get("tools"),validation=trace.get("validation"),
                           evidence_keys=list(reply.get("sources",{})),review_status="awaiting_independent_review")
            except Exception as exc:
                row.update(status="error",error_type=type(exc).__name__)
            report["rows"].append(row)
            prior.append(question)
    rows=report["rows"]
    complete=[r for r in rows if r.get("inference",{}).get("status")=="complete" and (r["inference"].get("generated_tokens") or 0)>0]
    started=[r for r in rows if r.get("inference",{}).get("status") not in (None,"not_started","not_measured")]
    report.update(attempted=len(rows),actual_complete_inferences=len(complete),
                  status="REQUIRES_INDEPENDENT_REVIEW" if len(complete)>=100 else "INSUFFICIENT_REAL_INFERENCES",
                  exact_mode_accuracy=sum(r.get("actual_mode")==r["expected_mode"] for r in rows)/len(rows),
                  fallback_rate=sum(r.get("outcome")=="fallback" for r in rows)/len(rows),
                  fallback_denominator=len(rows),
                  truncation_rate=sum(r.get("inference",{}).get("stop")=="length" for r in started)/len(started) if started else None,
                  truncation_denominator=len(started), inference_outcomes=dict(Counter(r.get("outcome","unclassified") for r in rows)))
    return report

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--report",required=True)
    args=parser.parse_args()
    # The existing private server reads backend/.env; root is an optional
    # fallback. Existing process configuration takes precedence.
    load_dotenv(Path(__file__).with_name(".env"))
    load_dotenv(ROOT/".env")
    # Use isolated store; never open the user's production ledger.
    with tempfile.TemporaryDirectory(prefix="clarity-v7-") as tmp:
        os.environ["DATABASE_URL"]=""
        os.environ["CLARITY_DB"]=str(Path(tmp)/"acceptance.sqlite")
        with GPUSampler() as sampler:
            result=asyncio.run(run())
        result["gpu_samples"]=sampler.samples
        result["gpu_peaks"]=sampler.peaks
    Path(args.report).parent.mkdir(parents=True,exist_ok=True)
    Path(args.report).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(result["status"],result["actual_complete_inferences"],"/",result["target"])
    return 0 if result["status"]=="REQUIRES_INDEPENDENT_REVIEW" else 2

if __name__=="__main__":
    raise SystemExit(main())
