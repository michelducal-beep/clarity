# V6 empirical validation report
No new real provider observations, historical prices or independent expert labels were acquired in this run. No paid endpoints, user holdings or private credentials used in benchmarks. Existing archived public Fed corpus from V3 remains historical real evidence, not new source acceptance.

- V6 RAG frozen corpus SHA as in docs/evidence/v6-rag.json; 198 positive, 2 negatives, 108 positive holdout. Candidate overall @3 = 92.93%, @5 = 93.94%; holdout @3 = 88.89%, @5 = 90.74%. Both below 95%. Single-domain labels cannot establish general multi-label precision; two negatives do not establish 95% abstention. No tuning on this exposed holdout. New independent multi-label benchmark is required.
- Existing quant_v4, historical ES, optimization and event/project methods were exercised in regression, and preflight includes deterministic synthetic scenarios. They are computational evidence, not market predictive certification.
- New history tests exercise raw unadjusted close vs adjusted price, date/provenance, FX exact-day and no forward-fill. Controlled browser request uses IDs only. Neither data transport mocks nor test NAV are actual investments.
- New SEC anomaly comparison tests use authored reported-tag fixtures. Shares increase may reflect splits; no confirmed dilution or fraud. Macro paired-series test tests thresholds, contradiction and stale paths, not economic classification accuracy.
- Real Qwen inference: 0/100; report has no independent scores. Real benchmark must exercise all 120 questions (fixed before run), record complete generation, fallback, partial/truncation, abstentions, request outcomes and independent rubric. Controlled inputs do not establish real-data analytical accuracy.

External prerequisites: configured authorized historical daily prices and FX including corporate action/revision policy, independent market events and sector/ETF holdings with publication/PIT dates, independent benchmark review, real Ollama Qwen3 8B and RTX 3070, physical iPhone/Windows and private authenticated service. Never substitute fixture for missing observations.

### Follow-up: delivery audit and independent review harness
The actual note payload sent by `retrieve` (before later chat context reductions) contains the expected domain on 184/198 positive queries (92.93%), and 96/108 holdout (88.89%). Two of two negative examples abstained; the denominator is inadequate. The old frozen ranker and corpus remain unchanged. V6 adds `backend/rag_review.py` to validate a frozen multi-label external review corpus and measure macro recall@3/@5, micro retrieved and delivered precision, actual delivery recall and correct abstention by development/holdout. This is a measurement tool, not an independent review itself. Use a public question corpus reviewed by independent domain experts, with disjoint development and untouched holdout, sufficient negative cases, unique IDs and fields `case_id`, `question`, `relevant_domains` (empty for unanswerable), `split`, `reviewer` (non-sensitive reviewer identifier). Freeze SHA-256 before evaluation:
```sh
python backend/rag_review.py reviewed-corpus.json --expected-sha256 <pre-registered-sha256>
```
No changes tuned on the previously exposed holdout. Actual local-model RAG ablation and independent labels remain required.
