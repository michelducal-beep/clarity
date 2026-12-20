# CLARITY V7 — critical intelligence repair
2026-12-20. Baseline develop 34572f82c45aa71f049f3d0f6bf65977387f2451; push workflow 50562221678 SUCCESS. Repository AGENTS.md returned 404; applied supplied project instructions and V7 directive. No main changes.

## Reproduced defects, fixes and evidence
| Failure | Reproduced root cause | Implemented correction | Verification / remaining limits |
|---|---|---|---|
| 01 Lagarde / Vujčić | Old frontend added “brak rzeczywistych pozycji portfela”, causing router portfolio intent and news dependency on weights; public ECB title actually contains “(with Q&A)” absent from user question. | Strip legacy prefix; explicit EVENT_ANALYSIS, exact public archive lookup with narrow official suffix normalization; explicit event ID/revision; public official source fetch restricted to ECB release paths, bounded excerpt with immutable revision receipt. | Controlled conversation and actual public ECB ingestion: 15 source publications, 6 within 168h, one resolved event, 1600-character official excerpt; exact source URL and SHA in V7_NEWS_ACCEPTANCE.json. Actual Qwen answer not measured. |
| 02 NVDA purchase | “zakup” unconditionally matched simulation, while “kupić” did not select valuation; quote and portfolio info could overshadow objective. | Resolve aliases, explicit simulation intent only; select quotes, fundamentals, history, asset intelligence, relationships, news, macro and research; no private quantities in general asset request. Direct quote shortcut requires exact quote plan. | Controlled exact question in empty and owned-book contexts. Actual Qwen/provider quality not certified. |
| 03 follow-up cheap NVDA | Broad purchase routing and price-only fallback; irrelevant scoped portfolio data. | Keep identity through conversational follow-up, route balanced asset assessment; explicit valuation prompt and fallback education clearly marked non-model; current quote/annual EPS conditional ratio, annual trend/source, no forward/TTM/peer claims without data. Reject targeted irrelevant portfolio refusal at draft/repair/final validation. | Controlled bridge and fallback tests; actual cause of model fallback (generation/guard/timeout) unmeasured without owner's trace. |
| 04 irrelevant / duplicate news | UI admitted all macro categories; archive intentionally kept same-official-publisher URLs separate, including duplicate named ECB statement. | Personalized qualification by held canonical documented link, deterministic ranking, no minimum filler, no-portfolio empty state, explicitly labeled illustrative demo weights, null exposure when unpriced; narrow timed named ECB duplicate reconciliation with source/revision preservation; generic category illustrations when external image unavailable. | Real ECB feed and authored controlled duplicate/relevance regressions; frozen V3 dedup F1=1.00 (24 cases), final challenge remains .9333 (16 cases); neither independent. Actual semantic model/independent relevance acceptance not measured. |

## Existing boundaries
The private API, authorization, write quota, provider transport, portfolio accounting and quantitative engines are retained. Public chat still uses the private local API but does not require portfolio holdings. No arbitrary server-side image URL fetch; UI allows recognized HTTPS editorial domains and local category illustration if unavailable. No automatic market impact prediction or trade instruction. Event relevance is a documented link, not an estimated price movement. Materiality remains heuristic. Existing semantic job and validation pipeline retained; no private holdings sent into public news semantic jobs.

## Regression
- New authored battery: 40/40 route checks in empty fixture; exact 3-question routing in three scope fixtures, actual browser chat bridge with controlled transport in empty and owned test book.
- 150/150 controlled legacy replay after correcting a transient 108/150 route regression; original portfolio/risk tests retained. Two older tests intentionally changed because the prior contract fetched unrelated private holdings or exposed public headlines as personalized with empty holdings. Both now assert no unrelated data and preserve explicit personalized checks.
- Full Python final run and browser results in implementation progress. TypeScript, build, Node, critical Ruff: passed. Chromium + WebKit: 16 PWA online/offline and 8 chat viewport controlled checks passed. None is model quality acceptance.
- Actual Qwen3 8B / RTX 3070: 0/100, independently reviewed 0; performance and useful answer rates null. V7_ACTUAL_AI_BENCHMARK.json is the executed preflight, not a mock.

## Owner acceptance (PowerShell)
From the repository root on the authorized local system with existing approved provider credentials and installed Qwen3 8B:
```powershell
$python = ".\.venv\Scripts\python.exe"
if (!(Test-Path $python)) { $python = ".\backend\.venv\Scripts\python.exe" }
& $python backend/v7_actual_acceptance.py --report acceptance_reports/v7-owner.json
```
The fixed 40 questions × 3 scopes (=120 attempts) use the actual chat bridge, local Ollama and authorized provider adapters, isolated scratch database and controlled quantities (not owner assets). The demo case sends no owned positions. Reports include actual completion receipt, requested/returned model, token count, context budget, stop reason, validation, fallback, GPU sample when possible. The report does not self-award independent quality. Review all answers and compare to actual provider evidence; confirm at least 100 complete real responses and V7 target rates. This can make bounded authorized provider requests and takes real inference time. For public-source/news acceptance, run existing news_acceptance_v2.ps1 -PublicSources -Model with the configured model and independent labels. No secret values should be shared.

RELEASE_READY = NO. See V7_UNRESOLVED_DEFECTS.md and V7_NEWS_ACCEPTANCE.json.
