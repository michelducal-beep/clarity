# V6 active UI integration
| Route / surface | Engine / API | V6 state and evidence |
|---|---|---|
| Start / Portfolio | local ledger, private dashboard-quotes, dashboard-risk | Demo labels and local book; controlled Chromium tested; verified quote weights only for actual book |
| Analysis / Risk / Correlations | live_features via dashboard-risk, LiveRisk.tsx | Score, VaR/ES, drawdown, signed Euler, correlation, dates and receipt; missing/stale results suppressed |
| Home / History and periods | dashboard-history-marks, historicalLedgerNAV | Explicit read of IDs only; actual transaction cash/units local; no forward fill; XIRR to latest complete mark, no unverified TWR |
| Asset detail | dashboard-profile, SEC or CoinGecko | Explicit request in current asset dialog; source, availability, annual vs market metrics, signals; controlled Python; live filings open |
| Analysis / Macro | live/macro / regimes.panel | Explicit cached read, transparent mixed/stale state; controlled rules; live economic validation open |
| Knowledge / ETF | private quote weights + knowledge/lookthrough | Current full-market weights or explicitly entered hypothetical basket; current provider composition unverified |
| Simulator | dashboard-simulation, dashboard-optimization | Demo positions excluded; active result and receipt; cash funding unverified, constraint UX not complete |
| Future Lab | dashboard-future / quant_lab | Existing provider-backed projection preserved, receipts; no calibrated forecast |
| Impact / News | dashboard-news / live_context | Empty context for demo, actual local scope for real; existing headline/semantic/analogues flow |
| Clarity AI | live/chat / shared tools / guard / local Ollama | Demo scope empty, full controlled replay; stable book isolation; real model blocked |
| Research | research_lab / quant_validation | Existing controlled paths; no external outcomes added |
| Factory / Integrations | factory, Knowledge Center, status | Existing operator workflows; real owner run open |
| Alerts | offline synthetic alerts only for demo; archived news works for local | Stop synthetic recommendations for local holdings; full live notifications and physical iOS delivery open |
| Public preview | no private POST/GET live request without local or connected backend | Security regression tests; no sign-in wall for shell; no weakened private external access |

The approved Polish visual identity/nav is preserved; V6 adds functional labels, compact details and an actual correlation/result card, not a redesign. Real-provider and physical-device approval remain open.

Follow-up: Simulator exposes existing solver min/max weight, max net turnover, optional gross-trade bps cost, and reports returned constraints/estimated cost. Future Lab displays P05/P10/P50/P90/P95 from the same paired path sample; legacy P10/P50/P90 payload unchanged. Browser tests explicitly exercise the controls. RiskCheck uses common private API adapter, bypass removed. Full empirical performance and broker-lot/tax/sector constraints remain open.
