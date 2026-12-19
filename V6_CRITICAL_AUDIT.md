# V6 critical engineering audit — 2026-12-19

Baseline verified: `develop` f13b03a7e87ede3a6443a1a0401e35abd64edb7b, push CI 50530943325 success.
Protected `main` c6f0c145dc41bd55945c1f1032d11646f2db5c25; no main changes.
The supplied project AGENTS instructions identify Clarity; no repository AGENTS.md was available in the checkout. Reviewed actual modules, prior progress, functionality matrix, release and benchmark records, CI, provider and access boundaries. This audit is of source, not a penetration test or provider certification.

## Dependencies and data flow
```mermaid
flowchart TD
  B[Browser DemoApp / local book] --> L[portfolio.js dated PLN ledger]
  L --> S[mode gate + visible positions]
  S --> Q[private dashboard quotes / registry]
  Q --> V[USD invested valuation and snapshot]
  S --> H[explicit request: instrument IDs only]
  H --> M[live_nav raw historical closes and FX]
  M --> L2[browser historical cash and NAV reconstruction]
  V --> R[live_features adjusted USD returns and risk]
  R --> C[correlation / diversification / signed Euler]
  R --> O[historical allocation and quant validation]
  R --> F[quant_lab block simulation]
  V --> N[live_context / newsroom events]
  G[SEC / CoinGecko live_profiles] --> A[asset fundamentals]
  T[regimes current FRED vintage] --> A2[macro indicators / state rules]
  K[knowledge registry + ETF constituents] --> N
  N --> X[research_lab / observed reactions]
  X --> Y[reviewed findings / factory]
  Y --> K
  V --> Z[portfolio_chat / chat_router]
  R --> Z
  O --> Z
  F --> Z
  N --> Z
  A --> Z
  A2 --> Z
  K --> Z
  Z --> I[local Ollama + evidence guard]
  C --> U[approved risk/analysis tabs]
  A --> U2[asset card]
  A2 --> U3[analysis details]
  L2 --> U4[home history]
```

Public preview is a shell, not a private API. Same-origin loopback/private Tailscale backend remains the trust boundary; server token/origin checks remain intact. Browser transaction records are persisted locally, explicit server backup remains available. Historical browser calculation transmits only canonical public instrument IDs to private API. No new paid requests made here. No cloud model invocation.

## Critical defect register
| ID | Priority | Actual cause at baseline | V6 action | State |
|---|---|---|---|---|
| V6-01 | P0 | Default hardcoded sample trades used as real visible positions by chat/news/risk/simulation | Persist demo mode, detect seeded/legacy data, no implicit promotion, isolate visible positions, label preview | Controlled fixed; owner data migration review remains |
| V6-02 | P0 | Unconnected hosted preview could POST private payloads without token | Reject private API calls before fetch; quote batches for owned portfolio use private API | Controlled fixed; independent security review open |
| V6-03 | P0 | Main risk and correlations tabs used synthetic Atlas values for local holdings | Connect canonical risk API to main score, risk/correlations; fail closed and retain explicit demo tools | Controlled fixed; live provider acceptance open |
| V6-04 | P0 | Browser and chat analytical outputs inconsistent receipt surface | Add deterministic recipe/input/snapshot receipt; UI and chat use same risk engine; independent requests not asserted identical | Partial: complete cross-tool canonical contract absent |
| V6-05 | P0 | Historical NAV lacked raw-mark identity/date validation; chart could silently use adjusted close | Validate raw source, symbol, dates and price; missing dates; same-day FX; browser local NAV path | Controlled fixed for implemented path; PIT corporate actions/flows open |
| V6-06 | P0 | 50-synthesis test could not satisfy 100 V6 acceptance | Versioned 120 distinct authored questions, explicit synthesis/outcomes, run all for V6; real preflight blocked | Partial / BLOCKED_EXTERNAL |
| V6-07 | P0 | SEC partial valid disclosures excluded by trend layer; no matched share-count/debt/liquidity diagnostics in current UI | Matched balance/annual comparisons, source/period/limitations, current asset panel | Partial; filings and peer/valuation externally unverified |
| V6-08 | P0 | Macro panel mainly displayed values, no multi-input regime in active UI | Current-vintage multi-indicator rules, explicit conflict/stale handling, current analysis panel | Partial; no empirical regime calibration or PIT vintages |
| V6-09 | P1 | Knowledge lookthrough defaults to local catalog/mark weights | Current verified USD weights or explicit hypothetical basket; no fake fallback | Partial; current ETF compositions open |
| V6-10 | P1 | Frozen RAG holdout below 95% recall@3 and @5; negative n=2; no independent multi-label precision | Re-run frozen corpus, keep labels and ranker unchanged; no tuning on observed holdout | Open |
| V6-11 | P1 | Empirical quantitative and news model acceptance not met | Reuse existing validated methods and controlled benchmark; no invented external results | BLOCKED_EXTERNAL |
| V6-12 | P1 | Device-level Qwen telemetry/RTX absent; full Windows/native mobile acceptance missing | Run preflight, report null performance and exact command | BLOCKED_EXTERNAL |

## Calculation / disconnection inventory
- Browser `portfolio.js` accounting uses actual recorded transaction FX but catalog demo marks for the original offline model; risk.js, Atlas, Mix, stress visuals, Scenario and Quant legacy illustrations remain synthetic and must not be interpreted as actual predictions. They are preserved, explicitly designated as demo. The actual engine is `live_features`, used through `dashboard-risk` and chat, not a new covariance implementation.
- Historical transaction NAV uses raw closes, cash and exact-day FX; historical portfolio return diagnostics use adjusted return series and point-in-time current weights. These are different concepts. No synthetic price, fixed FX or daily forward fill is admitted to the new NAV.
- `live_book` is separate server USD accounting. Browser PLN cash is not sent or assumed USD. Backups and private server ledger are different workflows; no auto-merging.
- `live_profiles` SEC annual facts / crypto-specific data, `regimes`, `knowledge`, `quant_validation`, `research_lab`, `factory`, `news_events` remain the canonical existing implementations. Old Live.tsx operator features are not the current navigable UI. New macro/fundamental/ledger panels use active DemoApp.
- Remaining disconnected or incomplete: all-metric canonical provenance, real account cash and broker corporate actions, independently sourced ETF look-through and macro PIT, constrained optimization UX, calibrated scenario/news attribution, explicit Research ↔ Factory full owner run, physical devices, verified market/LLM credentials.
- No security boundary relaxed to implement login-free local shell. External public deployment cannot serve as private server. Existing imported user data/marks are not independently certified.

Baseline V5: 675 Python, 25 Node, 150 replay, 50 route cases, 198 positive and 2 negative RAG questions; actual inference 0/50. Evidence files under docs/evidence and prior benchmark reports. Final V6 status in V6_RELEASE_ACCEPTANCE.md.
