# V6 implementation progress — 2026-12-19
Scope: latest validated develop, no main modifications. Execution immediately followed baseline audit; code and tests tracked separately from evidence. Status is highest verified evidence, not percent-complete claim.

| Package | Priority | Implemented this session / prior reusable work | Status / gap |
|---|---|---|---|
| WP00 Audit | P0 | actual baseline, dependency map, defect register, data flow, UI mapping | VERIFIED source audit; no exhaustive security attestation |
| WP01 Unified contracts | P0 | additive receipt and same canonical risk for UI/chat; USD snapshots, scope separation | PARTIAL; not every engine/scalar has full typed receipt |
| WP02 Ledger/history | P0 | demo classification, raw provenance, historical browser NAV from recorded trades/FX, missing/XIRR | PARTIAL; broker verified accounting, corporate actions, TWR and actual provider marks |
| WP03 AI | P0 | fixed 120 case suite, require 100 complete syntheses, outcome metrics and trace error handling; existing 150-case replay | PARTIAL / BLOCKED_EXTERNAL; actual 0/100 and independent review |
| WP05 Asset | P0 | optional SEC matched balance data, trends signals, explicit actual profile UI | PARTIAL; multiple asset classes, market valuation/peer and real source coverage |
| WP06 Macro | P0 | three joint indicator states, dates/units/conflict/stale, active analysis UI | PARTIAL; source diversity, release vintages and calibration |
| WP07 Quant | P0 | main actual risk/correlations integration, receipt; existing V4 mathematical engine reused | PARTIAL; empirical market datasets, full coverage of methods |
| WP14 Core UI | P0 | launch shell, risk and correlations, history, fund/asset/macro, explicit demo and uncertainty | PARTIAL; all flows/physical devices |
| WP16 Security | P0 | prevent unconnected public API payloads and private quote batch, no sample holdings in real AI | PARTIAL; independent threat/boundary assessment, owner backup/production |
| WP04 RAG | P1 | frozen benchmark re-run, no holdout tuning | FAILED 95% gates, independent precision/abstention unavailable |
| WP08 ETF | P1 | verified quote weights instead of demo-valued browser positions in Knowledge | PARTIAL; actual constituent history/coverage |
| WP09 Optimization | P1 | preserve existing constraints/solver and output, attach receipt, scope isolation | PARTIAL; all constraint UX, actual out-of-sample |
| WP10 Future | P1 | preserve same canonical engine, attach receipt, exclude demo from actual requests | PARTIAL; P05/P95 UX, empirical coverage, real market conditions |
| WP11 News | P1 | sample isolation in packet, existing archive + event pipeline retained | PARTIAL; source/dedup/real LLM and news calibration unresolved |
| WP12 Research | P1 | existing methods and validation reused; full regression | PARTIAL; independent review and observed market datasets |
| WP13 Factory | P1 | no new mechanism duplicated; existing verified finding workflow and regression | PARTIAL; full production owner cycle and review |
| WP14 Remaining | P1 | explicit demo detail preserved; actual profile and macro connections | PARTIAL; full UI/physical device/edge-case matrix |
| WP15 Performance | P1 | request scope guards, bounded batches/refresh and model harness, measured CPU/RSS and no GPU | PARTIAL; RTX/VRAM/real TPS, concurrency under real load |

Exact reproducible tests and remaining external dependencies: V6_RELEASE_ACCEPTANCE.md, V6_EMPIRICAL_VALIDATION.md, V6_PERFORMANCE_REPORT.md, docs/evidence.
