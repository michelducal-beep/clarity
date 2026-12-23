# News benchmark (controlled)
`python backend/news_acceptance.py`: 150 distinct hand-authored hypothetical titles covering 15 taxonomic classes (10 per class); 150/150 correct, macro-F1 1.0, on this intentionally clear rule-coverage set. This is not a representative independent classification benchmark: phrases match the known taxonomy and can overstate real-world accuracy. Previous benchmark remains in backend/news_benchmark.py.

`python -m pytest backend/tests/test_news_events.py` from repository root with backend imports configured (or run from backend): durable ingest, duplicates and corrections, concurrent claims, retries, bad numeric claims, source provenance, no portfolio in model payload, 75 Decimal exposure cases, and 150-title taxonomy test.

`python backend/news_acceptance.py --model` checks configured local Qwen3 8B, uses a disposable isolated DB and 50 distinct examples, records results requiring human assessment. It exits 2 when model/service unavailable. No cloud requests. This environment has no configured local Ollama/RTX 3070; completed real model cases: 0/50. No independent semantic economic score, real-world dedup/entity F1 or portfolio-event recall is asserted. For independent assessment, use a separately labeled real-event holdout and blind reviewers. 

## Second iteration, 2026-12-19
Offline controlled metrics via news_acceptance.py (current CI publishes news-acceptance.json):
| Suite | Count | Before correction | After |
|---|---:|---:|---:|
| Clear taxonomy titles | 150 | Macro-F1 1.000 | Macro-F1 1.000 |
| Development dedup pairs | 32 | F1 0.769 (TP10 FP0 FN6) | F1 1.000 (TP16 FP0 FN0) |
| Development entity mapping | 30 | F1 1.000 | F1 1.000 (TP27 FP0 FN0) |
| Held-out dedup paraphrases | 16 | F1 0.545 (TP3 FP0 FN5) | F1 0.545 — **FAIL target .95** |
| Held-out entity cases | 12 | F1 0.941 (TP8 FP1 FN0) | 1.000 after correcting Apple fruit ambiguity; this is now a regression set for entity rule, not untouched entity holdout |

The 16 dedup holdout cases were authored after aliases were defined, and were not used to tune the dedup algorithm; they are hypothetical and not independently labeled by a third party. The held-out entity false positive was fixed, so the post-fix number is NOT independent. More diverse real-world holdout still required. Models and market feeds were not simulated as real results. 75 independent Decimal exposure combinations remain passing; 50 actual Qwen completions: 0, BLOCKED_EXTERNAL.

Real source smoke test separate from synthetic fixtures: Fed 20 + ECB 10 → articles 30, clusters 30, pending 30, metadata PASS (actual adapter and actual isolated SQLite, not a model benchmark). FRED HTTP 403. No real model inference on these reports.

## Third iteration — 2026-12-19
| Suite | Count | Result | Interpretation |
|---|---:|---|---|
| Taxonomy | 150 | Macro-F1 1.000 | controlled regression |
| Development dedup | 32 | F1 1.000 | controlled regression |
| Former holdout pairs | 16 | F1 .545 → 1.000 (8 TP, 0 FP, 0 FN) | tuned, not independent |
| New challenge dedup | 16 | **F1 .222** (1 TP, 0 FP, 7 FN) | failed, not used to tune this revision |
| New challenge entity | 12 | F1 .952 (10 TP, 1 FP, 0 FN) | synthetic challenge passes threshold, Apple pie false positive remains |
 
The new challenge was written after the third revision of the matcher and has not been used to tune it. It is intentionally more paraphrastic and not statistically representative or third-party labeled. The previous challenge remains useful as regression. Dedup stays BROKEN; the conservative matcher misses economically equivalent reports and must not be certified on the development corpus. Model-backed matching and actual representative independent labels remain unvalidated. Model acceptance now counts strictly structured analyses separately from persisted partial results. Real Qwen evaluated 0/50 (blocked).

## Fourth iteration — 2026-12-19
A broader but still conservative economic normalization and unit guards were added. Ambiguous competing matches are retained separately with a decision receipt rather than arbitrarily merged. Previous challenge is now tuned regression. All three prior dedup sets (32/16/16) yield F1 1.000, entity sets 30/12/12 F1 1.000. Independent-from-tuning final hypothetical challenge: 16 pairs, F1 **.667** (4 TP, 0 FP, 4 FN), still below .95; 8 entity cases F1 1.000 (7 TP 0 FP 0 FN). None are independent human-labeled real-world data. Different challenge difficulty precludes interpreting these as directly comparable scores.
 
Known-link portfolio event recall: 20 controlled titles, 12 expected relevant (direct holding, unheld ETF constituent, verified point-in-time factor, mixed), 8 negatives (unheld asset, ordinary words, missing or future/unverified links). Recall 12/12, 0 FP, 0 FN. Uses fixture holdings/relationships only, not a financial or end-user portfolio truth set. This checks the actual deterministic exposure function, not inference of new economic relations.

## V2 2026-12-19
Offline `backend/news_v2_acceptance.py`: 152 autorskich przypadków retrieval 147/152 (96.71%); wcześniejsze 150 prostych tytułów Macro-F1 1.0, nowa taksonomia bez niezależnej walidacji; final challenge 16 par F1 .667 (4 TP, 0 FP, 4 FN); encje 8 przypadków F1 1.0; relevance 20 kontrolowanych 12 TP, 0 FP/FN; realne 35 artykułów Fed/ECB i 9 w 168 h, nie pełne pokrycie. Qwen 0/50, brak GPU. Scenariusze 1000/5000/10000 ścieżek: syntetyczny performance, brak market calibration. 416/416 Python, 25/25 Node, 126/126 chat replay. Metryki niezależnego użytkownika i eksperta niezmierzone; raport CI artifact news-v2-acceptance.json. Szczegóły NEWS_RELEASE_ACCEPTANCE.md.

Follow-up: 35 realnych klastrów do odbioru Qwen, model niedostępny 0/50. Skrypt mierzy szczyt RSS procesu Python (156069888 B w tej próbie) i próbkuje GPU jeśli dostępne. Nie utożsamia transportu z wygenerowanymi tokenami.

## V3 — poprawa grupowania oraz rzeczywisty korpus
| Zbiór | Liczba | Przed | Po |
|---|---:|---:|---:|
| V2 ostatni challenge (teraz dostrajany) | 16 | .667 (4 TP, 0 FP, 4 FN) | .933 (7 TP, 0 FP, 1 FN) |
| V3 kontrolowane zamrożone pary | 24 | .696 (8 TP, 3 FP, 4 FN) | 1.000 (12 TP, 0 FP, 0 FN) |
| Starsze kontrolowane regresje | 32/16/16 | 1.000 | 1.000 |

Przyczyny: faza zdarzenia (oczekiwanie/decyzja/protokół/propozycja/sprostowanie), znak wartości, odrębne metryki i synonimy ekonomiczne. Próg .72 bez zmian; różne URL jednego oficjalnego wydawcy nie są automatycznie scalane. Pozostały FN nieidentyfikowanej giełdy Bitcoin/BTC jest celowym konserwatywnym wynikiem bez dowodu tożsamości. V3 suite zapisana przed modyfikacją, baseline odczytano podczas pracy, brak niezależnego reviewer: regresja, nie niezależny holdout. Rzeczywista F1 niezmierzona.

Pięć rzeczywistych roczników Fed: 145/147/127/120/135 = 674 pobrane; 300 wybranych deterministycznie wg kategorii wydawcy. Chronologiczny podział 120/60/60/60 (development/regression/calibration/holdout); SHA256 treści 79d568964c6ba10c6d655b00dfa4c293ddd85ebcc82c305d24e949bdd87151cc. 60 detail requests, 59 z dokładną deklarowaną minutą, 1 bez potwierdzenia; SHA256 6bd99686f278d191eb88de17162e180640493e197a529dc1314b95b85d04c3e7. Brak etykiet par, realnych cen i niezależnego review; ograniczony do Fed, nie spełnia wielosektorowej reprezentatywności. Nie przypisujemy datom fikcyjnej godziny.

Replay 59 rzeczywistych komunikatów, 59 klastrów, 59 pending; 0/50 Qwen. Rzeczywisty p50/p95 generacji, fallback i truncation N/A. Rubryka ekspercka 25 faktów, 25 mechanizmów, 15 narzędzi/danych, 15 personalizacji, 10 języka, 10 źródeł/niepewności (suma 100), pola null do niezależnego review, nie automatyczna punktacja modelu.

## V5 LLM benchmark cross-reference
Main news benchmark unchanged; separate V5 controlled chat and methodology retrieval evidence in LLM_BENCHMARK_RESULTS.md. Existing acceptance script adds -Intelligence and -IntelligenceModel and report saving; model attempted 0 actual syntheses due local service/configuration. News model ablation and actual economic evaluation remain blocked.
