# News pipeline status
| Stage | Status | Evidence / limitation |
|---|---|---|
| Ingestion, normalization | Implemented | Marketaux and scheduled/manual official paths share event archive; real provider access untested here |
| Source verification | Partial | Official source designation and evidence provenance; no independent truth rating |
| Dedup + clustering | Implemented, validation partial | Persistent clusters, conservative matching, correction revisions; development F1 1.00, held-out paraphrases F1 0.545 (below target); real-world F1 unknown |
| Semantic analysis | Implemented, real model blocked | Local queue and per-claim validation; no real Ollama in environment; durable waiting_model on outage |
| Economic mechanism | Partial | Structured hypotheses and explicit quote; expert assessment outstanding |
| Entities, links | Partial | Registry/venue, point-in-time verified graph, known ETF compositions; expanded identifiers/coverage open |
| Market context | Existing integration | FRED current vintage; no historical consensus or surprise inferred |
| Quant & portfolio | Implemented for complete valuations | Current linked share, direct and indirect, ETF lookthrough, sensitivity; signed historical risk contribution and cached correlation; no causal risk attribution |
| Historical research | Partial | Comparable USD verified rows, nonoverlapping windows, minimum sample; independent data needed |
| Scenarios | Partial | Qualitative existing scenarios and mechanical ±5% sensitivity; not calibrated event distributions |
| Publication | Implemented | Existing UI and archive API; source excerpt limitations visible |
| Monitoring | Partial | Scheduled feeds opt-in, durable job status; owner provider limits and sustained throughput untested |
| Outcomes / knowledge | Partial | Append-only observed excess returns and conditional OLS CAR with sufficient history; no self-promotion to research; independent adjudication open |

Source polling remains explicitly enabled by existing NEWS_INTERVAL_MINUTES >= 15, and Marketaux needs configured credentials. No paid API was activated. The local worker runs when OLLAMA_MODEL is set; pending jobs remain persisted otherwise. GET /news/schedule exposes counts by job state. 

Updated acceptance register, detailed statuses and denominator: see [FUNCTIONALITY_MATRIX.md](FUNCTIONALITY_MATRIX.md). Controlled checks are not equivalent to actual external data/model quality. 

Actual unauthenticated adapter integration in disposable SQLite: Fed returned 20, ECB returned 10; pipeline persisted all 30 distinct articles, 30 clusters and 30 pending jobs. Metadata checks PASS. FRED endpoint returned HTTP 403 (BLOCKED_EXTERNAL); the strict parser passes controlled dates but cannot resolve an access denial. No credentialed or paid probe was attempted.
