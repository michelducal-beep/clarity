# V5 LLM and retrieval benchmarks — 2026-12-19
Raw reproducible evidence: LLM_BENCHMARK_EVIDENCE.json. No current market observations or real user data.

- Legacy model-independent replay: 150/150, 25 controlled topic families × 6 instruments, not 150 independently designed scenarios. Median 7.74 ms, peak process RSS 152137728 bytes. This is not a Qwen inference benchmark.
- New 50 separately authored routing prompts across portfolio, fundamentals, market/news, quantitative, education, conversation, adversarial: 50/50 required-tool inclusion and scope (not precision or economic reasoning). First 48/50 reproduced; clarified portfolio-context routing. No post-hoc gold edits.
- 63 new pytest regression cases plus prior 612 = 675 pass, 3 deprecation warnings. Node 25/25, tsc, build, critical Ruff PASS. New test groups: wrong metric/asset/date/unit/status, typed visibility, snapshot and panel receipts, validation of tool input, event dependency, contextual reference, matched reporting periods, single repair with revalidation, frozen retrieval, routing.
- The target 300 distinct representative controlled end-to-end cases is still PARTIAL. Do not add the 150 repeated-family runs, 50 route-only prompts, 63 unit/contract tests and separate RAG corpus to claim it.
- First-stage actual synthesis 0/50: OLLAMA_MODEL unset, loopback unavailable, nvidia-smi not found. Exit 2, no mock counted. Extended 100 and six-way model ablation not performed. Independent reviewers must score mathematics/facts 25, economy 25, tools 20, personalization 15, communication 10, sources/uncertainty 5. No score claimed.

## Local knowledge retrieval
Frozen fixture chat_rag_cases.json SHA-256 8f30f2c4aea1eaeb53f52f2377fa23103adca98aff63c754979ec0c190a53665. 18 methodological domains × 11 distinct questions, 2 unrelated negative queries. First 5 each development (90), other 6 per domain internal holdout (108). Labels written before changing ranker. Same author, no claim of independent frozen review. Baseline exact V4 scoring retained; no alteration to corpus after measurement.

| Set | baseline Recall@1 / @3 / @5 | candidate Recall@1 / @3 / @5 |
|---|---|---|
| All positives 198 | 53.54 / 58.59 / 58.59% | 80.30 / 92.93 / 93.94% |
| Development 90 | 74.44 / 81.11 / 81.11% | 92.22 / 97.78 / 97.78% |
| Holdout 108 | 36.11 / 39.81 / 39.81% | 70.37 / 88.89 / 90.74% |

MRR .5598 → .8628 overall; 2/2 abstentions on both. Ranking P50 around 0.13 → 0.33 ms (CPU). Actual prompt max 3 notes, max 3000 serialized characters; ranking @5 is not claim that all five passed to model. No empirical LLM ablation despite retrieval improvement. Recall@5 <95% and independence gate open; don't tune on this holdout.

## Reproduce with the existing Windows procedure
`./news_acceptance_v2.ps1 -Intelligence` (controlled only).
`./news_acceptance_v2.ps1 -IntelligenceModel` (includes real local Qwen3 8B when installed, 50 completed syntheses, up to 60 distinct prompts).
Both save UTF-8 JSON automatically under ignored acceptance_reports; -ReportPath can specify a different path. Python equivalent: `python backend/news_v2_acceptance.py --intelligence --intelligence-model --report acceptance_reports/v5.json`. Exit 2 for unavailable or insufficient actual outputs; no generation count from planning or reviewer calls. Existing switches retained.

Windows run 50530057761 failed two RAG tests because Git checkout produced CRLF. Canonical hash normalizes only CRLF → LF and retains the original frozen SHA; test confirms CRLF accepted and altered domain label rejected. Final Windows CI pending.
