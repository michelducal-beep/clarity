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

Third iteration: former 16-pair challenge 8/8 duplicate positives and 8/8 negatives now pass (tuned regression); new 16-pair challenge F1 .222 (1 TP, 0 FP, 7 FN) fails .95. New 12 entity cases F1 .952 (10 TP, 1 FP, 0 FN), controlled acceptance only. Real-world corpus remains unverified. Local prompt v2 uses only previously available archived public context, conditional hypotheses, horizons and countercases. New official FRED keyed route passes a controlled transport test; live keyed access not tested. No paid API was activated.
 
The Research Lab candidate/review endpoints expose public outcome receipts and require explicit operator confirmation. Controlled test with 10 separate public events verifies the full settlement → approval → Factory finding path; real independent evidence, operator review and outcome horizon collection remain open.

Fourth iteration: decision receipts and conservative ambiguity handling are persisted; prior challenge is now tuned regression F1 1.00. Final untouched synthetic challenge dedup F1 .667 (4 TP, 0 FP, 4 FN) and entity F1 1.00. Known-link portfolio relevance recall 12/12 with 0 FP/8 negatives on a synthetic 20-title dataset. Independent real-event recall, semantic dedup, model evaluation and source access remain open.

## V2 2026-12-19
Rzeczywista próba Fed 20/ECB 15, 9 w 168 h; completeness unknown (RSS). Marketaux paginacja i resume kontrolowane, rzeczywisty klucz niedostępny; SEC zakres emitentów ograniczony i bez konfiguracji, FRED brak danych. Każde zdarzenie ma rewizję/kolejkę, osobne retry transportu i błędów walidacji. Statusy okna: NEWS_SEVEN_DAY_COVERAGE.md. 0/50 model; dedup final F1 .667 niższy niż .95. 416/416 backend.

## V3
P0: economic-content-6, blokady sprzecznych faz i znaków, oficjalne oddzielne URL; ostatni kontrolowany challenge .933 (<.95), brak niezależnych etykiet. Prompt v4 z zależnościami claim_id/depends_on; niepoprawne i cykliczne zależności są odrzucane, niezależne twierdzenia pozostają; diagnostyka per job (hash kontekstu, wiek, czas, powody walidacji), context packing stopniowo redukuje karty zamiast wyrzucać źródła. Priorytet ordinalny, aging co 6 h; queue_report podaje stany, wiek, dobowe wejścia/ukończenia. Nie zmierzono rzeczywistej przepustowości Qwen.
P0/P2: Fed 300 rzeczywistych nagłówków z 2021–25, 59 dokładnych komunikatów w izolowanym replay. Bieżące pokrycie w próbie V3: ECB 15 (6 w 168h), Fed provider_unavailable, FRED access_denied, SEC/Marketaux not_configured. Bez nowych kluczy, bez obejścia ograniczeń i bez płatnych wywołań. 59 pending, 0 wykonanych w próbie archiwalnej; brak właścicielskiego modelu.
P1: automatyczne sprawdzenie scenariusza z publicznego Research Lab, tylko jawnie zatwierdzone zwroty, wspólne daty, waluta i horyzont. Poziom C przy braku kalibracji; B przy jawnym założeniu. A nieaktywne do udokumentowanej empirycznej walidacji i ceny w zgodnej fazie.
