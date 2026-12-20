# Clarity · macierz funkcjonalności
Stan techniczny 19.12.2026. Baza audytu bc768512b7c1496d2fce1b401ee1656d940b9514. Dotychczasowy plik o tej nazwie nie był dostępny. Macierz odtworzono z TASK_STATUS.md, CLARITY_1_0_READINESS.md, ENGINEERING_COMPLETION_REPORT.md, dokumentacji API, kodu i testów.

## Metoda

Procent jest jawnie zdefiniowanym wskaźnikiem **pokrycia kryteriów technicznych**, nie pomiarem trafności finansowej ani procentowym prawdopodobieństwem sukcesu. Pięć równych kryteriów po 20 punktów: K (implementacja), T (testy jednostkowe), I (integracja z rzeczywistym kodem na kontrolowanym wejściu), U (aktualny DemoApp lub właściwy interfejs operatora), R (odbiór na rzeczywistych usługach i urządzeniach). Każde 1 oznacza potwierdzenie, ½ częściowe pokrycie, 0 brak potwierdzenia. Syntetyczne fixture nie zaliczają R. Starsze testy dotyczące niedostępnego Live UI mogą zaliczać I, nie U. Kolumna „przed” jest oceną retrospektywną według tej samej rubryki dla bc76851, a nie wcześniejszym pomiarem z brakującego pliku. Wyniki nie są średnią ważoną całego projektu.

| Moduł | Priorytet | K/T/I/U/R po | Przed | Po | Dowód i pozostałe ograniczenie |
|---|---|---|---:|---:|---|
| Start i nawigacja DemoApp | P0 | 1/1/1/1/0 | 80% | 80% | 8 konfiguracji przeglądarki, bez logowania. Fizyczny iPhone otwarty. |
| Autoryzacja, prywatność | P0 | 1/1/1/1/0 | 70% | 80% | 401, 403, lokalny same-origin, oddzielenie portfela. Jednoosobowy serwer, brak niezależnego audytu. |
| Księga przeglądarki | P0 | 1/1/1/1/0 | 80% | 80% | Test transakcji, kopii, odtworzenia, osobnego portfela, offline. Odbiór rachunku właściciela otwarty. |
| Księga serwerowa | P1 | 1/1/1/0/0 | 60% | 60% | test_live_book, test_live; dawne ekrany Live wycofane. Integracja API zachowana. |
| Notowania i wycena USD | P0 | 1/1/1/1/0 | 70% | 80% | Realny adapter i cache z kontrolowanym transportem, poprawne $31 500. Komplet cen dostawców otwarty. |
| Historia instrumentu | P1 | 1/1/1/½/0 | 60% | 70% | Skorygowane ceny do zwrotów, surowe close do wykresu. Historia całego portfela nie jest połączona w DemoApp. |
| Struktura i koncentracja kapitału | P1 | 1/1/1/1/0 | 60% | 80% | Bieżące pełne ceny USD, udziały i HHI z wszystkich widocznych jednostek, brak syntetycznych podstawień. |
| Ryzyko i korelacje | P1 | 1/1/1/½/0 | 60% | 70% | dashboard-risk w istniejącym porównaniu Ledoit–Wolf, osobne demo. Rozwinięte porównanie i stres cenowy mają wynik historyczny dostawców; główne karty i mapa nadal modelowe. |
| Dywersyfikacja i ETF | P1 | 1/1/1/½/0 | 70% | 70% | test_knowledge, test_live_features, lookthrough. Historyczny import SPY, nie nowy odbiór źródeł. |
| Symulator i optymalizacja | P1 | 1/1/1/½/0 | 70% | 70% | API symulacji i minimum wariancji, wynik przed/po, docelowe wagi, jawne finansowanie także w czacie. Gotówka USD, koszty i ograniczenia optymalizacji nadal otwarte. |
| Future Lab i stres | P2 | 1/1/1/½/0 | 70% | 70% | Bootstrap aktualnych wobec równych wag na historii dostawców, 500 ścieżek, P10/P50/P90. Odczyt historycznego stresu dostawców w UI. Mapa stresu i zaawansowane scenariusze nadal modelowe. Walidacja niezależna otwarta. |
| Makro i benchmarki | P1 | 1/1/1/½/0 | 70% | 70% | test_live_features, porównanie SPY, regimes. Brak odbioru świeżych źródeł. |
| Fundamenty i identyfikacja | P1 | 1/1/1/½/0 | 70% | 70% | SEC, profile, aliasy, test jawnego identyfikatora. Faktyczne pokrycie dostawców otwarte. |
| Wiadomości i wpływ | P1 | 1/1/1/1/½ | 70% | 90% | V3: wcześniejszy wynik 80%; częściowy odbiór rzeczywistego archiwum Fed (300 nagłówków, 59 komunikatów); dedup dostrajany .933, realny model i pełne źródła otwarte. Kryteria V3 osobno poniżej. |
| Reakcje historyczne / Research Lab | P2 | 1/1/1/½/0 | 70% | 70% | Rzeczywisty silnik i test historyczny syntetyczny, analogie archiwum. Niepokrywające się analogie, append-only obserwacje z OLS CAR i kontrolowany cykl ręcznej weryfikacji cen → Research Lab → Factory; niezależne dane otwarte. |
| Clarity AI | P0 | 1/1/1/1/0 | 70% | 80% | 126 przypadków regresyjnych, integracja czatu i zmiany portfela. Realna jakość, VRAM, RTX 3070 otwarte. |
| Centrum wiedzy i Factory | P1 | 1/1/1/½/0 | 70% | 70% | test_factory, test_knowledge; kontrolowany import 10 zatwierdzonych obserwacji news do Factory; widok Integracje; zachowanie kolejności wersji i równoległych rewizji sprawdzone na SQLite i PostgreSQL. Produkcyjny zakres dostawców i pełny przebieg sprzętowy otwarte. |
| Alerty i Web Push | P2 | 1/1/1/½/0 | 70% | 70% | Wewnętrzne alerty i API push, atomowa deduplikacja/revision, test konkurencji i rollback; odbiór iOS otwarty. |
| Trwałość, kopie, migracje | P0 | 1/1/1/1/0 | 70% | 80% | SQLite, kopia przeglądarki end-to-end, PostgreSQL backup/restore w CI 7291822. Test retencji poprawiony po błędzie Windows. |
| Diagnostyka i limity API | P1 | 1/1/1/½/0 | 70% | 70% | test_usage, test_live_doctor, status i wersja. Rzeczywiste limity, metryki GPU i dostawcy niepotwierdzeni. |
| Windows i uruchomienie | P0 | 1/1/1/½/0 | 60% | 70% | Skrypt uruchomienia, pełny CI Windows Python i frontend PASS dla d3bd808. Natywny live.ps1 -Mode Check PASS dla a8bb885, local_status=ok. Rzeczywisty serwer/Ollama pozostają do odbioru na urządzeniu właściciela. |
| CI / regresja i offline | P0 | 1/1/1/1/0 | 60% | 80% | Aktualny scenariusz PWA plus osobny test czatu. Linux/Compose i Windows PASS dla d3bd808 i 927a005. a8bb885: pełny Linux + Windows PASS, natywny launcher, Compose i PWA; przebieg 50301332202. Dwa wyścigi zegara Windows rozwiązane. |

## Ocena wydania

Technicznie gotowy do dalszego odbioru na develop. RELEASE_READY pozostaje otwarte do czasu potwierdzenia wszystkich istotnych testów, źródeł, modelu i sprzętu. Żaden procent nie jest dowodem jakości inwestycyjnej.

## Osobny rejestr kryteriów News Intelligence — zakres i wynik
Równe kryteria techniczne i odbiorowe, niezależne od wcześniejszej pięciopolowej rubryki modułów. VERIFIED oznacza zaliczenie wyłącznie określonego kontrolowanego warunku, nie gwarancję trafności rynku. 

| # | Kryterium | Status |
|---:|---|---|
| 1 | Wspólne archiwum kontrolowanych źródeł | VERIFIED |
| 2 | Bieżące realne źródła i limity na komputerze właściciela (Fed 20 + ECB 10 lokalnie, FRED HTTP 403) | BLOCKED_EXTERNAL |
| 3 | Identyfikator, rewizja, korekty, współbieżność SQLite/PG | VERIFIED |
| 4 | F1 deduplikacji >=.95 na holdout | BROKEN (.667 ostatni nietknięty challenge; .545→1.00 i .222→1.00 poprzednie zestawy po dostrojeniu) |
| 5 | F1 encji >=.95 na nietkniętym holdout | VERIFIED (końcowy kontrolowany challenge F1 1.00, 8 przypadków; niezależny real-world odbiór otwarty) |
| 6 | Macro-F1 >=.90 na 150 jasnych oznaczonych tytułach | VERIFIED (1.00, kontrolowane) |
| 7 | Wznowienie kolejki w innym procesie, backoff awarii | VERIFIED |
| 8 | 50 rzeczywistych generacji Qwen i >=95% kompletności | BLOCKED_EXTERNAL |
| 9 | Walidacja cytatu, liczb, schematu na poziomie twierdzeń | VERIFIED |
| 10 | 75 referencyjnych obliczeń ekspozycji + recall jawnych powiązań 12/12, 0 FP w 20 kontrolowanych tytułach | VERIFIED |
| 11 | Referencyjny rozkład ryzyka i brak niepełnej historii | VERIFIED |
| 12 | Referencyjny szok z jawnymi założeniami | VERIFIED |
| 13 | Referencyjny OLS CAR, append-only oraz historyczne okna | VERIFIED |
| 14 | Walidacja rzeczywistych reakcji po pełnych horyzontach | BLOCKED_EXTERNAL |
| 15 | Klaster i hipoteza w aktualnym UI, event_id w rzeczywistym HTTP czacie, kontrolowane wejście | VERIFIED |
| 16 | Jednokrotny alert i aktualizacja rewizji, rollback outbox | VERIFIED |
| 17 | Niezależna rubryka ekonomiczna >=90/100 | BLOCKED_EXTERNAL |
| 18 | Brak prywatnego portfela w payload semantyki, izolacja UI | VERIFIED |
| 19 | Cykl Factory z wyraźnym zatwierdzeniem operatora rzeczywistych ścieżek cen (test kontrolowany, nie ocena ekonomiczna) | VERIFIED |
| 20 | Sprzęt właściciela RTX 3070/Ollama/Windows i odbiór realny | BLOCKED_EXTERNAL |

**14/20 = 70% VERIFIED**; 1 BROKEN, 0 PARTIAL, 5 BLOCKED_EXTERNAL. 15/20 (75%) ma przynajmniej kontrolowaną próbę techniczną lub test pośredni; nie jest to procent coverage linii kodu. Kryterium 4 nie jest zaliczone, nawet jeśli trzy zestawy regresyjne mają F1 1.00. Kryterium 5 jest zaliczone wyłącznie na nowym nietkniętym syntetycznym challenge (nie niezależnym zbiorze rynkowym). RELEASE_READY = NIE.

## 2026-12-19 — V2: oddzielna macierz i procenty
Najnowszy rejestr 26 modułów wraz z priorytetami i 15 bramkami: [NEWS_RELEASE_ACCEPTANCE.md](NEWS_RELEASE_ACCEPTANCE.md). Nie stosować subiektywnej oceny procentowej jako pomiaru. 26/26 etapów ma mechanizm lub ścieżkę integracji (nie pełną implementację). 4/15 bramek zweryfikowanych = 26,7%; 3 PARTIAL, 2 BROKEN, 6 BLOCKED_EXTERNAL. Testy Python 416/416, Node 25/25, chat replay 126/126 (zakres kontrolowany, to nie coverage kodu ani accuracy finansowa). Wymagana niezależna ocena ekonomiczna 90/100: nie zmierzono. Wiedza sektorowa 147/152 kontrolowany recall, dedup .667 (BROKEN), rzeczywisty Qwen 0/50. RELEASE_READY NIE.

Follow-up: sprawdzono niespójne strony i rzeczywisty tryb public-source+model (0/50, 35 dostępnych realnych klastrów). Zaktualizowana regresja 421 Python, pozostałe metryki bez zmian.

| Grupa odbiorowa V2 | VERIFIED / wymagane kryteria §46 | Procent |
|---|---:|---:|
| Okno wiadomości | 1/1 | 100% |
| Deduplikacja | 0/1 | 0% |
| Encje i klasyfikacja | 0/2 | 0% |
| Wykrywanie istotnych zdarzeń | 0/1 | 0% |
| AI, fakty, fallback, ucięcia, ocena użytkowa, 50 inferencji | 0/6 | 0% |
| Matematyka (kontrolowany zakres) | 2/2 | 100% |
| Zachowanie UI | 1/1 | 100% |
| Brak otwartych P0/P1 | 0/1 | 0% |
| Razem | 4/15 | 26,7% |

Mianowniki to wyłącznie określone bramki, nie szacowany poziom ukończenia kodu. Szczegółowy rejestr 26 etapów ma 5 VERIFIED (19,2%), 17 PARTIAL, 1 BROKEN, 3 BLOCKED_EXTERNAL. 421/421 testów backendowych (5 dodatkowych po pierwszym commicie V2) to pass rate, nie coverage kodu.

## 2026-12-19 — V3: nowy mianownik §63
| Grupa odbiorowa V3 | VERIFIED / wymagane | Procent |
|---|---:|---:|
| Źródła i okno | 1/2 | 50% |
| Dedup, encje, klasyfikacja, relevance | 0/4 | 0% |
| Qwen, kompletność, ekonomia, fakty, fallback, truncation | 0/6 | 0% |
| Matematyka i scenariusze | 2/3 | 66,7% |
| Brak zmian UI i otwartych P0/P1 | 1/2 | 50% |
| Razem | 4/17 | 23,5% |

Wcześniejsza rubryka modułowa K/T/I/U/R jest osobna. News 80% → 90% (1/1/1/1/½; częściowy odbiór R: 300 realnych nagłówków i 59 faktycznych komunikatów, ale producentowe źródła/model brakuje); Research Lab 70% → 70% (testowana ścieżka empiryczna, brak rzeczywistych review); Clarity AI 80% → 80% (diagnostyka i walidacja poprawione, GPU nadal 0); Diagnostyka 70% → 70% (kontrolowane metryki i rzeczywista niedostępność, niepełny odbiór sprzętowy); inne moduły bez zmiany. Ocena ½ R to przyjęta jawna interpretacja częściowego odbioru rzeczywistej usługi, nie 90% gotowości do wydania. V2 4/15 i V1 14/20 zapisane historycznie. Brak poprawnej realnej F1/oceny ekonomicznej. 

## 2026-12-19 — V4: ocena modułowa po rozszerzeniu ilościowym
Zachowano identyczną rubrykę K/T/I/U/R i ocenę wcześniejszych modułów. Nowe obliczenia bez nowego UI i bez rzeczywistego odbioru dostawców/sprzętu nie podwyższają sztucznie U/R. Poniżej aktualizacja sześciu modułów i dwóch przekrojowych; pozostałe bez zmian.

| Moduł | Priorytet | K/T/I/U/R | V3 → V4 | Nowy dowód / otwarta bramka |
|---|---|---|---:|---|
| Notowania, wycena USD / księga browser | P0 | 1/1/1/1/0 | 80% → 80% | spójne cash/invested, źródło/history mark/snapshot; autentyczne dane właściciela nieodebrane |
| Księga serwerowa | P0 | 1/1/1/0/0 | 60% → 60% | rachunkowa kontrola NAV i idle USD; UI nadal wycofane |
| Ryzyko i korelacje | P1 | 1/1/1/½/0 | 70% → 70% | 150 referencji ES, 245 OOS syntetycznych, 4 modele QLIKE, Kupiec/Christoffersen, AI tool; R otwarte |
| Struktura i koncentracja kapitału | P1 | 1/1/1/1/0 | 80% → 80% | denominator, Euler signed, ratio, top3/5; real odbiór otwarty |
| Dywersyfikacja i ETF | P1 | 1/1/1/½/0 | 70% → 70% | poprawiony zakres i jawne PCA/ETF model limitations; aktualne składy funduszy nieodebrane |
| Symulator i optymalizacja | P1 | 1/1/1/½/0 | 70% → 70% | ograniczenia, koszty, jedno pokwitowanie, walk-forward 11 okien; broker lot/tax/sector/FX constraints i R otwarte |
| Future Lab i stres | P1 | 1/1/1/½/0 | 70% → 70% | idle cash, common paths, 12 OOS, CRPS, reverse stress; brak realnych 2008/2020 i event calibration |
| Makro i benchmarki | P1 | 1/1/1/½/0 | 70% → 70% | poprawiona identyfikacja benchmarku, TE/IR/wealth; PIT macro vintages i realne źródła otwarte |
| Fundamenty i identyfikacja | P1 | 1/1/1/½/0 | 70% → 70% | DCF/DDM sensitivity, SEC v2 annual EPS/DPS/shares, ROA/ROE, coverage i EBITDA proxy; live SEC i peer data otwarte |
| Reakcje historyczne / Research Lab | P2 | 1/1/1/½/0 | 70% → 70% | walidacja OOS ilościowa i receipt, nie importujemy syntetycznych fixture do historycznych obserwacji |
| Clarity AI | P0 | 1/1/1/1/0 | 80% → 80% | 150/150 controlled replay, trzy nowe jawne narzędzia walidacyjne, 0/50 prawdziwych analiz Qwen |
| Diagnostyka | P1 | 1/1/1/½/0 | 70% → 70% | rzeczywista odmowa/metryki CPU/RSS oraz skrypt Windows -QuantitativeModel; brak GPU |

### V4 bramki §90–93 (odrębny mianownik, nie pokrycie kodu)
| Grupa | VERIFIED / wymagane | Procent |
|---|---:|---:|
| Matematyka, wyłącznie określony kontrolowany zakres | 7/10 | 70% |
| Empiria / certyfikacja | 0/7 | 0% |
| AI, rzeczywiste analizy | 0/9 | 0% |
| Integracja | 2/8 | 25% |
| Łącznie | 9/34 | 26,5% |

§90: VERIFIED dla krytycznych wykonanych referencji, spełnienia testowanych ograniczeń solvera, agregacji w zakresie fixture, kowariancji (testowane macierze), scenariuszy, jawnego missing, reprodukowalności. PARTIAL globalny brak błędów, wszystkie jednostki/waluty oraz pełny brak demo w zakresie real (UI ma jawnie modelowe obszary, nieweryfikowane wszystkie ścieżki). §91: brak niezależnego rynku/odpowiedniego datasetu, 7 bramek BLOCKED_EXTERNAL w zakresie postulowanej certyfikacji; implementacja chronologii testowana osobno, nie zalicza pełnej empirii. §92: 50 real i independent score oraz real fallback/truncation/critical errors BLOCKED_EXTERNAL, tool use/unit/snapshot/uncertainty PARTIAL (controlled tylko). §93: VERIFIED zachowanie UI (zero zmodyfikowanych src i styli), ograniczenia udokumentowane. PARTIAL: wszystkie critical engines shared data, wersjonowanie wszystkich wyników, chatbot i source of truth; BROKEN brak otwartych P0/P1 (V3 dedup, inne nieodebrane); lokalna pełna regresja 612/612, P0/P1 CI success, finalny push CI w chwili tego wpisu oczekiwany, kryterium pełnej regresji finalnej PARTIAL do potwierdzenia. RELEASE_READY NIE. Historyczne procenty V1–V3 bez zmiany.

## 2026-12-19 — V5 intelligence update
Same K/T/I/U/R rubric; no increase based solely on controlled tests. V4 final regression CI 50523112132 succeeded, V4 historical gates now 10/34 (29.4%).

| Module | K/T/I/U/R | V4 → V5 | Evidence / limitation |
|---|---|---:|---|
| Clarity AI | 1/1/1/1/0 | 80% → 80% | 150 replay, 50 tool-route cases, typed claim repair; 0/50 actual Qwen |
| Fundamentals / identity | 1/1/1/½/0 | 70% → 70% | compatible annual period comparisons; provider/expert acceptance missing |
| Diagnostics | 1/1/1/½/0 | 70% → 70% | actual synthesis vs planner receipt, local JSON report; GPU missing |
| Risk / optimization / Future | 1/1/1/½/0 | 70% → 70% | same-request panel and provenance checks; no new empirical acceptance |
| Research Lab | 1/1/1/½/0 | 70% → 70% | event dependency; no new external observations |
| News | 1/1/1/1/½ | 90% → 90% | unchanged real coverage; no real Qwen or dedup cure |

V5 gates (separate denominator, detailed LLM_RELEASE_ACCEPTANCE.md): LLM 0/10 (0%), RAG 2/9 (22.2%), Asset Intelligence 0/10 (0%), total 2/29 (6.9%). Performance §89 actual model NOT_TESTED/BLOCKED_EXTERNAL. No change in other modules; no readiness claim.

## 2026-12-19 — V6 controlled integration milestone
Same 5-part K/T/I/U/R rubric; no increase in real-provider R based on fixture. V6 changes documented by package in V6_IMPLEMENTATION_PROGRESS.md. Controlled validation scoped to implemented paths.
| Module | K/T/I/U/R | V5 → V6 | Evidence / limitation |
|---|---|---:|---|
| Start/navigation | 1/1/1/1/0 | 80% → 80% | No login wall; explicit illustrative mode, controlled mobile/desktop |
| Authorization/privacy | 1/1/1/1/0 | 80% → 80% | Reject unconnected public API payloads, local private boundary retained |
| Browser ledger/quotes | 1/1/1/1/0 | 80% → 80% | Demo migration and exact-day NAV path, no owner account acceptance |
| History | 1/1/1/1/0 | 70% → 80% | Active Home history with raw marks/FX, controlled browser; historical actions/real data outstanding |
| Risk/correlations | 1/1/1/1/0 | 70% → 80% | Active risk cards, matrices, real engine with controlled transport, receipts; no empirical acceptance |
| Asset intelligence | 1/1/1/½/0 | 70% → 70% | Added actual provider profile UI and matched balance signals; other asset/valuation fields incomplete |
| Macro | 1/1/1/½/0 | 70% → 70% | Added active macro panel and paired rules; no PIT or calibration |
| ETF/knowledge | 1/1/1/½/0 | 70% → 70% | Actual USD weights or manual hypothetical basket; independent constituents absent |
| Optimization and Future | 1/1/1/½/0 | 70% → 70% | Receipt and same-scope isolation; real acceptance/constraints incomplete |
| Clarity AI | 1/1/1/1/0 | 80% → 80% | V6 suite 120 fixed questions, actual 0/100; no score inflation |
| Other modules | unchanged | unchanged | Prior controlled implementation retained, no new real validation |

RAG V6 holdout @3=88.89%, @5=90.74% versus required 95%; no independent precision or adequate negative evaluation. No new actual-model or provider acceptance credited. NOT_RELEASE_READY.

Follow-up WP09/WP10: existing minimum/maximum weight, maximum net turnover and optional transaction cost now wired into Simulator, P05/P95 displayed from the same paired Future Lab paths, legacy quantiles preserved. Controlled browser and Python regression; rubric remains 70% → 70% for these two modules due missing full constraints, empirical data and R. No gate inflation.

RAG follow-up: delivered expected domain 96/108 positive holdout, external pre-registered review harness added; no change to rank/held-out labels or percentage. Latest local full Python 682/682, no independent model score.

## 2026-12-20 — V7 critical intelligence repair (current)
Same K/T/I/U/R five-part rubric, controlled tests not real-model certification. Historical rows above retained for audit.

| Moduł / scope | P | K/T/I/U/R | Techniczne pokrycie | Ograniczenie |
|---|---|---|---:|---|
| Clarity AI: general economics, asset and event intent | P0 | 1/1/1/1/0 | 80% | Actual 0/100 Qwen; independent quality blocked |
| Asset valuation and public evidence | P0 | ½/1/1/1/0 | 70% | SEC annual and conditional EPS ratio; TTM, peers, forward and live authorized market acceptance open |
| News relevance, dedup and event detail | P0 | 1/1/1/1/½ | 90% | Actual ECB public source + exact excerpt; independent ranking, general dedup .9333, actual semantic model open |
| News images | P1 | ½/1/½/1/0 | 60% | Local placeholder and approved URL gate; broader authorized imagery/content-type evidence open |

**NOT_RELEASE_READY**. These percentages measure technical criteria only. V7 scoped reports and actual evidence: V7_CRITICAL_REPAIR_REPORT.md, V7_ACTUAL_AI_BENCHMARK.json, V7_NEWS_ACCEPTANCE.json, V7_UNRESOLVED_DEFECTS.md. No historical gate denominators increased or retroactive certification.

## 2026-12-20 — V8.1 incremental root-cause repair
Same K/T/I/U/R rubric, technical coverage only (not expert score). Do not increase real acceptance for fixtures.
| Module | K/T/I/U/R | V7 → V8.1 | Evidence / limitation |
|---|---|---:|---|
| Clarity AI | 1/1/1/1/0 | 80% → 80% | Single final context, bounded recovery and priority scheduler; real Qwen 0/100 |
| Asset/fundamentals | 1/1/1/½/0 | 70% → 70% | Strict discrete quarter TTM, no live SEC authorization or split-adjusted P/E |
| News | 1/1/1/1/½ | 90% → 90% | Actual Fed/ECB RSS partial coverage and BLS calendar; independent dedup/semantic/relevance unmet |
| News visuals | unchanged | 60% → 60% | Existing artwork retained; upcoming list separate; no independent image audit |
| Official forward calendar (BLS scope only) | 1/1/1/½/1 | new scoped capability: 90% | BLS real 313 parsed, zero invalid; complete world/issuer calendar not measured |

Actual model/independent acceptance: **0 measured**; independent expert scores null. RELEASE_READY NO.

Follow-up: raw official FOMC tentative schedule L3 (8 parsed, 0 unparsed), separate tentative display and exact date-only status; no promotion to confirmed without evidence. Real-model and independent acceptance remain 0. No broad module score increase.

### 2026-12-20 — CLARITY AI FINAL ENGINEERING COMPLETION checkpoint
Baseline V8.1 fd801191 CI 50579594207 SUCCESS, main unchanged. Scope AI only. Previous K/T/I/U/R rubric maintained: Clarity AI 80% → 80%; actual inference remains 0/100, no independent expert acceptance. New strict owner-directed binary engineering register is a **separate denominator**: 8/19 fully evidenced requirements (42.11%), 11 incomplete, 3 external acceptance items not counted. See CLARITY_AI_COMPLETION_REGISTER.md. No overall readiness or expert certification.
| In-scope capability | Current evidence | Status |
|---|---|---|
| Knowledge library | 102 cards, 60 educational examples, all reference-linked; 30 actual official Fed observations (not market impact studies) | Technical catalog complete; historical studies incomplete; independent review pending |
| Fine-grained RAG | 44 authored development cases, @3 95.24%, @5 100%, compiled delivery 95.24%; broad label precision@5 35%, source precision unknown | Incomplete |
| Context & runtime | bounded stages plus deterministic portfolio results, adaptive actual-count calibration, four-arm comparison/review workflow | Staged full synthesis and target token calibration incomplete |
| Financial evidence | discrete quarters, period guard, matched peer ratios, optional cost-budgeted vendor market cap, reverse DCF, issuer-unconfirmed earnings dates | Partial |
| Application | controlled 751 Python (749 at first checkpoint + 2 new regressions), 150 replay, 28 Node, TS/build, 16 PWA+8 chat cases including exact conversation (two final source-code CI runs SUCCESS) | Engineering regression passed; independent quality pending |
| Actual Qwen/provider acceptance | 0/100; no model, GPU, six credential/config values absent; Fed/ECB accessible | PRODUCTION_ACCEPTANCE_PENDING |

PROGRAMMING_INCOMPLETE, RELEASE_READY=NO.
