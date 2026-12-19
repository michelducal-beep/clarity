# Clarity AI · raport z 18 grudnia 2026

**PARTIAL.** Wdrożenie kodu na develop i testy lokalne zakończone. Brakuje odbioru z Ollamą, rzeczywistymi danymi i niezależnym recenzentem.

Repozytorium michelducal-beep/clarity. Baza 23b148291f39916cdc46833d4c7951e3d6dfb1fb. [Commit bc768512b7c1496d2fce1b401ee1656d940b9514](https://github.com/michelducal-beep/clarity/commit/bc768512b7c1496d2fce1b401ee1656d940b9514). Odczyt wszystkich 16 plików po aktualizacji potwierdził zgodność z lokalnie testowanymi plikami. Bez zmiany main i bez scalenia.

## Od pytania do odpowiedzi

Audyt wykazał ryzyko pomylenia pustego portfela widocznego w przeglądarce z prywatną księgą, ciche przycinanie listy pozycji, zależność doboru narzędzi od modelu oraz luki w odrzucaniu niepopartych twierdzeń. Kontrolowana próba wykazała 48 przepuszczonych błędnych odpowiedzi.

1. DemoApp przekazuje widoczne jednostki, rewizję, kontekst wybranego aktywa lub próby, do czterech wcześniejszych pytań i ograniczony fragment poprzedniej tezy. Historia nie jest źródłem faktów. Pusty portfel pozostaje pusty. Brak pola umożliwia użycie księgi. Ponad 50 pozycji powoduje błąd walidacji. Niepełna wycena ogranicza analizę wag.
2. FastAPI sprawdza rewizję i instrumenty. Router łączy intencje i planuje obowiązkowe wywołania. Model może uzupełnić luki w granicach uprawnień. Limit wynosi 12 wywołań, do 5 instrumentów na wywołanie i 4 równoległych operacji. Analiza wydarzeń zależy od wiadomości.
3. Rejestr obejmuje quotes, history, fundamentals, portfolio_risk, macro, news, asset_intelligence, relationships, benchmark, lookthrough, research, event_research, optimization, future, stress, research_validation i investment_simulation. Dostęp zależy od pokrycia danych. Benchmark rynkowy używa SPY. Minimalizacja wariancji pomija koszty i indywidualne ograniczenia. DCF i DDM wymagają jawnych danych scenariusza.
4. Warstwa dowodów redukuje kontekst, wiąże pary korelacji z aktywami i kontroluje zgodność koncentracji z wagami. Lokalne wyszukiwanie leksykalne wybiera do trzech z 18 not metodycznych i jeden z 18 syntetycznych przykładów. Zachowano dotychczasowe materiały FinRobot. Biblioteka nie dostarcza bieżących notowań.
5. Lokalny adapter Ollamy ma okno 8192 tokenów, szacowany budżet wejścia, profile generowania, blokadę współbieżności i najwyżej jedno ponowienie na wywołanie. Kontrola liczb, okresu, jednostek, źródeł i urwania może odrzucić tekst. Backend dołącza dowody i sygnalizuje ograniczenia. Walidacja heurystyczna może odrzucić poprawną parafrazę lub przeoczyć błąd znaczenia. Interpretacja modelu pozostaje niezweryfikowana. Diagnostyka obejmuje intencje, narzędzia, pokrycie, czas, walidację i dostępne parametry inferencji.

## Zmienione pliki

Nowe moduły wykonawcze to chat_router, chat_evidence, chat_library i chat_guard.

- backend/live.py
- backend/portfolio_chat.py
- backend/providers.py
- backend/chat_evidence.py
- backend/chat_guard.py
- backend/chat_router.py
- backend/chat_library.py
- backend/tests/test_chat_guard.py
- backend/tests/test_chat_router.py
- backend/tests/test_chat_library.py
- backend/tests/test_chat_portfolio.py
- backend/tests/test_chat_pipeline.py
- backend/tests/test_ollama_limits.py
- src/app.tsx
- tests/chat_benchmark.py
- tests/chat_browser.py

## Dowody i kryteria odbioru

| Kryterium | Stan | Dowód i granica |
|---|---|---|
| Wywoływanie narzędzi | PARTIAL | Testy planu, wykonawcy i kolejności. Brak odbioru wszystkich integracji na żywo. |
| Rzeczywiste dane w modelu | BLOCKED | Brak lokalnej Ollamy i portfela właściciela. |
| Rozpoznanie analizy | PASS | Testy routera i wymaganych wywołań w 126 próbach. |
| Kontrola kontekstu | PASS | Testy pakowania i limitów. Estymacja tokenów wymaga potwierdzenia na Qwenie. |
| Obliczenia deterministyczne | PASS | Testy koncentracji, korelacji, zmienności i DDM. |
| Baza wiedzy | PASS | Testy doboru i izolacji not. |
| Dynamiczne przykłady | PASS | Testy wyszukiwania i limitu przykładów. |
| Weryfikacja liczb i źródeł | PARTIAL | Testy negatywne i kontrola zbioru źródeł. Brak niezależnego audytu treści źródeł. |
| Braki danych | PASS | Testy pustego portfela, brakujących cen i awarii. |
| Urwanie | PARTIAL | Symulowane odpowiedzi i limity. Brak rzeczywistej generacji. |
| Regresja | PARTIAL | 198 testów backendu przed zmianą, 279 po zmianie, 3 ostrzeżenia. Node 24/24. TypeScript i build poprawne. Osobny problem historycznego testu PWA. |
| Porównanie | PARTIAL | Identyczny zestaw kontrolny przed i po. Jakość modelu NOT TESTED. |
| Kompatybilność | PARTIAL | Integracja HTTP i przeglądarki. Windows z GPU właściciela NOT TESTED. |
| Zachowanie UI | PASS | Identyczny wynikowy CSS, bez zmian JSX, nawigacji, domyślnego startu i logowania. Test pięciu zakładek oraz pytania z sekcji 25 przez FastAPI w Chromium i WebKit przy 320, 390, 430 i 1440 px. Odłączone źródła i podstawiony model. Bez pełnego porównania pikseli. |

## Pomiary kontrolne

Porównano moduł portfolio_chat.py z bazowego commitu i wersję zmienioną w tym samym środowisku testowym. Pozostałe importy mogą być wspólne. Szczegóły, sumy SHA-256, liczności i niezaliczone identyfikatory zawiera CHAT_BENCHMARK.json.

| Pomiar | Przed | Po |
|---|---:|---:|
| Zaliczone przypadki | 78/126 | 126/126 |
| Niezaliczone próby odrzucenia błędnej treści | 48 | 0 |
| Mediana czasu obsługi bez sieci i modelu | 2,93 ms | 4,11 ms |
| Szczyt RSS procesu Python w bajtach | 149 479 424 | 149 757 952 |

Koszt obsługi wzrósł w tym przebiegu. Bez wielu niezależnych serii nie można ocenić istotności różnicy. RSS obejmuje importy i testy. VRAM, RAM Ollamy, czas pierwszego tokenu, przepustowość GPU i czas pełnego raportu pozostają niezmierzone.

21 szablonów × 6 wariantów. Każdy odtwarzano dwukrotnie, porównując wyniki i skrót odpowiedzi. Każdy przypadek wymaga właściwego zakresu aktywów, wymaganych narzędzi i źródeł z dozwolonego zbioru. Dodatkowe kryteria w funkcji replay obejmują odpowiednio roczną zmienność, HHI, DDM, tryb awaryjny, obecność odpowiedzi lub odrzucenie konkretnej błędnej treści. Poprawa dotyczyła awarii API, prognoz, wstrzykniętych instrukcji, braków, okresów, nieaktualnych danych, urwania i jednostek. Pozostałe grupy przeszły w obu wersjach. Po zmianie 66 wyników miało status partial_data, a 60 unverified_interpretation. Samo odrzucenie tekstu nie potwierdza użytecznej analizy.

To zestaw regresyjny użyty podczas rozwoju. Nie jest niezależnym egzaminem. Brak oceny 85/100. Do odbioru należy użyć nowych pytań i zamrożonych danych, porównując w ciemno odpowiedzi obu wersji. Niezależny recenzent dla każdego przypadku przyznaje do 30 pkt za fakty i obliczenia, 25 za mechanizm gospodarczy, kontrargument i warunki obalenia tezy, 20 za adekwatne narzędzia, 15 za kompletność i 10 za źródła i ograniczenia. Zero w danej kategorii przy braku dowodów, połowa za częściowe pokrycie, pełna wartość za spełnienie całości. Zmyślenie danych lub źródeł, pomyłka portfela, jednostki, istotnego rachunku, nieoznaczone urwanie lub podanie scenariusza jako faktu dyskwalifikuje przypadek.

## Odbiór lokalny na Windows

W istniejącej instalacji, w katalogu repozytorium z czystym drzewem roboczym, uruchom w PowerShell poniższe polecenia. Jeśli gałąź zawiera już nowsze zmiany, wyniki dotyczą nowszej wersji. Sprawdź identyfikator przed pomiarem.

~~~powershell
git switch develop
git pull --ff-only origin develop
git rev-parse HEAD
Invoke-RestMethod http://127.0.0.1:11434/api/tags
ollama list
.\live.ps1
~~~

Tutaj port 11434 odrzucił połączenie i brakowało programu ollama. Lokalnie uruchom zainstalowaną Ollamę, jeśli nie odpowiada. Sprawdź, czy OLLAMA_MODEL w konfiguracji wskazuje istniejący tag Qwen3 8B. Nie instaluj innego modelu. Otwórz http://127.0.0.1:8000/#ai na tym samym komputerze. Sprawdź pozycje i ilości w Portfelu, następnie wklej do Clarity AI pytanie poniżej.

„Przeprowadź kompleksową analizę mojego aktualnego portfela. Oceń ryzyko, dywersyfikację, koncentrację, korelacje i fundamenty poszczególnych aktywów. Uwzględnij aktualne wiadomości oraz sytuację makroekonomiczną. Wskaż możliwości optymalizacji portfela. Wykorzystaj dostępne narzędzia analityczne, przedstaw konkretne dane liczbowe, źródła oraz uzasadnienie ekonomiczne swoich wniosków. Jeżeli brakuje danych, wyraźnie to zaznacz.”

W drugim oknie podczas generowania uruchom poniższe polecenia.

~~~powershell
ollama ps
Get-Process *ollama*,python* | Select-Object ProcessName,WorkingSet64
nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv -l 1
~~~

Zakończ próbkowanie Ctrl+C. Zapisz stan spoczynkowy, maksimum i różnicę. Powtórz próbę po rozgrzaniu trzykrotnie w nowych rozmowach. W narzędziach deweloperskich sprawdź żądanie /live/chat, visible_positions, diagnostics.tools, coverage, validation, elapsed_ms i inference. Porównaj ceny, daty, okresy, wagi, sumę kwadratów wag i pary korelacji z panelem i źródłami. Sprawdź, czy cytowane wiadomości istnieją, a optymalizacja ujawnia założenia. Brak danych musi być widoczny. Sprawdź zakończenie odpowiedzi oraz dopytanie o najważniejszy czynnik ryzyka. Awaria dostawcy nie może skutkować podaniem fikcyjnej wartości. Zachowaj dane i logi lokalnie.

Do powtórzenia testów w środowisku z zależnościami projektu i przeglądarkami Playwright użyj poniższych poleceń w osobnym terminalu. Plik baseline_chat.py generuj tylko w czystej kopii testowej.

~~~powershell
npm run check
npm run build
npm test
$env:PYTHON_DOTENV_DISABLED="1"
Push-Location backend
python -m pytest -q
Pop-Location
python tests/chat_browser.py
git show 23b148291f39916cdc46833d4c7951e3d6dfb1fb:backend/portfolio_chat.py | Set-Content -Encoding utf8 baseline_chat.py
python tests/chat_benchmark.py --baseline
python tests/chat_benchmark.py
~~~

## GitHub Actions

[Przebieg 50248430566](https://github.com/michelducal-beep/clarity/actions/runs/50248430566). Windows PASS dla npm ci, kontroli typów, budowy i testów Node. Linux FAIL w kroku PWA and private API. tests/browser.py w wierszu 42 czeka 6000 ms na „Portfel prywatny ›”. Ten sam błąd występował w [przebiegu bazowym](https://github.com/michelducal-beep/clarity/actions/runs/50152636090). Dalsze kroki starego scenariusza nie zostały potwierdzone. Nie usunięto testu ani nie przywrócono ekranu logowania. Osobny tests/chat_browser.py obejmuje aktualną ścieżkę czatu. Pozostaje przeniesienie pełnego pokrycia historycznych testów PWA i prywatnego API na zatwierdzony przepływ.

## 2026-12-19 — V5 P0/P1/P2
Actual flow: authorized /live/chat → deterministic quote short circuit where applicable; otherwise scoped snapshot → route → read-only tool batches (events depend on news) → clean, snapshot and common-sample checks → projected facts + limited methodology → local Qwen synthesis → typed scalar provenance validation → at most one targeted repair → revalidation or deterministic fallback. Actual synthesis receipt recorded separately from planning/repair. Output remains unverified_interpretation; empty validation list is not proof of prose truth.

Reproduced prior defects: VaR 4% accepted as margin; quote 100 USD attached to wrong MSFT; demo price accepted; mismatched portfolio snapshot accepted. Regression rejects each. Typed receipts include metric, storage unit (fraction vs percent level vs pp), asset, observation, source key/path, source, horizon, status and snapshot when supplied; stable hash. Compact context intersection prevents claims based solely on dropped records. Still lexical/conservative, no arbitrary narrative claim semantic verification; unrecognized valid quantitative claims may fallback. Where metadata absent it is not guessed. One in-request panel for optimization/projection and quantitative validation; same-scope conflicting panel receipts/provider hashes stop interpretation. Fundamental annual comparison signals require compatible SEC reported tags, annual periods and aligned flow starts, no invented source or price forecasts.
See LLM_RELEASE_ACCEPTANCE.md and LLM_BENCHMARK_RESULTS.md; retrieval and actual inference gates open.
