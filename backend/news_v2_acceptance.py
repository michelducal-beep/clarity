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
import threading
import sys
from datetime import datetime, timezone
import numpy as np
from dotenv import load_dotenv
import economic_intelligence as econ
import news_acceptance as acceptance
import newsroom, regimes, store, news_archive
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

def peak_process_memory():
    """OS-reported process peak RSS; excludes local Ollama process."""
    try:
        if sys.platform=="win32":
            import ctypes
            from ctypes import wintypes
            class Counters(ctypes.Structure):
                _fields_=[("cb",wintypes.DWORD),("PageFaultCount",wintypes.DWORD)]+[
                    (field,ctypes.c_size_t) for field in ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage","QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage")]
            data=Counters();data.cb=ctypes.sizeof(data)
            kernel=ctypes.windll.kernel32
            kernel.GetCurrentProcess.restype=wintypes.HANDLE
            fn=ctypes.windll.psapi.GetProcessMemoryInfo
            fn.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
            if not fn(kernel.GetCurrentProcess(),ctypes.byref(data),data.cb):
                raise OSError()
            peak=data.PeakWorkingSetSize
        else:
            import resource
            peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=="darwin" else 1024)
        return dict(status="measured",peak_rss_bytes=int(peak),scope="acceptance Python process, excludes Ollama")
    except (OSError,AttributeError,ImportError):
        return dict(status="not_available")

class GPUSampler:
    def __init__(self):
        self.stop=threading.Event()
        self.samples=0
        self.peaks=[]
        self.thread=None
    def run(self):
        while not self.stop.is_set():
            report=device_metrics()
            if report["status"]=="measured":
                self.samples+=1
                while len(self.peaks)<len(report["gpu"]):
                    self.peaks.append(dict(vram_used_mib=0,utilization_pct=0))
                for peak,sample in zip(self.peaks,report["gpu"]):
                    for key in peak:
                        peak[key]=max(peak[key],sample[key])
            if self.stop.wait(2):
                break
    def __enter__(self):
        if shutil.which("nvidia-smi"):
            self.thread=threading.Thread(target=self.run,daemon=True)
            self.thread.start()
        return self
    def __exit__(self,*args):
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=12)
    def report(self):
        return dict(status="sampled" if self.samples else "not_available",samples=self.samples,
                    interval_seconds=2,peak_observed=self.peaks,scope="device-wide, observed samples not true peak")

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
                    dedup_v3=acceptance.matching_benchmark("news_matching_v3_frozen.json"),
                    historical_corpus={k:v for k,v in news_archive.frozen().items() if k!="records"},
                    historical_details={k:v for k,v in news_archive.frozen_details().items() if k!="records"},
                    relevance=acceptance.relevance_benchmark(),scenario_performance=scenarios(),
                    gpu_before=device_metrics(),local_model={"status":"not_requested"},
                    sources={"status":"not_requested"})
        if args.public_sources:
            result["sources"]=await run_sources()
        if args.historical_corpus:
            # Date-only index records are never given fictional timestamps.
            # Replay only the frozen, source-declared minute releases.
            import live_context
            rows=news_archive.frozen_details()["records"]
            ids=live_context.archive_articles(rows,True,provider="Fed_historical_replay")
            result["historical_replay"]=dict(articles=len(rows),events=len(ids),scope="retrospective, isolated; no market outcome")
        if args.model:
            # Request both switches to run actual inference on downloaded
            # public events (no manufactured cases to pad to 50).
            public_events=None
            if args.public_sources or args.historical_corpus:
                import news_events
                public_events=store.records(news_events.EVENTS)
            else:
                os.environ["CLARITY_DB"]=str(Path(work)/"model.sqlite")
            with GPUSampler() as sampler:
                result["local_model"]=await acceptance.model_examples(public_events=public_events)
            result["gpu_during_model"]=sampler.report()
        if args.quantitative or args.quantitative_model:
            import quantitative_acceptance as qa
            result["quantitative"]=qa.controlled()
            if args.quantitative_model:
                with GPUSampler() as sampler:
                    result["quantitative_model"]=await qa.model_examples()
                result["gpu_during_quantitative_model"]=sampler.report()
        if args.intelligence or args.intelligence_model or args.v6_model:
            import intelligence_acceptance as ia
            result["intelligence"]=ia.controlled()
            if args.intelligence_model or args.v6_model:
                with GPUSampler() as sampler:
                    result["intelligence_model"]=await ia.model_examples(target=100,all_attempts=True) if args.v6_model else await ia.model_examples()
                result["gpu_during_intelligence_model"]=sampler.report()
        import news_events
        result["queue"]=news_events.queue_report()
        result["gpu_after"]=device_metrics()
        result["process_memory"]=peak_process_memory()
        return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--public-sources",action="store_true")
    parser.add_argument("--model",action="store_true")
    parser.add_argument("--historical-corpus",action="store_true")
    parser.add_argument("--quantitative",action="store_true")
    parser.add_argument("--quantitative-model",action="store_true")
    parser.add_argument("--intelligence",action="store_true")
    parser.add_argument("--intelligence-model",action="store_true")
    parser.add_argument("--v6-model",action="store_true",help="Attempt the fixed 120-question V6 suite; require 100 complete local syntheses")
    parser.add_argument("--report",type=Path,help="Save the same report as UTF-8 JSON")
    args=parser.parse_args()
    load_dotenv(Path(__file__).with_name(".env"))
    report=asyncio.run(execute(args))
    encoded=json.dumps(report,ensure_ascii=False,indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        temporary=args.report.with_suffix(args.report.suffix+".tmp")
        temporary.write_text(encoded+"\n",encoding="utf-8")
        temporary.replace(args.report)
    print(encoded)
    if (args.model and report["local_model"]["status"] in ("blocked","insufficient_cases")) or (args.quantitative_model and report["quantitative_model"]["status"] in ("blocked","insufficient_cases")):
        raise SystemExit(2)
    if (args.intelligence_model or args.v6_model) and report["intelligence_model"]["status"] in ("blocked","insufficient_cases"):
        raise SystemExit(2)

if __name__=="__main__":
    main()
