# V6 Release Acceptance — NOT_RELEASE_READY
Baseline f13b03a; validated historical CI 50530943325. This V6 implementation is a controlled engineering milestone, not a production release.
| Gate | State | Evidence |
|---|---|---|
| Source audit and actual changes | VERIFIED | V6_CRITICAL_AUDIT.md, V6_IMPLEMENTATION_PROGRESS.md |
| Critical financial calculations / shared contract | PARTIAL | controlled suite, receipt and history; incomplete global contract and independent validation |
| Critical live interface | PARTIAL | current risk, correlation, history, profile, macro; controlled only |
| Local-model generations >=100 | BLOCKED_EXTERNAL | actual 0/100, attempted 0/120 |
| Real model independent score / critical errors / fallback <3% / truncation <2% | NOT_MEASURED | no actual syntheses or reviewer |
| RAG recall@3/@5 >=95%; precision and correct abstention | FAIL / NOT_MEASURED | 88.89%/90.74% holdout; no independent precision/adequate negative denominator |
| Real authorized providers | BLOCKED_EXTERNAL | no new production acceptance |
| Empirical financial data | BLOCKED_EXTERNAL | no independent new datasets |
| Full local regression | VERIFIED in controlled scope | see docs/evidence/v6-regression.json |
| Final commit CI | PENDING when written | check actual develop commit push workflow |
| Security/owner hardware | PARTIAL / BLOCKED_EXTERNAL | private boundary regression, GPU/Windows device/real-account review open |

## Reproduce
```sh
cd backend
python -m pytest -q
cd ..
npm run check && npm test && npm run build
python tests/chat_benchmark.py
python backend/chat_rag_benchmark.py
python backend/news_v2_acceptance.py --v6-model --report v6-owner-acceptance.json
```
Windows owner command: `powershell -ExecutionPolicy Bypass -File .\news_acceptance_v2.ps1 -V6Model -ReportPath v6-owner-acceptance.json`.
Use the already authorized local server setup, configured installed Qwen3 8B, RTX 3070 and provider credentials only locally. No secret values in reports or repository. V6 runner attempts a fixed 120 authored questions and requires >=100 completed real syntheses; independent reviewer assesses resulting answers. Re-run real documented provider and empirical acceptance with authorized sources separately. No production release or main merge until every mandatory gate is independently satisfied.

Initial checkpoint 369fc4103ad5e2f5541b60e02fe27b542ac72b90, CI 50537404737: FAILED (TS2345 optional AbortSignal). Corrected signature and re-ran local typecheck/Node/build. Subsequent implementation adds constrained solver UI and extended quantiles. The final gate requires the follow-up commit workflow to actually pass.

WP04 independent review harness now available: `python backend/rag_review.py reviewed-corpus.json --expected-sha256 <pre-registered-sha256>`. Actual delivered notes 96/108 holdout before downstream context reductions, below threshold; rank scores unchanged. No independent corpus supplied, so independent precision/abstention and real-model RAG ablation remain unmeasured.

2026-12-20: CI 50538005133 on 63c406bfeec88a1e520322f03c061b742a03f8f5 passed Windows and Linux Python 682, but combined PWA browser test hit the actual 120/minute loopback write quota (429). Isolated independent engine suites in disposable subprocesses without relaxing production limits; actual app also avoids redundant scoped risk remount requests. Final CI outcome remains separate from real-data and model release gates.
