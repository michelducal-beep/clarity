# V8.1 AI quality
No actual Qwen inference was available. Baseline 0/100 real, current 0/100; independent expert case count 0, mean quality and improvement null. Controlled engineering acceptance is not financial quality evaluation.

Actual runtime preflight: `V8_1_RUNTIME_ACCEPTANCE.json` (local connection refused, no configured model, no GPU). `V8_1_ACTUAL_CONVERSATION.json` records actual public-source deterministic fallback for the exact three user questions plus BLS question; all correct public modes, no model responses. The packed receipts contain the retained knowledge IDs, not proof of actual model delivery. V8.1 context and retry fixes preserve actual question, method, and source records; budget overrun fails closed rather than removing conclusions' evidence. The owner runner emits model digest/quantization/version/context/placement when available, attempts and source snapshots with independent rubric. Model output may still be semantically incomplete; no claim that validators prove meaning. TTM covers additive direct quarter USD only, not current P/E TTM; missing evidence is exposed.

Owner run (PowerShell from root):
```powershell
.\clarity_intelligence_acceptance.ps1 -Mode Preflight -ReportPath acceptance_reports/v81-preflight.json
.\clarity_intelligence_acceptance.ps1 -Mode Smoke -AllowProviderRequests -ReportPath acceptance_reports/v81-smoke.json
.\clarity_intelligence_acceptance.ps1 -Mode Full -AllowProviderRequests -MaxMinutes 180 -ReportPath acceptance_reports/v81-full.json
# If paused, repeat Full with the same path and -Resume (same code/model/settings).
.\clarity_intelligence_acceptance.ps1 -Mode News -AllowProviderRequests -ReportPath acceptance_reports/v81-news.json
```
Uses `backend/.env`, then root fallback; never exports key values or real holdings. Each question uses public authorized sources or marked controlled portfolio quantities. Full corpus = 107 unique authored/reused regression cases, 12 smoke; no independent frozen holdout, human expert review still required. Compare rejects mismatched dataset/model or evidence snapshots; no automatic expert grading. Local Windows execution or actual supported GPU benchmark not available in this environment. No model downloads.

Final controlled validation: 715 Python tests, 28 Node tests, TypeScript/build, critical Ruff, 16 online/offline PWA cases and 8 chat viewport cases; exact user sequence and calendar selection passed on Chromium and WebKit. Final CI remains separate.
