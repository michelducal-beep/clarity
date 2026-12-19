# API prywatne · kontrakt v1

[Dotychczasowe trasy i przykłady księgi](docs/LIVE_API.md) pozostają dostępne. Wersja v1 jest dokumentacyjna. Ścieżki zachowują prefiks /live. Specyfikacja generowana przez FastAPI jest dostępna pod [OpenAPI](http://127.0.0.1:8000/openapi.json). Typy odpowiedzi obejmują m.in. porównania i makro. Część starszych odpowiedzi nadal jest słownikami. Frontend powinien ignorować dodatkowe pola, sprawdzać status i nie przekształcać null w zero. Endpointy prywatne wymagają nagłówka Authorization Bearer z wyjątkiem lokalnej przeglądarki obsługiwanej przez regułę same-origin loopback w boundary.py.

## Zmiany od c6da7af

| Trasa | Wejście i wynik |
|---|---|
| GET /live/search | Dodatkowe kind=sec przeszukuje katalog SEC według nazwy, symbolu lub CIK i zapisuje do 40 dopasowań. Wymaga SEC_USER_AGENT. |
| POST i GET /live/listing-events | POST wymaga asset_id, previous, ticker, status (active, suspended, delisted), effective ze strefą, evidence i identity. To ostatnie podaj w kolejności pierwszego dostępnego identyfikatora ISIN, CoinGecko, SEC CIK. GET wymaga asset_id. Brak potwierdzonego zdarzenia daje unknown. Kod 409 przy kolizji lub cofnięciu historii. |
| POST /live/trades | Dodatkowe kind=split. Quantity oznacza nowe jednostki na jedną dotychczasową, np. 2 lub 0.5. Bez price, prowizji, kursu i przepływu. Każda operacja wymaga stabilnego uid. |
| GET /live/benchmark | benchmark=SPY, BTC lub ETH. Opcjonalny asset_id zastępuje portfel pojedynczą pozycją. Wersja common-dates-v1. Baza indeksów 100 przed pierwszym zwrotem. Źródła, obserwacje, beta, korelacja, nadwyżka i dwie tablice indeksów na wspólnych datach. rolling_correlation zawiera null przed 60 zwrotami. |
| GET /live/macro | Odczyt bez pobierania. Opcja history=true dodaje values według daty. Źródło, jednostka, ostatni dzień, czas pobrania, identyfikator wejścia, liczność, jakość. |
| POST /live/macro | Odświeża osiem serii FRED. curve_10y_2y_pp w punktach procentowych, cpi_yoy_fraction jako ułamek. Brakujące pola mogą zostać pominięte. |
| GET /live/snapshots | limit 1–50. Ostatnie migawki analiz w całym prywatnym środowisku, z wagami, jakością, okresem, metodą i źródłami. Symulacje nie są zapisywane jako stan rzeczywisty. |
| POST /live/risk | Nowe pola metrics.covariance, var_95, tail_count, sharpe_zero, sortino_zero, rolling_60, concentration, regime, returns. Sentyment grup w sentiment_groups. Źródła zawierają relative_volume_20 jeśli podano wolumen. input_id wiąże wynik z danymi i metodą. |
| POST /live/simulate | comparison.exposures podaje zmiany udziałów. contribution_delta w kolejności assets. stress_replay pokazuje oba wyniki w najgorszym dniu portfela sprzed symulacji. |
| POST /live/news | image_url, url oraz entity_sentiment, wyłącznie dla jednoznacznego powiązania i wartości od −1 do 1. Obrazy nie są ładowane automatycznie. |
| POST /live/explain | local_summary pozostaje dostępne przy awarii AI. context zawiera scenario_context, current_macro, opcjonalne current_snapshot i dane o historycznych reakcjach. Scenariusze nie mają skalibrowanych prawdopodobieństw. |
| GET /live/usage | providers.Claude.cost ma status, walutę USD, dzienną i miesięczną kwotę wraz z rezerwami, reserved_month oraz limity. Kwoty jako napisy dziesiętne lub null. |
| GET /live/jobs | schedule i do 100 ostatnich prób z cycle, started, attempts i status. Ponowienie po przerwaniu przy następnym cyklu. |
| GET /live/push/key | public_key w Base64URL. 503 jeśli kontakt lub klucz nie jest skonfigurowany. |
| POST /live/push/subscribe oraz /unsubscribe | JSON z endpoint i opcjonalnym book. Tylko dozwolone usługi push. Brak danych portfela w wiadomości. |
| POST /research-lab/reactions | Target z category, asset, benchmark, currency, horizon, k. Do k ostatnich zweryfikowanych obserwacji o dodatniej jakości. Ustaw currency=USD jawnie. |
| POST i GET /research-lab/experiments | POST wymaga Target i hypothesis. Zapisuje parametry, skrót danych, zakres walidacji i testu oraz porównanie błędów. GET zwraca do 100 wyników. |

## Zdarzenia i wykresy

POST /research-lab/import przyjmuje rows według [schematu badawczego](docs/research.md). Do horyzontów sesyjnych 1, 5, 10, 20, 60 można dodać jednocześnie path i benchmark_path. To skumulowane zwroty liczone od wejścia, od zera do końcowego wyniku włącznie, długość horizon + 1. Nie przekazuj pojedynczych dziennych zmian w tych polach. Opcja 1h nie obsługuje ścieżek. Wymagane są rzeczywiste czasy dostępności, rozpoczęcia i zamknięcia obserwacji. Weryfikacja ekonomiczna źródła należy do procesu importu.

Pola asset_path i excess_path powstają od 10 kompletnych ścieżek. Oś X oznacza sesje od wejścia. mean, median i band_10_90 są ułamkami. Ścieżki pojedyncze zawierają max_drawdown i recovery_session. Brak ścieżki oznacza brak podstaw do jej odtworzenia. Nie interpoluj.

## Integracja widoku

W `src/Live.tsx` pozostawiono obliczenia ilościowe po stronie API. Demo w `src/app.tsx` nadal korzysta z osobnego katalogu, przykładów i symulacji. Wskaźniki w demo nie powinny być przepinane na księgę USD bez zmiany kontraktu. Po błędzie sprawdź status i czas ostatniej obserwacji. Pojedynczy token nie jest mechanizmem separacji właścicieli.

## Rozszerzenia Live USD v1

| Trasa | Kontrakt |
|---|---|
| GET /health | Publiczna odpowiedź status ok, api_version 1. Bez dostawców i danych księgi. |
| POST /live/corrections | before jako oryginalny Trade, replacement jako pełny Trade o tej samej tożsamości albo null dla anulowania, reason od 3 do 250 znaków. Konflikt 409 wymaga ponownego odczytu. Błąd odtworzenia 422 wycofuje zmianę. |
| GET /live/journal | current i previous po maksymalnie limit rekordów, domyślnie po 50, najwyżej 250. Czas przy previous oznacza zastąpienie. |
| POST /live/history | points z at, value, net, profit, twr w procentach albo null. missing liczy dni bez kompletu cen, unavailable obejmuje też źródła archiwalne. |
| POST /live/actions?asset_id=… | items do ręcznego uzgodnienia, missing wymienia nieodświeżone rodzaje. Daty ISO i observed. Brak zapisu transakcji. |
| POST /live/risk | screen korzysta z lokalnej historii. Nowe metrics.factor_risk, half_volatility i stress_correlations. Źródła zawierają median_turnover_usd. |
| GET /integrations oraz POST /integrations/test/{name} | Ostatni test w procesie serwera i test na żądanie. Claude i Ollama zwracają dostępność modelu, bez generowania odpowiedzi. |

Wszystkie powyższe prywatne trasy wymagają Bearer. Księga domyślna to main. Zmiana zapisów tworzy nową przestrzeń dla chwilowych wycen, a historię dzienną oblicza się ponownie. Wcześniejsze wyceny pozostają w archiwum.

POST /live/risk zwraca metrics.fear.score i components. POST /live/explain udostępnia context.observed_reactions z instrumentem, benchmarkiem, horyzontem, liczbą dat i medianą w ułamku lub null. Zadanie reactions zapisuje w result liczbę odświeżanych serii, niepowodzeń i zamkniętych obserwacji. Przetwarzanych jest do 3000 ostatnich zgłoszeń przez maksymalnie 180 dni. Podsumowanie przegląda do 5000 ostatnich zamkniętych wyników.

## Zmiany struktury własności

POST /live/trades obsługuje spinoff (wydzielenie) i exchange (pełna wymiana). asset_id oznacza otrzymany instrument, parent_id źródłowy, quantity łączną liczbę nowych jednostek, cost_percent procent przenoszonego kosztu, broker_ref unikalny identyfikator pozycji wyciągu w księdze. Oba instrumenty muszą być akcjami. Pełna wymiana wymaga 100%, a wydzielenie wartości między 0 i 100 z wyłączeniem granic. Powtórzenie aktywnego broker_ref z innym uid daje 409. Zmiana identyfikatorów wymaga anulowania.

POST /live/explain udostępnia excess_path tylko przy dostatecznej liczbie zweryfikowanych ścieżek. W Live USD mediana dzienna jest prezentowana w punktach procentowych. Kwantyle końcowe pokazują rozrzut obserwacji.

## Centrum wiedzy

Wszystkie endpointy /live/factory wymagają tokenu serwera. [Sterowanie kolejką](DATA_PIPELINE.md), [karty](ASSET_INTELLIGENCE_METHODOLOGY.md), [wyniki badań](KNOWLEDGE_BASE_SCHEMA.md) i [badanie wydarzeń](EVENT_STUDY_METHODOLOGY.md) opisują kontrakty. POST /live/factory/validate uruchamia lokalną walidację, zapisuje rewizje ustaleń i zwraca models oraz groups. POST /live/risk dodaje pressure przy dostępnym wyniku cenowym. POST /live/explain zawiera w kontekście asset_cards i findings ograniczone czasowo. Brak danych oznacza pustą kolekcję.

## Portfel widoczny w DemoApp · grudzień 2026

- Frontend wylicza aktualne nominalne udziały z kompletu potwierdzonych cen USD i jednostek, bez gotówki. Dla statusów stale/demo możliwa jest wyłącznie oznaczona wycena, bez aktualnych wag i HHI. Brak danych nie uruchamia składu przykładowego.

- POST /live/chat z polem visible_positions używa wyłącznie migawki widocznych jednostek. Pole revision pozostaje wymagane dla kompatybilności i przy tym zakresie ma wartość browser. Bez pola visible_positions obowiązuje rewizja księgi serwerowej. Jawnie pusty słownik nigdy nie odczytuje księgi.
- POST /live/dashboard-news przyjmuje visible_positions i opcjonalne event_id. Odczytuje archiwum, przelicza ekspozycję wyłącznie z kompletnych świeżych cen dla widocznych pozycji, a dla event_id zwraca kontekst wydarzenia. Nie generuje AI i nie pobiera nowych nagłówków. basis=browser_weights. Brak wyceny oznacza insufficient_evidence, ekspozycję null.
- POST /live/dashboard-risk przyjmuje visible_positions. Cenami i danymi historycznymi zasila istniejący silnik live_features. basis=browser_weights, success zawiera źródła, obserwacje, annualization i metrics. Nie podstawia danych syntetycznych. Pusta lista lub niepełne ceny => insufficient_evidence. Timeout => provider_unavailable. UI stresu używa metrics.stress_score (ranga 21-sesyjnego ryzyka spadków względem maks. 252 wcześniejszych okien, minimum 60, remisy z wagą 0,5). Nie jest to emocja ani prawdopodobieństwo spadku. Cash nie należy do wag zainwestowanej części portfela.
- POST /live/dashboard-simulation przyjmuje visible_positions i simulation={asset_id,amount_usd,funding}. Zwraca basis=browser_weights, parametry, total_usd, proposed oraz wynik live_features z metrics i after.metrics przy sukcesie. Nowe środki zwiększają mianownik o amount_usd; rebalance proporcjonalnie sprzeda część istniejących pozycji wyłącznie w modelu. Cash => requires_parameters / cash_usd_unverified; zbyt duże przeniesienie => insufficient_funds; niepełna wycena lub nieaktualna cena kandydata => insufficient_evidence. Brak transakcji lub wyników na danych zastępczych. Clarity AI akceptuje jawne simulation w zakresie browser i generuje tę samą kanoniczną tabelę także przy niedostępności modelu.
- POST /live/dashboard-optimization przyjmuje visible_positions. Porównanie aktualnych i docelowych w istniejących instrumentach, bez dźwigni i krótkiej sprzedaży. Minimum wariancji Ledoit–Wolf na wspólnej próbce, target, weights, metrics, after, sources, as_of, observations. Wymaga >=2 różnych instrumentów, aktualnych cen, historii i poprawnego rozwiązania.
- POST /live/dashboard-future przyjmuje visible_positions. 500 par historycznego bootstrapu (3 miesiące, 21 sesji/mies., bloki 20 sesji, przywracanie wag co miesiąc), obecne i równe wagi, kwoty USD, bez dodatkowych przepływów, podatków, opłat ani inflacji. history[-1].real zawiera dwa wektory P10/P50/P90, initial_usd, źródła, datę, liczbę obserwacji. Brak danych lub nieaktualność zwraca jawny status. Wynik nie jest prognozą lub rekomendacją. Oba endpointy dzielą silniki z narzędziami AI.
- Wszystkie pięć endpointów wymagają jawnego pola visible_positions (maks. 50 tożsamości), dodatnich skończonych jednostek i autoryzacji. Nie zapisują transakcji i nie wysyłają danych do modelu chmurowego.


### Trwałe wydarzenia News Intelligence
- `POST /live/news` i istniejące oficjalne źródła archiwizują artykuł i klaster niezależnie od wag. Wydarzenie ma `id`, `revision`, `article_count`, `article_evidence`, `sources`, `first_published`, `last_published` i `evidence_status`. Niezależność publikujących pozostaje null.
- `POST /live/dashboard-news`: `snapshot_id` jest skrótem bieżącego zestawu pozycji i cen. Szczegóły zawierają `portfolio_snapshot_id`, brakujące ceny, `semantic`, `analysis_status`, `lookthrough_exposure`, `etf_coverage`. Identyfikator zdarzenia jest stabilny przy kolejnych rewizjach. `ai_impact=null`: dawny wynik modelu nie jest używany do istotności. `semantic` jest niezweryfikowaną interpretacją z cytatami, a nie liczbowym wynikiem portfela. `context.sensitivity` przedstawia jawny, mechaniczny szok, nigdy prognozę cen.
- `GET /news/schedule`: dotychczasowe statusy źródeł oraz `semantic_jobs` (liczniki pending/running/retry/complete/failed/superseded). Brak OLLAMA_MODEL pozostawia trwałe zadania oczekujące.

### News Intelligence: monitoring and quantitative context
- Job state `waiting_model` persists through local service outages, retrying with bounded backoff; validation errors have a finite retry allowance. Multi-label `categories`, `possible_conflicting_events`, `impact_score_version`, `importance_class`, `relevance_status` are additive. No automatic direction inference.
- Event detail `context.portfolio_risk` is a current cached historical risk panel, missing status when stale or incomplete. `context.outcome_validation` is append-only observed unverified reaction for this event, separate from prior analogues; `market_model` is conditional OLS residual or insufficient_evidence. 
- `GET /news/schedule` persists source health and last successful poll. `LIVE_DAILY_REACTIONS=1` with active news schedule permits public outcome series refresh (at most 24/day; existing adapter budgets still apply); no private portfolio required. 

### Public observed research receipts
- GET /research-lab/observed?limit=100 lists public settled outcomes, receipt hash, eligibility and prior review (authorized server routes).
- POST /research-lab/observed/review with observation_id, decision (approve/reject), confirmed_by_operator=true, evidence_url (HTTPS), and note. Approval requires original event revision and validated provider price receipt, verifies point-in-time availability and recomputes paths; persists separate research record and review receipt. No model promotion, no portfolio contents, no trade. Duplicate identical review returns its receipt; conflict 409; incomplete/nonreproducible evidence 422.
- Existing Factory synthesis uses the newly approved measured return observations under its sample requirements. Source evidence and prior model analysis are not changed.
- Optional server-only FRED_API_KEY selects the official JSON observations API instead of CSV; the key never enters browser or model payload.
- New article evidence includes matching receipt: matching.version, mode, candidates (bounded IDs and scores) and matched_event when applicable; existing historical rows can have null. Ambiguous competing matches remain separate. No historical cluster mutation.

## News V2 (additive, brak zmian UI)
- POST /live/dashboard-news: odpowiedź listy zawiera `coverage` (168 h, status źródeł, liczby i granice publikacji, kompletność) oraz `impact_v2` dla każdego wydarzenia. Przy event_id kontekst zawiera `presentation`, `sector_mechanisms`, statusy scenariusza i dowody. Poprzednie pola zachowane.
- GET /knowledge/economic-mechanisms: wersjonowana publiczna biblioteka mechanizmów, status reference_unvalidated. 
- POST /live/dashboard-news-scenario: prywatny jak istniejący browser dashboard, event_id, revision, visible_positions, jawne shocks, assumption_note (15–500 znaków), horizon, paths, seed. Rewizja obowiązkowa. Wariant paired baseline/conditional/paired_difference, percentile return/USD, contribution i receipt. `hypothetical_conditional` / `not_event_calibrated`; brak aktualnej rewizji, pewnej wyceny, cache historii lub linku => jawny błąd/status, nie fikcyjne liczby. Żadnego zapisu prywatnego scenariusza i przekazywania go modelowi. Patrz EVENT_CONDITIONAL_MONTE_CARLO.md.
- Chat event tool korzysta ze wspólnego kontekstu/presentation i impact_v2, nie niezależnej fikcyjnej oceny. UI pozostaje zatwierdzony; expose nowego widoku wymaga zgody.

## News V3 — dodatki kompatybilne do backendu
- GET /news/schedule: metryki kolejki (stany, aktywne, oldest_active_age_seconds, created_24h, completed_24h); priorytet ordinalny i aging; wartości to stan trwałej kolejki, nie gwarantowana przepustowość.
- Rewizja semantyki: opcjonalne claim_id, depends_on; zależności nieistniejące/odrzucone/cykliczne są usuwane, audyt walidacji i diagnostyka z hash/elapsed/transport/queue age. Brak wysyłania wag do modelu.
- Artykuł ze źródła Fed_historical_replay: historical_provenance (corpus_id, publication_precision, release_time_evidence, detail_retrieved_at, scope); tylko izolowany skrypt odbiorowy, prawdziwa data pobrania, nie stan historycznej wiedzy.
- POST /live/dashboard-news-scenario: shocks + assumption_note nadal razem wymagane dla B (scenario_level=B); oba pominięte → automatyczny check research i scenario_level=C, status insufficient_evidence bez liczb scenariusza. Incomplete valuation C; brak pojedynczego elementu z pary 422, nieaktualna rewizja 409. Nie generujemy A. Research.method, sample, phases, min_train/min_test, evaluated i tylko przy wystarczającej próbie metryki OOS. Wyniki prywatnego koszyka ephemeral; archiwum i UI bez modyfikacji.
- /live/dashboard-news context.event_simulation: research_check_or_explicit_hypothesis, automatic_level C, manual_level B. Istniejące ścieżki i obliczenia niezmienione; żadna nowa funkcja UI.

## V4 P0 — korekty matematyczne, zgodne dodatki
- metrics.es i var_95 stosują tę samą wersję historical_exact_tail_mass_v2; jawne loss_method (confidence, tail_count, tail_mass, unit fraction, one_observation), signed loss może być ujemny. Nie maksymalna strata. percentage_risk_contribution signed, standalone_volatility, diversification_ratio, top3_concentration, top5_concentration, risk_hhi_basis; annualization_basis i luki kalendarza.
- Browser risk/optimization/future/simulation mają identyfikator snapshotu jednostek/notowań; risk i opt/future wyłącznie instrument-only. Chat zwraca snapshot_id oraz snapshot_basis; server ledger zachowuje rewizję. historical_panel wiąże szereg, źródła, wagi i daty w panel_receipt; optymalne wagi i przed/po są porównywane na tym samym panelu.
- Wycena serwerowa: invested_usd, account_weights (CASH + instrumenty względem pełnego NAV), legacy weights ma weight_basis=invested_instruments_only; braki nie podają pełnego NAV. Future Lab księgi serwerowej traktuje jawnie USD cash jako nieoprocentowaną stałą kwotę poza ryzykowną alokacją. Brak zweryfikowanej gotówki w browser API pozostaje jawny (cash_usd=null).
- Benchmark: relative_wealth_fraction różni się od starego excess_fraction (różnicy zwrotów); tracking_error_annualized, information_ratio i annualization tylko przy odpowiedniej próbie. lab/risk identyfikuje first_asset_proxy_not_market_benchmark przy braku benchmarku.

### V4 — walidacja ilościowa (additive, bez zmiany UI)
- /lab/risk-validation: Sample + window (60–2000, efektywne min 120 dla 95% / 1000 dla 99%), confidence .95/.99. Min 100 i max 250 OOS, records z train_end < index, Kupiec/Christoffersen, QLIKE sample/LW/OAS/EWMA, ES severity. Null przy braku identyfikacji, sparse_asymptotics jawne. evaluated_not_certified albo insufficient_evidence.
- /lab/optimization-validation: Sample + window (60–2000), horizon (5–63), annualization 252/365, min_weight/max_weight [0,1], max_turnover [0,1] lub null, cost_bps [0,1000] lub null. Min 3, max 12 niepokrywających się okien. Zwrot/vol/ES/drawdown/turnover na strategii min variance/equal/current, jawne ograniczenia; benchmarki nieobjęte cap. Nieznany koszt => gross, nie założony rzeczywisty zerowy koszt.
- /lab/simulation-validation: Sample + window, horizon 1/5/20, paths 1000–5000, block 1–20, seed. Min 5 max 12 okien, block vs iid, coverage, width, pinball, CRPS; nie kalibracja news.
- /live/dashboard-optimization: istniejący payload plus opcjonalne min_weight/max_weight/max_turnover/cost_bps. Solver podaje target, gross_trade_fraction, one-way turnover, min feasible turnover, objective before/after, in_sample_improvement, condition number, maximum_constraint_violation, cost estimate (null jeżeli brak). Infeasible => insufficient_evidence, nie zlecenie. Przy ograniczeniach wymagających zmiany portfela, wzrost wariancji jest jawny.
- /live/dashboard-risk-validation, /live/dashboard-optimization-validation, /live/dashboard-simulation-validation: visible_positions + odpowiednie powyższe parametry bez tablicy returns/weights; działają na tym samym zweryfikowanym historycznym panelu co istniejące silniki. Zwracają snapshot_id, panel_receipt, sources, dates, invested_instruments_only, status. Private same-origin/bearer jak pozostałe live. Brak danych/aktualności => brak wyniku; bez automatycznych wywołań przez UI.
- /lab/valuation-scenario: method dcf/ddm, assumptions object; jawne D&A/tax wymagane dla DCF, USD i nominalna jednostka, znane pola, bounded growth/horizon/share count, DDM positive payout. Result + input_receipt + sensitivity grid; null dla niedopuszczalnej komórki; 422 przy niepoprawnym modelu, tylko scenario. Ten sam operator w istniejących DCF:/DDM: JSON pytaniach AI.
- AI tool registry V4: risk_model_validation, allocation_validation, monte_carlo_validation: tylko portfel w autoryzowanym snapshot, skrót pokwitowanych wyników, nie surowe rekordy. Plan deterministyczny przy wyraźnym pytaniu o walidację/backtest/kalibrację portfela; żadne nowe zlecenia. ES w prompt i wyniku kanonicznym na wspólną obserwację, dokładna masa ogona, nie ceil-average.
- /lab/stress-scenario, /lab/reverse-stress: explicit normalized weights, unique named factors + units, exposures matrix asset×factor, factor bounds, optional linear inequality matrix/limits, assumption_note. Forward shocks or reverse scales (positive) / target_loss fraction. Linear sensitivity, contributions, scenario status hypothetical_only, infeasible explicit. No market estimates, probabilities, generated betas or trades.
- SEC us_gaap_annual_usd_v2: EPS/DPS USD/shares, weighted average diluted shares (shares, not point-in-time shares), annual D&A and interest. EBITDA proxy only when dates match, coverage denominator positive. Annual ROA/ROE only with matching fiscal period and positive reported mean balance endpoints. Forward P/E and market multiples withheld without point-in-time price/share/forecast evidence.

## V5 chat evidence and diagnostics (additive, no UI change)
The existing chat response keys and statuses remain. Diagnostics adds depth, scope, coverage.typed_scalars, synthesis (actual transport receipt where available), repair (attempted/accepted and issue codes only). Scalar receipts in local synthesis payload identify metric, asset, source path, stored unit, observation date, horizon, snapshot when present and status; SHA-derived IDs are local, not source URLs and not independent verification. Missing metadata stays missing. Snapshot, basis and same-scope panel/data-hash mismatches lead to partial_data; no numeric interpretation. Tools reject duplicate, disallowed, unsupported or wrongly scoped inputs before dispatch. Event research without returned headlines: blocked_dependency. Shared historical panel is request-local, no cross-user cache. Fundamentals contains method and conditional annual_comparison (when compatible SEC annual periods and reported tags exist). No private data sent to remote models.
