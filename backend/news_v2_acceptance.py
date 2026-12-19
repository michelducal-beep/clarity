"""Portable owner acceptance; isolated DB, public or synthetic inputs only.
Default offline. --public-sources makes bounded unauthenticated requests.
--model invokes exactly the configured local Qwen3 8B, never cloud.
"""
import argparse
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import tracemalloc
from datetime import datetime, timezone
import numpy as np
from dotenv import load_dotenv
import economic_intelligence as econ
import news_acceptance as acceptance
import newsroom, regimes, store
import quant_lab

def device_metrics():
    smi=shutil.which("nvidia-smi")
    if not smi:
        return {"status":"not_available"}
    try:
        p=subprocess.run([smi,"--query-gpu=memory.total,memory.used,utilization.gpu","--format=csv,noheader,nounits"],
                         capture_output=True,text=True,timeout=10,check=True)
        return {"status":"measured","gpu":[dict(zip(("vram_total_mib","vram_used_mib","utilization_pct"),map(int,line.split(",")))) for line in p.stdout.splitlines()]}
    except (OSError,ValueError,subprocess.SubprocessError):
        return {"status":"not_available"}

def scenarios():
    """Controlled common-return benchmark; NOT measured market paths."""
    rng=np.random.default_rng(591)
    x=rng.normal(0,.01,(252,8))
    # Add a common factor to preserve nonzero dependence.
    x+=rng.normal(0,.005,(252,1))
    w=[1/8]*8
    results=[]
    for paths in (1000,5000,10000):
        tracemalloc.start()
        start=time.perf_counter()
        r=quant_lab.event_project(w,x.tolist(),10000,[-.05]+[0]*7,horizon=20,paths=paths,seed=42)
        elapsed=round((time.perf_counter()-start)*1000,2)
        _,peak=tracemalloc.get_traced_memory()
        tracemalloc.stop()
        results.append(dict(paths=paths,elapsed_ms=elapsed,python_peak_bytes=peak,
            conditional=r["conditional"]["percentiles"],paired_difference=r["paired_difference"]["percentiles"],
            split_half_max=r["convergence"]["max_abs"]))
    return {"scope":"synthetic performance and convergence only","results":results}

def sector_benchmark():
    fixtures=json.loads(Path(__file__).with_name("sector_retrieval_cases.json").read_text())
    import impact
    outcomes=[]
    for mechanism,title in fixtures:
        row=dict(title=title,published="2026-12-19T23:59:59+00:00",categories=impact.categories(title))
        ids=[r["id"] for r in econ.related(row,limit=5)]
        outcomes.append(dict(expected=mechanism,title=title,matched=mechanism in ids,returned=ids))
    return dict(cases=len(outcomes),recall=sum(r["matched"] for r in outcomes)/len(outcomes),
                scope="authored synthetic retrieval cases; not independently reviewed economics",
                failures=[r for r in outcomes if not r["matched"]])

async def run_sources():
    # The disposable acceptance database must not evade the owner's
    # configured keyed-provider budget. Do not query keyed services here.
    for name in ("MARKETAUX_API_KEY","SEC_USER_AGENT","FRED_API_KEY"):
        os.environ.pop(name,None)
    for source in ("fed","ecb"):
        await newsroom.poll_source(source)
    await regimes.update("DFF")
    return newsroom.coverage()

async def execute(args):
    with tempfile.TemporaryDirectory() as work:
        os.environ["CLARITY_DB"]=str(Path(work)/"acceptance.sqlite")
        os.environ["DATABASE_URL"]=""
        result=dict(status="not_release_ready",scope="controlled unless explicitly public or real local model",
                    sector_retrieval=sector_benchmark(),taxonomy=acceptance.benchmark(),
                    dedup_final=acceptance.matching_benchmark("news_matching_final_challenge.json"),
                    relevance=acceptance.relevance_benchmark(),scenario_performance=scenarios(),
                    gpu_before=device_metrics(),local_model={"status":"not_requested"},
                    sources={"status":"not_requested"})
        if args.public_sources:
            result["sources"]=await run_sources()
        if args.model:
            # Fresh isolated second DB avoids public pending jobs blocking
            # the fixed benchmark cases. No account or portfolio read.
            os.environ["CLARITY_DB"]=str(Path(work)/"model.sqlite")
            result["local_model"]=await acceptance.model_examples()
        result["gpu_after"]=device_metrics()
        return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--public-sources",action="store_true")
    parser.add_argument("--model",action="store_true")
    args=parser.parse_args()
    load_dotenv(Path(__file__).with_name(".env"))
    report=asyncio.run(execute(args))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if args.model and report["local_model"]["status"]=="blocked":
        raise SystemExit(2)

if __name__=="__main__":
    main()
