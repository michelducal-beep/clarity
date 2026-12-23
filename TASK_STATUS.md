# Clarity · rejestr historyczny

## CRITICAL NEWS INTELLIGENCE REGRESSION RECOVERY · 22 grudnia 2026

- Widok Wpływ odtwarzał przyszłe terminy, ale szczegóły i symulacja obsługiwały wyłącznie rekordy wiadomości archiwalnych. Przyszłe katalizatory otrzymały analizę portfela, trzy warianty ekonomiczne, historię porównawczą i dostęp do istniejącej symulacji na parach ścieżek. Wersja wydarzenia i migawka wyceny są sprawdzane przed obliczeniem.
- Lokalne Chromium na 360, 390, 768 i 1440 px wyświetliło trzy przyszłe wydarzenia, bez przewijania poziomego. Przy PCE powiązanie NVDA było sektorowe. Przy wdrożeniu decyzji EBC nie wykryto powiązania z pozycjami użytymi w próbie. Na 250 rzeczywistych wspólnych obserwacjach oraz 5000 ścieżkach jawne szoki ±2% dla NVDA dały medianę dodatkowego wpływu ±0,57% dla tymczasowego portfela w horyzoncie pięciu sesji.
- Odbiór jest częściowy. Dla próby PCE brak porównywalnych zamkniętych reakcji i zweryfikowanej kalibracji automatycznej. Karty BEA i EBC skorzystały z ilustracji kategorii. BLS oraz kalendarz wyników EODHD zwróciły HTTP 403. Dowody lokalne przed i po są w `.venv/clarity-v5/recovery-*`.

## NEWS_INTELLIGENCE_FINAL_OPTIMIZATION · 22 grudnia 2026

- Punkt wyjścia `b07e75e`, gałąź `develop` z wcześniejszymi zmianami lokalnymi. Chromium odtworzył pojedynczy zakwalifikowany artykuł w widoku demonstracyjnym. Serwer wyświetlał oceny słowne, wymagał zakończenia analizy modelu oraz powiązania z pozycją. W konfiguracji lokalnej `NEWS_INTERVAL_MINUTES=0` blokowało okresowe pobieranie.
- Wprowadzono oddzielne wskaźniki 1–100 dla znaczenia zdarzenia i jego istotności dla portfela. Feed dopuszcza udokumentowane zdarzenia ogólnorynkowe bez portfela i przedstawia ograniczenia źródeł. Najnowsze doniesienia Marketaux oraz wznawialne uzupełnianie archiwum mają osobne przebiegi. Zmienione daty pobrania i okładki nie tworzą nowych rewizji analizy.
- Oficjalny BEA potwierdził PCE i trzeci szacunek PKB na 23 grudnia 2026 o 13:30 UTC. Oficjalny kalendarz EBC zawiera daty konferencji, a harmonogram Fed zachowuje status wstępny FOMC. ICS, miesięczna lista HTML i kalendarz CPI BLS zwróciły HTTP 403. Publiczne API BLS zwróciło obserwacje, bez terminów kolejnych publikacji.
- Chromium na szerokościach 390 i 1440 px użył tymczasowych pozycji z rzeczywistymi cenami. Ta sama wiadomość NVIDIA uzyskała 75/100 niezależnie od proporcji. Przeliczenie zmieniło istotność portfelową z 34/100 na 58/100. Clarity AI pobrała te same wyniki, rewizję i migawkę. Przeglądarka załadowała obraz źródłowy i wyświetliła zatwierdzoną ilustrację po wymuszonym błędzie ładowania.
- Jawny scenariusz poziomu B wykorzystał 249 wspólnych obserwacji i pięć sesji. Scenariusz automatyczny zwrócił poziom C z powodem `empirical_scenario_not_validated`. Publiczne próby Qwen przekroczyły 50 zdarzeń, jednak zdecydowana większość poprawnych technicznie odpowiedzi była częściowa. Dwa nowe warianty promptu obniżyły jakość na pięciu identycznych zestawach dowodów. Zachowano wariant dotychczasowy.
- Z katalogu repozytorium ustaw `$env:NEWS_INTERVAL_MINUTES='180'` i `$env:CLARITY_MARKETAUX_DAY_LIMIT='24'`, następnie uruchom `.\.venv\Scripts\python.exe live_doctor.py`. Aplikacja używa SQLite ze schematem 3 i skonfigurowanego `qwen3:8b`. Szczegóły odbioru są w [lokalnym rejestrze News Intelligence](LOCAL_RECOVERY_NEWS_REGISTER.md).

## CLARITY_AI_FINAL_INTELLIGENCE_INTEGRATION

- The previous app on port 8000 reproduced three cases in [the public intelligence baseline](LOCAL_RECOVERY_INTELLIGENCE_BASELINE.json). The probe passed Polish accents through PowerShell's ASCII pipe, so the baseline prompt spelling differs from the exact Chromium retest. The comprehensive request reached Qwen in 36.1 seconds and returned annual fundamentals. Its synthesis omitted history and standalone scenario analysis. The scenario tool was absent and the three-year question returned only a spot quote.
- [First complete representative run](LOCAL_RECOVERY_INTELLIGENCE_ACCEPTANCE.json) exercised all 17 exact UTF-8 prompts. Chromium displayed the NVIDIA quote, matched SEC NVIDIA/AMD comparisons, a qualified annual earnings multiple, EODHD/benchmark history and local-model interpretation. Review found wrong multi-year claims, a scenario frequency passed off as a forward probability in earlier attempts, an unsupported causal attribution in the decline answer, and JPM/Bitcoin fallbacks. Caterpillar's name had routed to education. The working tree adds safeguards and a smaller evidence-led brief for these paths.
- On resumption, port 8000 and Ollama needed startup. The launcher verified the SQLite backup and served the existing frontend fingerprint. The first Ollama process listened with an empty model catalog. Restarting only that recovery process with the existing models directory set for the process restored `qwen3:8b` and its original digest. No models were downloaded or credentials changed.
- Current restart is through `.\.venv\Scripts\python.exe live_doctor.py` from repository root. Stop this launcher with Ctrl+C or its documented `.venv/stop-request` marker. Ollama uses the pre-existing `C:\Users\miche\.ollama\models` with `OLLAMA_HOST=127.0.0.1:11434`. EODHD's configured history response limits NVDA to roughly one year, and a 2024-only call returned a one-year entitlement warning. An authorized Twelve Data probe for NVIDIA's Nasdaq Global Select listing returned 753 daily USD observations from 2023-12-19 through 2026-12-18. The fallback now verifies currency, interval, listing and date coverage before choosing the full alternate series. The operator-approved historical reaction archive had zero outcomes. The strict denominator remains 19.
- Latest primary acceptance is in [the final owner browser and HTTP receipts](LOCAL_RECOVERY_INTELLIGENCE_ACCEPTED_PATHS.json). Chromium at 390 px rendered the exact NVIDIA prompt without page errors in 9.39 seconds. The response used 750 adjusted closes, the matched SPY sample, annual SEC results and the single AMD reference, a dated conditional annual earnings multiple, the available issuer headline, and a 12-month historical bootstrap. Qwen selected the grounded business and valuation mechanisms and generated the conditional risk statement. Server-rendered periods and figures preserve source identity. The follow-up resolved only NVDA and the explicit hypothetical reverse DCF reconstructed its supplied enterprise value with a negligible residual.
- Current backend regression suite passed 771/771, Node passed 30/30, TypeScript and the production build passed. Port 8000 is healthy and serves the matching fingerprint `b07e75e1e98e/35eed2f074f2`. Ollama uses the original Qwen3 digest with an 8192-token context. To repeat the primary and comparison with new receipt files, run `.\.venv\Scripts\python.exe tests/local_intelligence_acceptance.py LOCAL_RECOVERY_INTELLIGENCE_RECHECK.json nvidia followup reverse_dcf --browser --compare-report LOCAL_RECOVERY_INTELLIGENCE_RECHECK_ARMS.json`.
- The [final same-evidence experiment](LOCAL_RECOVERY_INTELLIGENCE_EVIDENCE_ARMS.json) ran three comparable arms. The constrained production answer completed in 4.74 seconds in the warmed in-process route. The simplified and methodology/example arms completed generation in 21.69 and 14.80 seconds respectively, with unsupported claims flagged in both outputs. Independent professional review remains outstanding.
- Resume open work from the [19-requirement register](CLARITY_AI_COMPLETION_REGISTER.md). The last observed representative gaps include occasional partial fundamental analysis on Caterpillar, no benchmark-matched outcome series for historical inflation reactions, no verified market value/share basis for comprehensive current and historical peer multiples, and no fully validated whole-answer synthesis in oversized multi-stage cases. Confirm required provider coverage and obtain historical research review under the existing archive protocol when evidence is available. The acceptance status remains **PROGRAMMING_INCOMPLETE / LOCAL_RUNTIME_NOT_ACCEPTED**.

## CLARITY_LOCAL_RECOVERY_PHASE_II

- Owner app started through `.\live.ps1 -Mode Start`. Latest process serves port 8000, backend health is OK, and frontend `b07e75e1e98e/35eed2f074f2` matches `dist/version.json`. The launcher verified the SQLite backup and schema 3. Use `.\live.ps1 -Mode Stop` before restarting this instance.
- Reproduced the reported owner failures in `LOCAL_RECOVERY_OWNERBEFORE.json`. Weekly news, ECB decision, exact ECB press conference and portfolio event use bounded Qwen selections tied to event IDs, verified retrieved passages and conditional mechanisms. Direct prompt synthesis remains the general company-analysis path. AMD resolves to its exact SEC listing, shares SEC SIC 3674 with NVDA, and uses the existing matched-period peer engine. Qwen's peer selections are limited to verified common metrics. Separately identified NVIDIA cash after productive-asset purchases is available from the same SEC fiscal period and filing.
- Read [Phase II outcome](LOCAL_RECOVERY_PHASE_II.md), the [owner acceptance evidence](LOCAL_RECOVERY_OWNERPHASE2CLOSURE.json), the [final valuation retest](LOCAL_RECOVERY_OWNERPHASE2VALUATION.json), the [News browser evidence](LOCAL_RECOVERY_NEWS_BROWSER.json), and both completion registers. Chromium verified an assessed source image, controlled broken-image fallback, original sources, empty holdings and conditional Monte Carlo on the owner backend. Tests use temporary browser holdings. Qwen is `qwen3:8b`, digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`, on the RTX 3070 with an 8192-token context.
- BLS official endpoint returned HTTP 403 with HTML; last verified schedules, when present, are retained with stale status. FOMC succeeded. Split-safe current/forward sector valuation multiples, expanded provider and event coverage, independent quality evaluation, and broader AI and news requirements remain open. Strict totals are 8/19 previously evidenced Clarity AI requirements and 6/12 Phase II News Intelligence requirements. **PROGRAMMING_INCOMPLETE / LOCAL_RUNTIME_NOT_ACCEPTED**.
- Reproduce with `.\.venv\Scripts\python.exe tests/local_recovery_probe.py ownerphase2closure 0 3 4 5 6 9 10 1 2 7 8` and `.\.venv\Scripts\python.exe tests/local_news_browser_acceptance.py`. Set `CLARITY_ACCEPTANCE_CHROME` to the installed Chromium path when Playwright cannot resolve its own browser executable. The broad regression command is `$env:PYTHONPATH='backend'; $env:PYTHON_DOTENV_DISABLED='1'; .\.venv\Scripts\python.exe -m pytest -q backend`. Run `npm.cmd run check`, `npm.cmd test`, `npm.cmd run build`, and verify the served fingerprint after code changes. Use a fresh report suffix to retain existing evidence.

## CLARITY_LOCAL_FINAL_RECOVERY

- Baseline `b07e75e1e98e`, clean develop at entry, port 8000 healthy, served build `b07e75e1e98e/75f2061a5c2c`. See `LOCAL_RECOVERY_BEFORE.json` for route and inference receipts and `LOCAL_RECOVERY_NEWS_REGISTER.md` for frozen news criteria. AI keeps the existing 19 requirement IDs.
- Actual configured Ollama Qwen3 8B ran entirely on RTX 3070 at 8192 context. The first NVIDIA reply reached normal synthesis termination, then failed numerical/period validation and fell back. P/E and sector-rate questions generated without holdings. Current demo news ranked three NVDA name matches at 40/100 with no current analysis row. BLS/FOMC calendar unavailable or stale. No production data migration.
- Next reproductions use the same local routes on port 8017 with isolated SQLite and provider/Ollama configuration. Initial driver `.venv/local_recovery_probe.py before 0 1 2` preserves redacted receipts. Independent quality and all outstanding AI and news cases remain open.
- Confirmed root causes and fixes: Windows Python certificate roots caused TLS failures to external data providers; `backend/transport.py` now uses the verified Windows system trust while retaining certificate validation. Successful model generations were incorrectly discarded when Markdown list labels resembled numerical claims; `backend/chat_guard.py` now removes list markers before claim scanning. Added source-backed company fact projection, removed redundant quote dispatch, safe deletion of unsupported prose and a block on unverified purchase conclusions. Reproduced three demo NVDA name matches with 40/100 linked capital and no analyses; primary feed now suppresses unassessed candidates, queues legacy archive rows, retires expired jobs and presents an explainable qualitative mechanism when evidence supports the event category. Calendar refresh runs independently of news-poll opt-in, but BLS remains blocked with HTTP 403. Fed, ECB, SEC, Marketaux, EODHD and Twelve Data responded successfully after TLS repair; FRED returned HTTP 400.
- Verification: 752 backend tests PASS before the final fact projection/calendar-answer edits; Chromium chat suite passed six 320/390/430/1440 viewport paths including the recorded NVIDIA and calendar flows, TypeScript, build and diff whitespace check passed. A post-repair real Qwen3 8B NVDA response has `unverified_interpretation` and `completed_synthesis`; the current latest session is capturing ten real route cases, demo news and browser screenshots/text. Last check had only the first route recorded, so final suite evidence is pending. Actual full NVIDIA synthesis was still `partial_synthesis` in the previous all-case run because its combined evidence exceeded the model context. No independent professional evaluation. Before backup `live.ps1 -Mode Backup` completed successfully at `.clarity-backups/f2959f10a8b4-manual-20261220203615-f694653f.sqlite3`. Owner database remains unmodified by acceptance runs.
- Exact continuation: inspect `LOCAL_RECOVERY_LATEST.json`, poll process session 94257, rerun `$env:PYTHONPATH='backend'; $env:PYTHON_DOTENV_DISABLED='1'; .\.venv\Scripts\python.exe -m pytest -q backend`, run `npm.cmd run check`, `npm.cmd test`, `npm.cmd run build`, then rerun the ten-case real probe and verify port 8000 serves its rebuilt `dist` version. Keep primary news feed empty until real materiality assessment. Strict AI 8/19 remains checkpoint count, and News register is in `LOCAL_RECOVERY_NEWS_REGISTER.md`.

**Aktualny punkt wznowienia (18 grudnia):** [IMPLEMENTATION_PROGRESS.md](IMPLEMENTATION_PROGRESS.md) i [FUNCTIONALITY_MATRIX.md](FUNCTIONALITY_MATRIX.md). Poniższe wpisy są historyczne, w szczególności opisy startu Live USD i logowania nie dotyczą zaakceptowanego DemoApp.

**[Clarity 1.0](CLARITY_1_0_READINESS.md)** · [Odbiór Windows i iPhone](OWNER_ACTIONS.md) · [Windows bez Dockera](docs/live-setup.md) · [Kontrakt API](API_CONTRACTS.md) · [Raport odbioru](FINAL_IMPLEMENTATION_REPORT.md)

Uruchom `.\live.ps1` i otwórz [prywatny portfel USD](http://127.0.0.1:8000/#live). Tryb demonstracyjny na stronie startowej zachowuje dotychczasowe dane. Oba tryby używają osobnych ksiąg.

## Analiza i rozmowa z portfelem

Backend 141410e i kolejne zmiany interfejsu opisano w [instrukcji odbioru](docs/PORTFOLIO_INSIGHTS.md). Wyniki 185 testów Python i 22 Node dotyczą środowiska kontrolowanego. Pozostaje odbiór lokalnego modelu, dostawców oraz urządzeń właściciela. Zakres otwarty opisuje raport produktu.

## Nowy interfejs USD

Zacznij od [raportu produktu](docs/FINAL_PRODUCT_STATUS.md). Główny adres otwiera logowanie. Test syntetyczny jest dostępny przez #home. Sprawdź najnowszy przebieg Actions na develop oraz pliki Clarity-QA. Poprzednie liczby i opisy poniżej dotyczą wcześniejszych wersji.

## Stan integracji USD

Działa osobna ścieżka portfela, cen, analiz i powiadomień. Lokalnie przeszło 147 testów Pythona, 20 JavaScript oraz Chromium i WebKit na czterech szerokościach. Sprawdzono SQLite, PostgreSQL, brak danych i limity. Testy ścieżki USD korzystały z kontrolowanych odpowiedzi dostawców. Otwarte są weryfikacja rzeczywistych usług, historyczna walidacja modeli i odbiór powiadomień na fizycznym urządzeniu.

## Wcześniejsze etapy demonstracyjne

**Prywatne demo do integracji i odbioru.** Gałąź develop. Bez połączenia z main, publikacji aplikacji i zakupów. Nie potwierdzono pełnego kryterium Integration Ready dla wszystkich wymagań. Gotowość poszczególnych funkcji poniżej.

| Zakres | Stan i granica |
|---|---|
| 1–5 audyt i architektura | [Raport](docs/roadmap.md) oraz [pełna lista zmienionych plików](https://github.com/michelducal-beep/clarity/compare/9b628a1...develop) |
| 6–7, 10 rejestr, graf i ETF | Działają identyfikatory, własne aktywa badawcze, datowane relacje, profile, import i ekspozycje. Rozwinięcie funduszy obejmuje do ośmiu warstw z wykrywaniem cykli. SPY sprawdzono na rzeczywistym pliku, VWCE wymaga dostarczenia składu. [Formaty](docs/knowledge.md) |
| 8–9, 16–17 ryzyko, dywersyfikacja i symulatory | Działają obliczenia offline i API, porównania, wrażliwość i symulacje przepływów. [Metoda](docs/quant.md). Wyniki syntetyczne bez kalibracji rynkowej |
| 11–13 wiadomości, AI i wpływ | Pobieranie, harmonogram, reguły, cytaty i powiązania z portfelem. Testy AI z atrapami. Wymagany rzeczywisty model i próba jakości. [Ograniczenia](docs/news.md) |
| 14–15 zdarzenia i Research Lab | [Import, analogie i badanie kroczące](docs/research.md). Brak niezależnej walidacji na licencjonowanej historii. Przy braku podstaw nie określamy prawdopodobieństwa kierunku |
| 18 portfele | Wiele ksiąg, gotówka, dywidendy, prowizje, waluty, TWR, MWR, CSV i ręczne kopie. [Metoda](docs/portfolio.md). Transakcje SEC i USR, datowane wyceny ręczne, wagi całego portfela w analizie składów i imporcie PLN |
| 19 powiadomienia | Wewnętrzne alerty i preferencje działają lokalnie. Web Push obejmuje adapter connectPush w src/services.js i odbiór w service workerze. Brak usługi nadawczej i subskrypcji na fizycznym telefonie |
| 20, 24 PWA | Offline i sześć konfiguracji Playwright. [Odbiór iOS](docs/frontend.md) i ręczna ocena dostępności pozostają otwarte |
| 21–23 integracje i instalacja | Centrum dla 12 usług, test zbiorczy, kalkulator kosztu, wspólne skrypty dla powłoki i PowerShell. Windows i macOS nie były uruchamiane natywnie. [Start i diagnostyka](docs/setup.md) |
| 25–29 baza, bezpieczeństwo i CI | Migracje v2, rewizje, retencja, kopie, testy, artefakty i pomiary. Jednoosobowy dostęp, brak izolacji kont. Automatyczna kontrola jasności 50 pól na 20 ekranach, odbiór iOS pozostaje ręczny |
| 30–33 przekazanie | [Zadania właściciela](FINAL_INTEGRATION_CHECKLIST.md), [instrukcja](README.md), [API](backend/README.md), [pomiary i licencje](docs/roadmap.md) |

## Historia i wznowienie

1. b8479c6 ograniczył dostęp i wielkość żądań. 1304e09 połączył główne moduły i instalację. [CI](https://github.com/michelducal-beep/clarity/actions/runs/49310189867).
2. 1ee3851 dodał interfejsy grafu, ETF, alerty i rozszerzony CI. Po błędzie WebKit, 33e070b poprawił nawigację. [Zielona kontrola z odtworzeniem PostgreSQL](https://github.com/michelducal-beep/clarity/actions/runs/49312501104).
3. d2f8673 dodaje kontrast formularzy, kontrolę stylów i testy dwóch kolejnych usług. Dalsze rozszerzenie analizy ETF obsługuje cykle i niepełne składy zagnieżdżone. Lokalnie 78 testów Python, 18 Node, TypeScript, wybrane reguły Ruff i build. [Sprawdź przebieg dla bieżącego SHA](https://github.com/michelducal-beep/clarity/actions/workflows/checks.yml?query=branch%3Adevelop). Artefakty Clarity-PWA i Clarity-QA mają retencję 14 dni.
4. Wznów od `git status -sb`, `git log -5 --oneline` i `python setup_demo.py doctor`. Przy nowej instalacji najpierw użyj setup. Powtórz procedurę z raportu na osobnej bazie. Sprawdź najpierw integracje bez kluczy, potem dostępne źródła prywatne. Nie oznaczaj danych jako zweryfikowane bez potwierdzenia pochodzenia i czasu dostępności.
5. Po 761c428 połączono rejestr z księgą i dodano regresję wizualną. Sprawdź import własnego zbioru PLN i zweryfikuj wzorzec na iPhonie. Wbudowane modele demo nie mają historii własnych instrumentów. Odbiór lokalnego modelu i walidacja wyników wymagają docelowych danych.

## Kontynuacja po 2a8eb2f

Dołączono identyfikator kompilacji PWA, kontrolę zgodności z serwerem i diagnostykę w Compose. Analiza Ollama używa daty publikacji i klucza cache uwzględniającego kontekst. Testy korzystają z lokalnych odpowiedzi kontrolnych. Pozostaje odbiór modelu i integracji właściciela według checklisty. Wersję porównaj w ⓘ z SHA przebiegu Actions. Wcześniejsze artefakty nie aktualizują się automatycznie.

## Przebudowa interfejsu po 44ed4fc

[Widoki przed i po, sposób działania i ograniczenia](docs/DESIGN.md). Dodano pięć pozycji nawigacji, wizualizacje portfela i ryzyka, profile, kwoty USD, analizę dopłat, jakościowe scenariusze i wskaźnik stresu. Zachowano wcześniejsze prywatne trasy Intelligence. Stan testów po zmianie obejmuje 78 przypadków Python, 20 Node oraz 8 konfiguracji przeglądarkowych. Aktualny przebieg na develop sprawdź w Actions. Dane z rynku, model lokalny i iOS nadal wymagają osobnego odbioru.

## Silnik USD po d39bca8

Pierwszy etap obejmuje osobny rejestr i księgę /live, pobieranie notowań, szeregi USD, profile, analizę zdarzeń i zgodę na AI. 115 testów pytest przeszło lokalnie z kontrolowanymi odpowiedziami. Nie potwierdzono sesji dostawców na komputerze właściciela. Instrukcja Windows bez Dockera w docs/live-setup.md. Widok rynkowy i testy E2E dodano w kolejnym etapie.

## Clarity 1.0 · 15 grudnia 2026

AUTOMATED TESTS PASSED · rozszerzenia ryzyka, reżimu, symulacji i splitów. 136 przypadków Python i 20 Node. Próby kontrolowane.

AUTOMATED TESTS PASSED · FRED, wersjonowane migawki, import 10 i 60 sesji, reakcje oraz eksperymenty. 138 testów Python.

AUTOMATED TESTS PASSED · podpis VAPID, rejestracja i usuwanie subskrypcji na odpowiedź 410, rezerwacja kosztów Claude. 140 Python i 20 Node. Fizyczne doręczenie oraz rzeczywista faktura wymagają odbioru.

AUTOMATED TESTS PASSED · 142 testy Python. Odtworzenie do nowej bazy SQLite, retencja siedmiu kopii automatycznych, wznowienie procesów UTC i benchmarki. Natywne uruchomienie PowerShell pozostaje do sprawdzenia.

AUTOMATED TESTS PASSED · 145 Python. Pełne okno CoinGecko przy zmianie daty, wyszukiwanie SEC poza pierwszymi 100 spółkami, porównania SPY, BTC i ETH, pamięć obliczeń oraz kontekst zdarzenia.

AUTOMATED TESTS PASSED · 146 Python, 20 Node. Trwała pamięć odpowiedzi Claude, kontrola nieuzasadnionej pewności, opis koncentracji i ograniczeń w widoku USD.

AUTOMATED TESTS PASSED · 147 Python. Historia zmian oznaczeń, kolizje giełdowe i nieaktywne notowania. Zmiany wymagają potwierdzonego identyfikatora oraz źródła.

END-TO-END VERIFIED w środowisku testowym · [CI kodu 08a09e3](https://github.com/michelducal-beep/clarity/actions/runs/49532330411) zaliczone. [Macierz bieżącego odbioru](CLARITY_1_0_READINESS.md) ma pierwszeństwo przed opisami historycznymi.

Live USD otwiera się domyślnie. Dodano prywatne połączenie API v1 i korekty z kontrolą zależnych operacji. Lokalnie 149 Python i 20 JS, build poprawny.

Historia dzienna USD i import zdarzeń EODHD do weryfikacji. 152 testy Python i 20 JS, build poprawny. Dane dostawców testowane na kontrolowanych odpowiedziach.

Dodano analizę ekspozycji, obrotu i stabilności, diagnostykę integracji i trwałe ponowienia push. Lokalnie 154 Python i 21 JS. Powtórka E2E po usunięciu podwójnego potwierdzenia w teście.

Dziennik rewizji, historyczne FX, stronicowanie operacji, powrót online i atomowy zapis alertu oraz kolejki. Lokalnie 156 testów Python, 21 JS, TypeScript, build i Ruff przeszły. Na poprzedniej rewizji 45313ca pełne CI zakończone sukcesem.

[Checkpoint 0af09cb](ENGINEERING_COMPLETION_REPORT.md) · 156 Python, 21 JS, 16 kombinacji E2E, CI i Vercel READY. Odbiór całości BLOCKED.

Wznowienie po b479004 · automatyczne obserwacje dla Wpływu i presja spadkowa w Ryzyku. 159 Python, 21 JS. Dane rzeczywiste wymagają osobnego odbioru.

Wydzielenia i pełna wymiana bezgotówkowa, wykres zweryfikowanych reakcji. 161 Python i 21 JS. Wydzielenie i anulowanie przetestowane w Chromium i WebKit z SQLite i PostgreSQL.

Centrum wiedzy, limity pojedynczego przebiegu, datowane karty, 16 serii FRED i rejestr walidacji. 165 Python, 21 JS. Brak danych produkcyjnych w testach.

174 testy Python, 21 JS. Próba restartu po zapisie karty bez duplikatów. Dodano presję wieloźródłową, kontrolę jednostek odpowiedzi i polecenia odbioru Windows. Natywny PowerShell niezweryfikowany.

Badanie zdarzeń w archiwum, estymacja OLS, CAR, AAR, CAAR i bootstrap blokowy. Lokalnie 175 testów Python, 21 JS. Bez deklaracji skuteczności rynkowej.

Wersjonowane ustalenia z niepokrywających się zweryfikowanych obserwacji, wycofanie po spadku pokrycia i filtr czasu w kontekście. 176 Python, 21 JS. Poprawiono niejednoznaczny selektor testu formularza.

Cykliczne zasilanie katalogu z pauzą i wspólnym limitem. 177 Python, 21 JS. Raport i dalszy zakres w ENGINEERING_COMPLETION_REPORT.md. Odbiór rzeczywistych danych i urządzenia pozostaje otwarty.

Windows · a29bc90. Na windows-latest przeszły npm ci, TypeScript, build oraz testy Node. Oba moduły pomocnicze mają unikalne nazwy, a test kontroluje ścieżki z indeksu Git. Poprawiono też wyszukiwanie kart według daty. Test obejmuje 1950 syntetycznych wersji 130 kart w 15 latach i wyklucza nazwy zastąpione oraz przyszłe. Lokalnie 178 testów Python i 22 Node.

