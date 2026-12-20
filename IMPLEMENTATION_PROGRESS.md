# Clarity · rejestr realizacji
18 grudnia 2026 · develop · punkt startowy bc768512b7c1496d2fce1b401ee1656d940b9514. main pozostaje poza zakresem.

## Ustalenie punktu wznowienia

W repozytorium i dostępnej kopii roboczej nie było AGENTS.md, FUNCTIONALITY_MATRIX.md, IMPLEMENTATION_PROGRESS.md ani tekstu CLARITY MASTER ENGINEERING DIRECTIVE pod wskazanymi nazwami. Obowiązuje instrukcja projektowa przekazana w rozmowie. Odtworzono priorytety na podstawie dostępnych dokumentów TASK_STATUS, ENGINEERING_COMPLETION_REPORT, CLARITY_1_0_READINESS, SECURITY_AUDIT, API_CONTRACTS, FEATURE_MIGRATION_MATRIX, PRODUCT_INTEGRATION_REPORT, REAL_DATA_VERIFICATION oraz ostatniej dyrektywy dla Clarity AI. To robocza kolejność, którą można skonfrontować z oryginalnym dokumentem po jego udostępnieniu.

Poprzedni etap miał 279 testów Python, 24 Node, 126/126 kontrolowanych przypadków analizy, 8 prób czatu. W GitHub Actions Windows frontend był zielony, Linux zatrzymany przy dawnym przycisku „Portfel prywatny ›” (przebieg 50248430566). Nie wznawiano prac nad wyglądem ani ponownego trenowania modelu.

## P0 / poprawność, bezpieczeństwo i odbiór

- DONE: czat z jawnie przekazanymi pozycjami nie odczytuje ani nie wycenia księgi serwerowej. Zachowano kontrolę rewizji dla dotychczasowych klientów księgi. Jawnie pusty portfel pozostaje pusty.
- DONE: opóźniona odpowiedź nie trafia do rozmowy innego portfela. Stan oczekiwania pozostaje przy przejściu między zakładkami.
- DONE: pobieranie notowań dzielone na maks. 50 tożsamości. Pytanie o dodatkowe aktywo nie odbiera ceny istniejącej pozycji. Frontend odrzuca niefinitywne, niedodatnie i niekwalifikujące się ceny. Ostatnie i modelowe wyceny mają oddzielne komunikaty.
- DONE: historyczny test tests/browser.py oczekiwał wycofanego UI. Plik tests/browser.py pozostaje bez zmian jako historyczny scenariusz; aktywna kontrola CI używa tests/release_browser.py i zachowanych tests/chat_browser.py. Aktualny scenariusz testuje 18 widoków, nawigację, profil, transakcję, kopię/odtworzenie, Research Lab, import, prywatne API, modelowy i rzeczywisty wynik ryzyka na fixture, wiadomości i czat. Osiem konfiguracji online oraz osiem po zatrzymaniu serwera także na najnowszym lokalnym buildzie. Zachowane testy backendu pokrywają operacje dawnej księgi, korekty, split, spin-off, push, benchmarki i inne kontrakty. Dawnej regresji wizualnej względem starej makiety nie przedstawiamy jako nowego wyniku. Dodano oddzielny krok backendu na Windows.
- DONE: Linux CI dla 7291822 (50298047754) — testy backendu, audyt zależności, obie przeglądarki, Compose, kopia/odtworzenie PostgreSQL i pomiary. Windows wykazał 284 PASS i 1 FAIL: test retencji porównywał dwa kolejne odczyty zegara. Ustalono deterministyczną datę rewizji, zachowując produkcyjną blokadę nieprzeszłych dat. Windows dla d3bd808 (50299137194) PASS, pełny Python i frontend.
- DONE: CI deb471d (50300509851) wykazał drugi wyścig zegara Windows w research_findings. Rewizje z identycznym znacznikiem mogły mieć ten sam UID archiwum i naruszyć odtwarzanie stanu historycznego. Aktualizacja głów i rewizji jest teraz serializowana w transakcji (SQLite BEGIN IMMEDIATE lub PostgreSQL advisory lock); daty kolejnych zmian są ściśle rosnące także przy cofnięciu zegara. Test identycznych znaczników, cofnięcia zegara, dwóch równoległych zapisów i odczytu stanu punktowego PASS na SQLite i świeżej lokalnej instancji PostgreSQL. Nie odtwarzano ewentualnych starych danych użytkownika.
- DONE: live_doctor sprawdza główny dokument app.js bez autoryzacji oraz odrzuca przekierowanie lub stronę logowania zamiast aplikacji. Lokalny smoke rzeczywistego FastAPI PASS (SQLite i zabezpieczone API). Dodano do Windows CI natywne .ps1 -Mode Check z blokadą wersji zależności, bez probe i bez modelu. Natywny Windows .ps1 -Mode Check PASS dla a8bb885, raport local_status=ok, port_available=true. Dostawcy i modele nie były odpytywane.
- DONE: skrypt uruchomienia i podstawowa dokumentacja wskazują aktualny adres bez logowania. Nie przywrócono starego UI i nie zmieniono boundary.py.

## P1 / integracja analityczna

- DONE: historia w narzędziu AI opiera zwroty i drawdown o ceny skorygowane dla akcji. Wykres ceny nadal może pokazywać surowe close. Pełne identyfikatory instrumentów, w tym SEC i CoinGecko, są rozpoznawane bez arbitralnego podstawiania symbolu.
- DONE: POST /live/dashboard-news wiąże archiwum z widocznym portfelem. Start i Wpływ używają tego samego zakresu i nie podstawiają wagi portfela przykładowego. Brak oceny AI może pokazać istotność modelową z powiązań i wag. Brak kompletu cen blokuje ocenę ekspozycji. Szczegóły analogii używają tego samego portfela. Historyczne przykłady pod event0–event2 oznaczono jako syntetyczne. Aktualizacja archiwum nadal zależy od istniejącego harmonogramu i odczytów źródeł.
- DONE: POST /live/dashboard-risk używa rzeczywistych ścieżek pobrania cen i historii oraz silnika live_features dla widocznych jednostek. Istniejące porównanie Ledoit–Wolf prezentuje oddzielnie wynik dostawców z datą, źródłem i liczbą obserwacji oraz kontrolne obliczenia syntetyczne. Brak rzeczywistych danych jest oznaczony. Testy nie zastępują danych rynkowych.
- DONE: POST /live/dashboard-simulation z jawnymi parametrami i zakresem widocznych pozycji. Nowe środki i przeniesienie proporcjonalne liczone na cenach USD, nie na przeliczniku demo. Brak potwierdzonej gotówki USD, wyceny lub ceny kandydata blokuje obliczenia. W istniejącej sekcji Ryzyko i korelacje dodano przycisk porównania historycznego oraz wynik przed/po. Wniosek przekazuje do AI jawne finansowanie i kwotę. Odpowiedź liczbowa działa też offline (bez modelu, jeśli dane są dostępne). Symulacja nie zapisuje transakcji.
- DONE: istniejący ekran Start, Portfel, Analiza i Dywersyfikacja używają wag instrumentów wszystkich widocznych pozycji wyliczonych z kompletnych bieżących cen USD. Rozproszenie 1−HHI, największa pozycja i koncentracja nie są już oparte na syntetycznej alokacji. Brak lub stara cena blokuje aktualne wagi, nie uniemożliwia oznaczonej wyceny ostatniej. Wykres pokazuje rzeczywiste udziały instrumentów, nie symulowany look-through ETF. Oddzielny scoring modelowy oznaczono jako demo. Testy: 39,7%, 31,7%, 28,6%, rozproszenie 66/100 na kontrolowanej wycenie.
- DONE: POST /live/dashboard-optimization oraz wspólny dla API i AI silnik optymalizacji minimum wariancji na aktualnych wagach i wspólnym szeregu historycznym. Dodatkowe kontrole: kompletność prób, aktualność, tożsamość listingu, suma wag i brak pogorszenia deklarowanego celu. Wynik pokazuje początkowe i docelowe wagi w istniejącej rozwijanej sekcji symulatora. Wynik in-sample, bez kosztów i celu zwrotu.
- OPEN: pełne podpięcie źródeł danych do pozostałych głównych kart ryzyka i ekspozycji sektorowej ETF, historii całej księgi, pozostałych kart symulatora, zaawansowanej optymalizacji i Future Lab, alertów. Domyślne karty zachowują oznaczenia modelu demo. Funkcje backendu nie zostały usunięte. Zakres wymaga dalszej integracji i testów bez zmian zatwierdzonego układu.

## P2 / metodologia i jakość

- DONE: ekran Stres cenowy pobiera na żądanie stress_score z dashboard-risk (wspólny silnik, aktualne udziały, źródła, obserwacje oraz data). Metoda ma jawne okna i sposób obsługi remisów. Nie wyciąga wniosków o emocjach inwestorów. Mapa historyczna pozostaje oznaczona jako demo.
- DONE: POST /live/dashboard-future i narzędzie AI używają tego samego panelu cenowego. Historyczny bootstrap blokowy 3 miesięcy porównuje aktualne wagi z równymi wagami, 500 wspólnych ścieżek, P10/mediana/P90 w USD. Wynik dostępny na żądanie w istniejących zaawansowanych ustawieniach Future Lab. Zaawansowany formularz PLN i karty pozostają syntetyczne. Brak danych, nieaktualność albo niekompletna wycena nie uruchamiają obliczeń zastępczych.
- DONE: powtórzono regresję Clarity AI (126/126 przypadków odtwarzanych offline). Nie stanowi punktacji Qwena. 
- OPEN: odbiór Qwen3 8B, RAG i jakości ekonomicznej, aktualność fundamentalna, dane makro i news, zdarzenia historyczne, kalibracja scenariuszy i niezależna ocena specjalisty. Nie ma zmierzonych danych VRAM ani czasu inferencji na RTX 3070.
- OPEN: pełna integracja dostarczenia alertów na iOS. Endpointy i testy API pozostają, aktualny DemoApp nie ma potwierdzonej kompletnej ścieżki Web Push.

## P3 / utrzymanie, wydajność i dokumentacja

- DONE: dokumentacja startu, kontrakty nowych endpointów, rejestr i macierz pokrycia. Poprzednie raporty pozostają historyczne.
- OPEN: długotrwałe pomiary wielu źródeł, Windows na sprzęcie właściciela, wydajność baz z rzeczywistym obciążeniem, odbiór urządzenia i niezależna walidacja finansowa. Nie kupowano usług ani nie uruchamiano zdalnych modeli.

## Dowody lokalne i bramka wydania

| Sprawdzenie | Stan |
|---|---|
| Python | PASS 298/298, 3 ostrzeżenia bibliotek |
| Node | PASS 25/25 |
| TypeScript, build, Ruff (E9,F63,F7,F82) | PASS |
| Benchmark chat | PASS 126/126 offline replay |
| Chromium + WebKit (320, 390, 430, 1440) | PASS 8 online oraz 8 offline po zatrzymaniu serwera |
| Pytanie referencyjne na odłączonych dostawcach | PASS 8/8 w osobnym teście czatu |
| CSS po kompilacji | PASS identyczny z bazowym; zmiany treści i przepływu danych bez nowej nawigacji |
| CI 7291822 Linux / Compose / pomiary | PASS 50298047754 |
| CI 7291822 Windows Python | FAIL 1/285 test retencji, poprawiony lokalnie |
| CI d3bd808 | Linux i Windows PASS przebieg 50299137194 |
| CI 927a005 | Linux i Windows PASS przebieg 50299608482 |
| CI deb471d | Linux/Compose PASS, Windows 297/298 FAIL (wyścig wersjonowania; poprawka lokalna PASS), nowy launcher nie osiągnięty |
| CI a8bb885 (ostatni commit kodu) | PASS Linux, Windows (w tym natywny launcher), Compose, PWA, audyt, kopia/odtworzenie i pomiary. [Przebieg 50301332202](https://github.com/michelducal-beep/clarity/actions/runs/50301332202) |
| Ollama, rzeczywiste API, iOS i RTX 3070 | BLOCKED brak urządzenia/modelu/konfiguracji w środowisku roboczym |
| Walidacja finansowa na niezależnych danych | NOT TESTED |

Podczas prac testy wykazały błąd wyodrębnienia zmiennej positions i współdzielenie limitu HTTP przez niezależne testy; usunięto te przyczyny. Limit aplikacji pozostaje bez zmian. WebKit zgłaszał błąd wewnętrzny przy sztucznym set_offline; końcowe próby odłączają rzeczywisty serwer, aby sprawdzić cache service workera.

**RELEASE_READY = nie.** Przyczyną są otwarte ścieżki integracyjne oraz brak pełnego odbioru realnej infrastruktury i niezależnej jakości finansowej. Odbiór kontrolowany nie zastępuje testu na urządzeniu właściciela. Wznowienie od najnowszego commitu develop i ostatniego zielonego CI dla kodu a8bb885, według macierzy. Końcowy commit wyłącznie dokumentacyjny zapisuje ten wynik bez ponowienia identycznej regresji. Gdy zabraknie dostępu do realnego środowiska, nie zmieniać statusów BLOCKED na PASS.

## Powtórzenie

W odrębnym środowisku testowym bez sekretów produkcyjnych:

~~~sh
npm run check && npm test && npm run build
(cd backend && python -m pytest -q)
ruff check --select E9,F63,F7,F82 backend tests setup_demo.py live_doctor.py
python -m playwright install chromium webkit
ENGINES=chromium,webkit python tests/release_browser.py
ENGINES=chromium,webkit python tests/chat_browser.py
python tests/chat_benchmark.py
~~~

Na sprzęcie właściciela w istniejącym repozytorium, z zachowaniem lokalnych zmian:

~~~powershell
git switch develop
git pull --ff-only origin develop
.\live.ps1 -CheckOnly
.\live.ps1
~~~

Otwórz http://127.0.0.1:8000/. W osobnej rozmowie sprawdź Clarity AI z pełnym pytaniem referencyjnym, dane źródeł i diagnostykę. Sprawdź równolegle ollama ps, nvidia-smi, pamięć i czas generowania. Usługi kluczowe i iOS sprawdzaj według OWNER_ACTIONS.md. Nie udostępniaj prywatnych danych ani pliku .env.


## 2026-12-18 — News Intelligence & Portfolio Impact Engine

Punkt wyjścia develop 378ea6c, potwierdzony CI kodu a8bb885. Plik AGENTS.md nie istnieje w repozytorium (obowiązują instrukcje projektu z rozmowy). Rozszerzenie istniejącego przepływu źródło → archiwum → Start/Wpływ/Clarity AI:

- **P0/P1 DONE technicznie:** stabilne artykuły, klastry i rewizje, wspólne archiwum z harmonogramem, kolejka lokalnego modelu z lease/retry/supersede i bez prywatnego portfela w payload. Model nie wyznacza istotności. Usunięto pobieranie prywatnego snapshotu serwera dopasowanego wyłącznie po równych wagach. Aktualny kontekst wyceny przeglądarki ma stabilny skrót.
- **P1 DONE kontrolowane:** dokładne przeliczenie wagi, udziału ETF na podstawie znanego składu, brak podwójnego zliczania ścieżek, jawny mechaniczny szok, przekazanie ID wydarzenia do czatu. Źródła i status interpretacji w dotychczasowych komponentach. 
- **P2 PARTIAL:** obserwacje benchmark-relative immutable-by-key, niepokrywające się okna; brak kalibracji i niezależnej prawdy historycznej. **P3 PARTIAL:** dokumentacja, akceptacja i 150 kontrolowanych przykładów; niezależna ocena i środowisko właściciela nadal otwarte.

Dowody lokalne: 380/380 Python, 25/25 Node, TypeScript/build PASS, Ruff PASS (krytyczne reguły), Chromium/WebKit 16/16 online/offline, CSS identyczny. Test realnego modelu: BLOCKED (brak skonfigurowanego Qwen3 8B), 0/50. Próbki syntetyczne oznaczone tylko do testowania; 150/150 jasno sformułowanych tytułów nie stanowi dowodu jakości rzeczywistych newsów.

Dokumenty: NEWS_INTELLIGENCE_ARCHITECTURE.md, NEWS_PIPELINE_STATUS.md, IMPACT_METHODOLOGY.md, QUANTITATIVE_VALIDATION.md, NEWS_BENCHMARK_RESULTS.md, RESEARCH_VALIDATION_REPORT.md. RELEASE_READY nadal NIE.

## 2026-12-19 — druga iteracja News Intelligence (wznowienie)
Potwierdzono CI dla 057fbc3: [50306111133](https://github.com/michelducal-beep/clarity/actions/runs/50306111133), success. Nie powtarzano ukończonego etapu bez przyczyny. Nowa dyrektywa identyczna z poprzednią.

- P0: trwałe oczekiwanie na niedostępny model bez wyczerpania prób; osobne liczenie błędów walidacji, odzyskanie pracy w odrębnym procesie, indywidualna walidacja twierdzeń. PostgreSQL 16.16: 24 równoczesne zapisy i 24 próby przejęcia lease, retry/supersession PASS. 
- P1: wieloetykietowe typy, aliasy podmiotów i terminów, zachowanie odrębnych zdarzeń przy zmianie liczby/kierunku/aktorów. Stan źródła zapisany w bazie, FRED obecny parser dat. Wspólny silnik ryzyka z pamięci danych cenowych (brak historii bez fikcyjnego wyniku), mechaniczny szok, nowe statusy istotności. UI pokazuje brak powiązania jako nieustalony, nie neutralny; wydarzenia makro bez wymuszonej ekspozycji. Poprawiona niejednoznaczność Apple jako słowa pospolitego.
- P2: publiczny monitoring wyników po opt-in; indywidualny OLS CAR przy 120 przedzdarzeniowych zwrotach, nie przyczynowość; atomowa publikacja i dedup alertu po ID klastra bez powtórnego push. 
- P3: osobny rejestr 20 kryteriów: 12/20 VERIFIED (60%), 15/20 z kontrolowanym testem lub próbą pośrednią. Deduplikacja na zestawie rozwojowym 32 pary: .769→1.00; na odłożonych 16 parach .545, below acceptance — jawnie BROKEN. Rozpoznawanie encji 30 przykładów F1 1.00, 12 odłożonych .941 przed naprawą Apple, 1.00 po poprawce (już regresja, nie niezależny dowód). Niezależny benchmark rzeczywistych wydarzeń nadal otwarty.
- Dowody: 392/392 Python, 25/25 Node, TS, build, Ruff PASS. 16/16 Chromium/WebKit online/offline z rzeczywistą ścieżką grupowania i kontrolowanym modelem; 126/126 chat replay. CSS identyczny. W pełnym teście przeglądarki 390 px oba silniki przekazały rzeczywisty event_id do endpointu chat. Pomiary uzyskane na danych kontrolowanych.
- Lokalna Ollama 0/50, BLOCKED_EXTERNAL. Odbiór rzeczywistych dostawców i niezależnej jakości nadal otwarty. Brak zmiany modelu, płatnych zapytań lub zmiany main. 
- Rzeczywisty odczyt publiczny (bez stubów, osobna tymczasowa SQLite): Fed 20 rekordów, ECB 10, wszystkie 30 przeszło normalizację i zapis (30 klastrów, 30 pending jobs, metadane PASS). FRED HTTP 403 — zewnętrzna odmowa dostępu; parser dat naprawiony, rzeczywiste połączenie nadal BLOCKED_EXTERNAL. Nie próbowano obejść odmowy. Marketaux i płatne/kluczowane API nie wywoływane. Brak kontynuacji prawdziwego modelu na tych rekordach ze względu na dostępność Ollama.

## 2026-12-19 — trzecia iteracja News Intelligence (wznowienie)
- P0: nowa wersja promptu ekonomicznego news-economist-2: archiwalny publiczny kontekst makro dostępny przed zdarzeniem, cytaty i warunkowe mechanizmy, horyzont i kontrargument; skrót kontekstu. Brak prywatnego portfela, brak nowego modelu. Benchmark modelu liczy teraz wyłącznie wyniki structured jako kompletne. 0/50 rzeczywistych generacji (BLOCKED_EXTERNAL).
- P1: rozszerzono normalizację tytułów i ochronę przed łączeniem różnych instytucji, państw, miesięcy, okresów, surowców i emitentów. Stary zestaw 16 par .545→1.00 po dostrojeniu, więc jest regresją. Nowy nietknięty syntetyczny challenge 16 par F1 .222 (1TP 0FP 7FN): BROKEN. Nowe encje 12 przykładów F1 .952 (10TP 1FP 0FN, fałszywe Apple pie); zaliczenie tylko kontrolowanego progu, nie niezależnej jakości. 150 tytułów macro-F1 1.00 i 32 pary rozwojowe F1 1.00. Dodano opcjonalną oficjalną integrację FRED JSON pod istniejącym limitem, z datą vintage; test transportu kontrolowany, rzeczywiste CSV 403, bez klucza API.
- P2: trwałe pokwitowania cen wspólnych sesji z oryginalną rewizją zdarzenia i skrótem. API operatora Research Lab listuje kandydatów i przyjmuje wyraźne zatwierdzenie lub odrzucenie z dowodem HTTPS. Waliduje ponownie ceny i czas, zapisuje atomowo obserwację i pokwitowanie, idempotencja i konflikty. 10 kontrolowanych niepokrywających się przypadków → 10 zatwierdzeń → 1 ustalenie Factory. Brak promocji przed zatwierdzeniem; nie uznano hipotez AI za fakty. Właściwa granica prywatnego API test: żądanie z zewnątrz bez autoryzacji odrzucone; lokalny tryb przeglądarkowy bez logowania zachowany.
- P3: rejestr 14/20 VERIFIED (70%) w ramach zdefiniowanych kontrolowanych warunków; 1 BROKEN, 5 BLOCKED_EXTERNAL. 15/20 (75%) z kontrolowaną próbą; nie coverage kodu ani jakość inwestycyjna. Zaktualizowano sześć dokumentów dyrektywy oraz kontrakty API. 
- Ostateczna regresja lokalna: Python 398/398, Node 25/25, TS/build/Ruff PASS, Chromium/WebKit 16/16 online/offline, 126/126 chat replay, CSS identyczny. Testy API i cen na kontrolowanych danych. Rzeczywiste 30 artykułów Fed/ECB i test PostgreSQL z poprzedniego etapu pozostają ważnym dowodem; nie powtarzano niepotrzebnych wywołań. Brak RELEASE_READY; wymagana niezależna ocena dedup, modelu, źródeł i pełnych horyzontów na sprzęcie właściciela.

## 2026-12-19 — czwarta iteracja News Intelligence (wznowienie)
- Potwierdzono CI poprzedniego commitu 27240d3: [50434467669](https://github.com/michelducal-beep/clarity/actions/runs/50434467669), success. Trzeci commit 23fc069: CI 50435355055 rozpoczęty.
- P1/P0: bardziej ogólne aliasy ekonomiczne i zachowanie jednostki, waluty, wielkości liczbowej, kolejności liczb i stanu regulacji. Każdy nowy artykuł ma pokwitowanie decyzji grupowania z wersją, kandydatami i score. Bliskie wyniki dwóch odrębnych klastrów => nowy klaster z jawną niejednoznacznością, nie automatyczny wybór. Przeszłe rewizje bez naruszenia. Poprzedni challenge .222→1.00 po dostrojeniu; trzy wcześniejsze zestawy regresyjne F1 1.00. Nowy, nietknięty syntetyczny challenge 16 par F1 .667 (4 TP, 0 FP, 4 FN), poniżej .95; encje na 8 przypadkach F1 1.00 (7TP 0FP 0FN). Nie obniżono wymaganego progu ani nie przypisano temu niezależności rynkowej.
- P1/P3: dodano kontrolowane 20 przypadków recall powiązanych wydarzeń portfela, w tym zależności pośrednie ETF, czynniki z weryfikowanym dowodem, mieszane oraz przyszłe i niezweryfikowane relacje. 12/12 trafnych, 8/8 poprawnie wykluczonych; jawnie syntetyczne. 75 referencyjnych przypadków ekspozycji nadal przechodzi.
- Regresja aktualna: 401/401 Python, 25/25 Node, TS, build, Ruff PASS, Chromium/WebKit 16/16, CSS identyczny, chat fixture 126/126. Izolowany PostgreSQL 16: 24 artykuły → 1 klaster, wszystkie pokwitowania decyzji, 24 próby przejęcia lease → 1 lease, odrębne jednostki mln/mld PASS.
- Bramka 14/20 VERIFIED (70%) w kontrolowanym zakresie, 1 BROKEN i 5 BLOCKED_EXTERNAL; RELEASE_READY = NIE. Nie powtarzano rzeczywistych wywołań dostawców bez uzasadnienia. Dalsza certyfikacja wymaga reprezentatywnie oznaczonego materiału, działającego lokalnego Qwen3 8B, dostawców i pełnych horyzontów/niezależnej oceny ekonomicznej. Dalsze dostrajanie na otwartych zestawach nie stanowi dowodu jakości. Kod pozostaje na develop; bez zmiany main, płatnych zapytań lub zmiany wyglądu.

## 2026-12-19 — dyrektywa News Intelligence V2.0
Bazowy develop 6a2b181 (CI 50435629124 success). Nie znaleziono AGENTS.md w repo; dyrektywa z rozmowy. Stan wejściowy: 401 testów Python, 14/20 bramek V1 w kontrolowanym zakresie, F1 holdout dedup .667, Qwen 0/50. 
- P0: `store.py` v3, `live_context.py`, `news_events.py`, `newsroom.py`, `pipeline.py`, `providers.py`, `regimes.py` — ścisłe okno 168 h, indeksowane daty publikacji/dostępności, trwały cursor Marketaux, audytowany zakres źródeł, brak sztucznego odświeżenia, dokładny excerpt z ochroną aktora/liczb, ograniczona walidacja jednostek; błędy struktury modelu skończona liczba prób. PostgreSQL 16.16 v2→v3, poprzedni snapshot zachowany, dwa indeksy, 24 równoczesne artykuły/1 klaster. Fed 20, ECB 15, z nich 9 w 168 h, kompletność UNKNOWN; FRED niedostępny. Brak kluczy i lokalnego modelu. Dedup F1 .667 pozostaje P0 BROKEN.
- P1: `economic_intelligence.py`, `sector_mechanisms.json`, `impact.py`, `knowledge.py`, `live.py`, `live_context.py` — 19 wersjonowanych kart, 11 sektorów + klasy aktywów, retrieval 147/152; skala ordinalna vs ekspozycja, ranking, jawna niepewność, do 5 posiadanych instrumentów, kontrakt prezentacji i wspólny kontekst czatu. Bez zmiany UI (zgoda potrzebna do nowego widoku). `quant_lab.py` — rzeczywisty silnik paired block bootstrap dla jawnych szoków powiązanych wydarzeń, cache cen, nie skalibrowany na zdarzeniach.
- P2: publiczny RAG ograniczony czasem dostępności, bez sztucznych limitów aktualności; dotychczasowe Research Lab, Factory, immutable observations zachowane, brak nowego niezależnego historycznego korpusu i kalibracji. 
- P3: `backend/tests/test_news_v2.py` 15 nowych testów; 416/416 backend, TS/build, 25/25 Node, Ruff PASS (krytyczne reguły), 126/126 chat replay, CSS identyczny. `news_v2_acceptance.py`, `sector_retrieval_cases.json`, `news_acceptance_v2.ps1`, CI artifact raportu offline; 0/50 realnego Qwen, status blocked. Wszystkie 14 dokumentów z dyrektywy zaktualizowane/dodane. Patrz NEWS_RELEASE_ACCEPTANCE.md: 4/15 wymaganych bramek V2 VERIFIED, 3 PARTIAL, 2 BROKEN, 6 BLOCKED_EXTERNAL. Nie jest to porównywalne z V1 ani procent skuteczności ekonomicznej.

Regresja przeglądarkowa: Chromium/WebKit 16/16 online/offline (4 szerokości × 2 × 2) i 8/8 chat browser z jawnym statusem unverified_interpretation. Zewnętrzny CI nowej wersji wymaga potwierdzenia po publikacji.

Follow-up P0/P3: spójność found/limit, rozłączność stron, daty publikacji i kompletność stron Marketaux sprawdzane przed certyfikacją. Cztery regresje negatywne; jedna regresja oddzielenia prób od faktycznej generacji. Odbiór -PublicSources -Model nie dopełnia fikcyjnymi tekstami. Rzeczywista powtórna próba po wdrożeniu statusu FRED: 35/9 (Fed 20/3, ECB 15/6), DFF access_denied, 35 dostępnych klastrów do modelu, 0/50 inferencji; peak Python RSS 156069888 B, brak GPU.

Ostateczna lokalna regresja uzupełnienia: 421/421 Python, 3 ostrzeżenia deprecacji, Ruff PASS (krytyczne reguły), offline acceptance ponownie potwierdza F1 .667 i retrieval 147/152. Wcześniejszy zweryfikowany commit e74581e98710504a607061f18ade764053b91da9 obejmował 34 pliki i zachował main. CI 50482127448 rozpoczęty; nie oznaczony tu jako success przed zakończeniem.

### 2026-12-19 — MASTER DIRECTIVE V3.0
Początek: zdalny develop 6e61c277 (CI 50482482887 success), main c6f0c145, Python 421/421; V2 4/15. Repo zdalne nie zawiera AGENTS.md; wiążące instrukcje projektu od właściciela i załączona dyrektywa. Nie powtarzano ukończonych poprzednich integracji. Commit P0 74696ea.
- P0 dedup: sign/stage/metric guards, kontekstowe aliasy, rozdzielenie oficjalnych URL, economic-content-6 (news_events.py). Stary challenge .667 -> .933, V3 kontrolowany 24 par .696 -> 1.000, niezależna bramka nadal BROKEN.
- P0 AI: prompt v4, zależności claim_id/depends_on, odrzucenie podmiotu bez dowodu, kod przyczyny, kontekst hash i redukcja kart, pomiar transportu oraz queue age, kolejka z aging (news_events.py, providers.py, newsroom.py, news_acceptance.py). Testy kontrolowane PASS, realny Qwen 0/50, GPU unavailable. Bez drugiego modelu/chmury/prywatnych danych.
- P0/P2 źródła: news_archive.py + zamrożone pliki; 5 indeksów Fed = 674 rzeczywistych nagłówków, 300 próbek, podział 120/60/60/60; 60 publicznych detail, 59 dokładnych minut. Actual replay 59->59 klastrów->59 pending, model 0. Odrębny publiczny test live Fed unavailable, ECB 15 (6/168h), FRED DFF access_denied; SEC/Marketaux not_configured. Brak obejścia, brak płatnych zapytań. Dowody JSON i hash w NEWS_BENCHMARK_RESULTS.md.
- P1/P2: news_calibration.py, live.py, live_context.py: chronologiczna wspólna próba publicznych jawnie zatwierdzonych zwrotów, zero leakage, 40 train + 20 test, pinball, coverage i benchmarki; kontrolowany test 65->25 OOS, opóźnione review -> 0; B założenie, C przy braku danych, A niewłączone. Brak realnych zaakceptowanych zwrotów, brak proof niezależnej kalibracji. Nie zmieniono UI.
- P3: zaktualizowano 11 wymaganych dokumentów i raport JSON; bramki V3 4/17 (23,5%), PARTIAL 4, BROKEN 2, BLOCKED_EXTERNAL 7; V2 4/15 bez modyfikowania mianownika. RELEASE_READY NIE. Progi i ograniczenia szczegółowo NEWS_RELEASE_ACCEPTANCE.md. Pozostałe: niezależny wielosektorowy corpus z etykietami, Qwen na RTX 3070, źródła i prawdziwe zwroty, niezależne review, empiria scenariuszy, finalne CI. Brak źródeł nie oznacza powodu do fikcyjnej punktacji.
- Weryfikacja V3 P0: CI push 50485115342 success. Regresja lokalna V3 po P1: 430/430 Python, 25/25 Node, TypeScript i build PASS, Ruff krytyczne reguły PASS; 40/40 testów integracji Research Lab/News V2/V3, w tym 10 kontrolowanych zatwierdzonych obserwacji w nowej ścieżce (0 OOS z powodu rozmiaru próbki). Pokwitowania bez zakończonego transportu, w tym ucięte z tokenami, nie liczą się jako realna analiza. Maks. 60 dostępnych rzeczywistych przypadków, stop po 50 zakończonych odpowiedziach; strukturalna kompletność osobno, bez obniżania progu 95%. Przeglądarki i chat replay nie były lokalnie powtarzane, ich poprzednia regresja pozostaje w historii; CI P1 do potwierdzenia po publikacji.

### 2026-12-19 — MASTER ENGINEERING DIRECTIVE V4.0, P0
Wznowienie z develop 7f5b4d41ec0f41d13f07bb5c7183ac39d204f4db, main c6f0c145 bez zmian, CI 50485868356 success (V3). AGENTS.md nadal brak w repo; zastosowano dyrektywę właściciela. Zweryfikowane skróty zdalnych plików kodu/dokumentacji, odczyt rejestrów i aktualne testy. Baseline 430/430, wszystkie 430 wcześniejsze PASS po P0 i 12 nowych kontrolowanych PASS.
- P0: rozbieżność ES 61 observations .085 vs .1052459016: wspólna definicja dokładnego ogona (quant, signals, live_features); walidacja niedopuszczalnych zwrotów i symboli/daty/pobrania historii. Dodatkowe signed Euler shares, HHI z jawną definicją, ratio, top3/top5, kalendarz i zakres ryzyka; 252 wspólne obserwacje akcji/mieszane, 365 crypto, jawna aproksymacja.
- P0: optimize_weights dopasowywał na jednej próbie, porównywał na ponownie pobranej. Obecnie compute_panel na tym samym historycznym panelu; hash panelu, źródła, denominatory, snapshot_id w browser risk/optimization/future/simulation/chat, rzeczywiste identyfikatory nie nadpisywane przez alias demo. Benchmark po ID, nie pozycji kolumny. Poprawione dzienne znaczniki NAV oraz oddzielenie invested_usd/account_weights/cash. Future Lab serwerowej księgi utrzymuje stałą gotówkę USD bez oprocentowania, nie inwestuje jej w akcje; browser bez potwierdzonej gotówki zachowuje instrument-only. Brak zmian UI. Test analityczny 500 USD idle cash + 500 USD inwestycji po 63 obserwacjach 1%: 500+500*1.01^63, a nie 1000*1.01^63. To test kontrolowany, nie prognoza.
- P0: źródła i daty cache sprawdzane, weekendowy udany odczyt nie jest wielokrotnie pobierany tego dnia; żadnych nowych odpłatnych wywołań. Historyczne wyniki benchmarku zysk względem punktów procentowych oddzielone od relatywnego wealth, jawny tracking error/information ratio. Użycie pierwszego aktywa w dawnym lab/risk bez podanego benchmarku jawnie oznaczone jako proxy, nie rynkowy benchmark.

### 2026-12-19 — V4 P1, P2, P3
- P0 commit 3b3cf0fa3368a50eb18bb8f08b17fc4df48d0612, CI 50488702888 success. P1 commit 43801050b3fc00bfc58638e143bfabde782eaafa, CI 50489210593 success. Main c6f0c145dc41bd55945c1f1032d11646f2db5c25 zachowany. Finalny commit V4 P1/P3 zawiera dalsze testy, narzędzia AI i dokumentację.
- P1 risk: shared exact mass ES + defensible covariance, signed Euler, 150 niezależnych kontrolowanych referencji ogona. Rolling chronologia 245 testów, 13 hits, Kupiec p=.8276, conditional p=.4697; sparse transitions. Sample/LW/OAS/EWMA QLIKE porównane bez wyboru modelu. Nie certyfikowano empirii.
- P1 opt: SLSQP gradient, granice udziałów oraz one-way turnover z auxiliaries, feasibility, koszt tylko jawny, 11 niepokrywających się held-out okien versus equal/current. Gross min-var -7.69%, equal -7.60%, current -15.40% na syntetycznej próbce, vol odpowiednio 12.30/16.98/15.54%. Koszt testowany 20 bps. Nie dodano modeli oczekiwanych zwrotów z AI ani handlu. Sector/FX constraints, trade lots, taxes oraz robust/HRP/risk parity/CVaR/maximum diversification pozostają niezaimplementowane lub niezweryfikowane; benchmark empirical potrzebny przed wyborem rozszerzeń.
- P1 MC/stress: zachowany paired common block, cash USD niewliczana do risky sleeve, OOS MC 12×20, coverage 10/12 vs iid 11/12, CRPS .019515/.019678. Historical stress używa wspólnego provenance validator. Nowe hipotetyczne factor shock i reverse stress LP z jawnymi sensitivities, units, bounds, linear inequalities i target loss. Referencja -10% osiągnięta, -20% infeasible. Historical 2008/2020 i event calibration wymagają prawdziwej historii; nie generowano proxy.
- P1 fundamenty: FinRobot DCF/DDM zachowane; explicit D&A/Tax, sensitivity grid, input receipt, USD nominal, bounded assumptions, independent constant FCF/DPS reference. SEC us_gaap_annual_usd_v2 dodatkowe EPS/DPS/weighted diluted shares, interest ratio, D&A, EBITDA proxy, ROA/ROE przy zgodności okresów i positive denominator, brak imputacji. Full TTM quarterly coverage, comprehensive peer multiples, FCFE, market reverse DCF and WACC source verification not accepted; brak dostawców. Makro latest-only i V3 źródła pozostają, bez automatycznego causal model lub vintage leakage.
- P1/P2 integracja: /lab/ risk/optimization/simulation validation, valuation-scenario, stress and reverse stress; /live/dashboard-*-validation z panel_receipt/snapshot_id, auth i stale tests; trzy nowe tool registry entry (risk_model_validation, allocation_validation, monte_carlo_validation). Poprawiony prompt exact tail mass, horizon. AI replay 150/150 vs 126, nowe 24 cases, nadal kontrolowany transport. Research Lab i Factory zachowane; żadnych fikcyjnych rynkowych obserwacji. V3 real corpus i P0 dedup/niezależny odbiór nadal otwarte.
- P3 acceptance: istniejący news_acceptance_v2.ps1 rozszerzony -Quantitative [-QuantitativeModel]; JSON i rubryka niezależnej oceny, 50 pytań na kontrolowanych panelach tylko do rzeczywistego lokalnego Qwen3 8B. W tym otoczeniu OLLAMA_MODEL brak, localhost:11434 ConnectError, gpu not_available, EODHD/CG/FRED/Marketaux/Twelve data credentials absent; 0/50, exit 2, niezależna ocena brak. Brak płatnych zapytań i transferu prywatnego portfela, brak zmiany modelu. 
- Regresja 612/612 Python (3 ostrzeżenia deprecacji), 25/25 Node, TypeScript build PASS (niezmieniony frontend), Ruff krytyczne reguły PASS, 150/150 chat replay. Browser/PWA i Windows uwzględnione w zielonych CI P0/P1; finalny CI do sprawdzenia po publikacji. Pomiary 130.26 ms rolling, 10.77 ms Opt, 13.94 ms MC OOS, 4.61/10.28/13.47 ms event 1k/5k/10k paths; Python RSS ~155 MB, nie GPU. Dowody rejestrowane w QUANTITATIVE_MODEL_REGISTRY.md, QUANTITATIVE_BENCHMARK_RESULTS.md oraz QUANTITATIVE_BENCHMARK_EVIDENCE.json i istniejących 6 plikach. V4 9/34 bramek VERIFIED (26,5%; nie gotowość produktu); finalna regresja CI oczekiwana. Żadna prawdziwa niezależna kalibracja nie zaliczona. RELEASE_READY NIE. 

### 2026-12-19 — MASTER ENGINEERING DIRECTIVE V5.0 (P0–P3)
- Resumed develop c5ff87f6ecd16ed2668302604f850445aae59bdb, main c6f0c145 unchanged. V4 final CI 50523112132 success; final V4 regression gate VERIFIED, V4 10/34, historical denominator. AGENTS.md not present. V5 directive and prior audit/registry reviewed.
- P0 four reproducible flaws in guard/checks fixed: wrong metric, wrong asset after amount, demo as actual, mismatched snapshots. Typed claim receipts store fraction/raw percent level/pp distinctly, stable path/hash/scope/date, status and snapshot; reject unverifiable/omitted scalar claims, explicit scope and local dates, no unbound metrics. Not a complete narrative validator.
- P0 authorized strict tool cardinality, duplicates and asset IDs; event dependency enforced, explicit missing, scope/depth and pronoun routing. One bounded targeted repair and independent deterministic revalidation before fallback. No additional model if draft clean. No trade or cloud model. P1 matched annual SEC trends (revenue↑/operating margin↓ and earnings↑/CFO↓), explicit data limitations. P2 request-local common panel reused for optimization, future and validation, compare receipt/source hash; bounded context removes optional metadata before dropping essential facts or rejecting. Model speed not measured.
- P0 RAG: 200 manually authored frozen internal queries including 2 negatives, 90 development/108 internal holdout/2 negatives. Baseline 116/198 → 186/198 Recall@5, internal holdout 43/108 → 98/108; goal 95% unmet; independent holdout and real ablation missing. 18 local domain notes, bilingual weighted lexical retrieval; no new external sector claims.
- P3 local regression 675/675 Python, 25/25 Node, TypeScript/build/Ruff critical checks PASS; 150/150 legacy replay, 50/50 distinct routing cases, 63 new pytest parameterized regression cases. 300 distinct end-to-end target remains incomplete; counts not combined. Existing Windows acceptance extended -Intelligence/-IntelligenceModel with UTF-8 JSON auto-save; actual invocation exit 2, 0/50 actual syntheses, no empirical or expert score. OLLAMA_MODEL absent, loopback ConnectError, GPU not present, provider credentials absent. Measured CPU replay median 7.74 ms and ~152 MB RSS, not hardware inference.
- V5 gates 2/29 VERIFIED (6.9%), see LLM_RELEASE_ACCEPTANCE.md, LLM_BENCHMARK_RESULTS.md and LLM_BENCHMARK_EVIDENCE.json. No UI, main, paid API, training or real transaction. Still NOT RELEASE READY. Remaining real model/independent review, broader distinct benchmark, independent RAG corpus, 95% Recall, empirical providers and complete semantic claims. No invented measurements.

- V5 code commit 5e5ab5413ef6e1a3a5ed30407e39aaee22f73f11, CI 50530057761 queued at publication. Final docs commit to follow; verify CI before any release.

- V5 follow-up: actual model acceptance previously had exactly 50 cases including a deliberate pre-synthesis block; now 10 distinct reserves, max 60 attempts, stop after 50 actual completed synthesis receipts. Controlled mocked counting test 51 attempts/50 completions; mock test is not an actual generation. Real report still 0/50 with exit 2.

- CI 50530057761 Windows failed exactly two V5 tests on CRLF checkout; diagnosed from job 155914335645. Fixed canonical LF hash (unchanged frozen corpus/labels), added CRLF and tamper regression. Final local 675/675, 25/25 Node unchanged, critical Ruff PASS; final Windows CI awaiting confirmation.

- VERIFIED final code commit 154a12242134fda7e863cc710285067642dd6a70: CI 50530479739 completed success, both checks and windows jobs success (pytest, PWA/private API, Compose, measurements, Windows launcher). Main c6f0c145 unchanged. Following commit is documentation-only; no code changes. Real model and empirical release gates remain open.

## 2026-12-19 — V6 engineering milestone
Verified V5 develop f13b03a / CI 50530943325. Implemented scoped demo/local ledger, private call gate, actual risk/correlation in active UI, additive browser/chat receipts, actual historical mark path with local accounting, matched SEC balance signals and current-vintage macro indicators. Added fixed 120-question V6 actual-model suite and no-model preflight rather than counting transport mocks. V6 source audit, package register, UI matrix, empirical evidence, performance and release decisions are in the V6_* documents. See docs/evidence for executable results. Main unchanged. RELEASE_READY = NO.

V6 checkpoint 369fc410 had remote TypeScript failure (50537404737); fixed the AbortSignal adapter type and moved the simulation receipt into the shared function after equality regression caught its wrapper-only placement. Added active constrained optimization controls and P05/P95 on paired Future paths without modifying legacy triplets. Latest full local Python 681/681, Node 28/28, targeted follow-up 49/49; final remote CI pending in this file. V6 remains NOT_RELEASE_READY.

WP04 V6: measured actual note delivery (96/108 holdout), preserved ranker and frozen baseline, added external frozen multi-label precision/recall/abstention harness. Independent corpus and actual RAG ablation are not available. V6 release remains blocked.

2026-12-20: 63c406b CI 50538005133 failed only at combined-engine PWA on 429 after Windows and Linux Python 682 passed. Corrected test device isolation and same-scope risk refresh behavior without changing private rate limits. Final CI to be recorded from actual results.

## 2026-12-20 — V7 P0 / P1 critical repair
V6 final push CI 50562221678 SUCCESS on develop 34572f82; main unchanged. V7 verified AGENTS.md absent; source audit and real fixes limited to Clarity AI and News Intelligence. Baseline replay showed incorrect simulated purchase and forced portfolio news; corrected explicit analysis modes, public data bridge, exact official event title and revision, safe source excerpt, scope-specific refusal veto, balanced fallback, conditional price/annual EPS. Real ECB 15 publications, 6 in 168h, actual title with Q&A resolved once, 1600-character official excerpt with exact revision receipt. Controlled duplicate and relevance tests; independent dedup and ranking/semantic acceptance open. 40 authored routes correct, 150/150 legacy controlled replay, 28/28 Node, TS/build and critical lint PASS, Chromium/WebKit 16 PWA + 8 chat controlled viewport cases. Actual Qwen 0/100, no GPU; owner command in V7_CRITICAL_REPAIR_REPORT.md. RELEASE_READY NO. Final full suite and remote CI verified separately.
