# Clarity · rejestr realizacji
18 grudnia 2026 · develop · punkt startowy bc768512b7c1496d2fce1b401ee1656d940b9514. main pozostaje poza zakresem.

## Ustalenie punktu wznowienia

W repozytorium i dostępnej kopii roboczej nie było AGENTS.md, FUNCTIONALITY_MATRIX.md, IMPLEMENTATION_PROGRESS.md ani tekstu CLARITY MASTER ENGINEERING DIRECTIVE pod wskazanymi nazwami. Obowiązuje instrukcja projektowa przekazana w rozmowie. Odtworzono priorytety na podstawie dostępnych dokumentów TASK_STATUS, ENGINEERING_COMPLETION_REPORT, CLARITY_1_0_READINESS, SECURITY_AUDIT, API_CONTRACTS, FEATURE_MIGRATION_MATRIX, PRODUCT_INTEGRATION_REPORT, REAL_DATA_VERIFICATION oraz ostatniej dyrektywy dla Clarity AI. To robocza kolejność, którą można skonfrontować z oryginalnym dokumentem po jego udostępnieniu.

Poprzedni etap miał 279 testów Python, 24 Node, 126/126 kontrolowanych przypadków analizy, 8 prób czatu. W GitHub Actions Windows frontend był zielony, Linux zatrzymany przy dawnym przycisku „Portfel prywatny ›” (przebieg 50248430566). Nie wznawiano prac nad wyglądem ani ponownego trenowania modelu.

## P0 / poprawność, bezpieczeństwo i odbiór

- DONE: czat z jawnie przekazanymi pozycjami nie odczytuje ani nie wycenia księgi serwerowej. Zachowano kontrolę rewizji dla dotychczasowych klientów księgi. Jawnie pusty portfel pozostaje pusty.
- DONE: opóźniona odpowiedź nie trafia do rozmowy innego portfela. Stan oczekiwania pozostaje przy przejściu między zakładkami.
- DONE: pobieranie notowań dzielone na maks. 50 tożsamości. Pytanie o dodatkowe aktywo nie odbiera ceny istniejącej pozycji. Frontend odrzuca niefinitywne, niedodatnie i niekwalifikujące się ceny. Ostatnie i modelowe wyceny mają oddzielne komunikaty.
- DONE: historyczny test tests/browser.py oczekiwał wycofanego UI. Plik tests/browser.py pozostaje bez zmian jako historyczny scenariusz; aktywna kontrola CI używa tests/release_browser.py i zachowanych tests/chat_browser.py. Aktualny scenariusz testuje 18 widoków, nawigację, profil, transakcję, kopię/odtworzenie, Research Lab, import, prywatne API, modelowy i rzeczywisty wynik ryzyka na fixture, wiadomości i czat. Osiem konfiguracji online oraz osiem po zatrzymaniu serwera. Zachowane testy backendu pokrywają operacje dawnej księgi, korekty, split, spin-off, push, benchmarki i inne kontrakty. Dawnej regresji wizualnej względem starej makiety nie przedstawiamy jako nowego wyniku. Dodano oddzielny krok backendu na Windows.
- DONE: skrypt uruchomienia i podstawowa dokumentacja wskazują aktualny adres bez logowania. Nie przywrócono starego UI i nie zmieniono boundary.py.

## P1 / integracja analityczna

- DONE: historia w narzędziu AI opiera zwroty i drawdown o ceny skorygowane dla akcji. Wykres ceny nadal może pokazywać surowe close. Pełne identyfikatory instrumentów, w tym SEC i CoinGecko, są rozpoznawane bez arbitralnego podstawiania symbolu.
- DONE: POST /live/dashboard-news wiąże archiwum z widocznym portfelem. Start i Wpływ używają tego samego zakresu i nie podstawiają wagi portfela przykładowego. Brak oceny AI może pokazać istotność modelową z powiązań i wag. Brak kompletu cen blokuje ocenę ekspozycji. Szczegóły analogii używają tego samego portfela. Historyczne przykłady pod event0–event2 oznaczono jako syntetyczne. Aktualizacja archiwum nadal zależy od istniejącego harmonogramu i odczytów źródeł.
- DONE: POST /live/dashboard-risk używa rzeczywistych ścieżek pobrania cen i historii oraz silnika live_features dla widocznych jednostek. Istniejące porównanie Ledoit–Wolf prezentuje oddzielnie wynik dostawców z datą, źródłem i liczbą obserwacji oraz kontrolne obliczenia syntetyczne. Brak rzeczywistych danych jest oznaczony. Testy nie zastępują danych rynkowych.
- OPEN: pełne podpięcie źródeł danych do pozostałych głównych kart ryzyka i struktury, historii całej księgi, symulatora, Future Lab, alertów. Domyślne karty zachowują oznaczenia modelu demo. Funkcje backendu nie zostały usunięte. Zakres wymaga dalszej integracji i testów bez zmian zatwierdzonego układu.

## P2 / metodologia i jakość

- DONE: powtórzono regresję Clarity AI (126/126 przypadków odtwarzanych offline). Nie stanowi punktacji Qwena. 
- OPEN: odbiór Qwen3 8B, RAG i jakości ekonomicznej, aktualność fundamentalna, dane makro i news, zdarzenia historyczne, kalibracja scenariuszy i niezależna ocena specjalisty. Nie ma zmierzonych danych VRAM ani czasu inferencji na RTX 3070.
- OPEN: pełna integracja dostarczenia alertów na iOS. Endpointy i testy API pozostają, aktualny DemoApp nie ma potwierdzonej kompletnej ścieżki Web Push.

## P3 / utrzymanie, wydajność i dokumentacja

- DONE: dokumentacja startu, kontrakty nowych endpointów, rejestr i macierz pokrycia. Poprzednie raporty pozostają historyczne.
- OPEN: długotrwałe pomiary wielu źródeł, Windows na sprzęcie właściciela, wydajność baz z rzeczywistym obciążeniem, odbiór urządzenia i niezależna walidacja finansowa. Nie kupowano usług ani nie uruchamiano zdalnych modeli.

## Dowody lokalne i bramka wydania

| Sprawdzenie | Stan |
|---|---|
| Python | PASS 285/285, 3 ostrzeżenia bibliotek |
| Node | PASS 24/24 |
| TypeScript, build, Ruff (E9,F63,F7,F82) | PASS |
| Benchmark chat | PASS 126/126 offline replay |
| Chromium + WebKit (320, 390, 430, 1440) | PASS 8 online oraz 8 offline po zatrzymaniu serwera |
| Pytanie referencyjne na odłączonych dostawcach | PASS 8/8 w osobnym teście czatu |
| CSS po kompilacji | PASS identyczny z bazowym; zmiany treści i przepływu danych bez nowej nawigacji |
| Aktualny CI Linux, Compose, Windows Python | PENDING potwierdzenie po wysłaniu zmian |
| Ollama, rzeczywiste API, iOS i RTX 3070 | BLOCKED brak urządzenia/modelu/konfiguracji w środowisku roboczym |
| Walidacja finansowa na niezależnych danych | NOT TESTED |

Podczas prac testy wykazały błąd wyodrębnienia zmiennej positions i współdzielenie limitu HTTP przez niezależne testy; usunięto te przyczyny. Limit aplikacji pozostaje bez zmian. WebKit zgłaszał błąd wewnętrzny przy sztucznym set_offline; końcowe próby odłączają rzeczywisty serwer, aby sprawdzić cache service workera.

**RELEASE_READY = nie.** Przyczyną są otwarte ścieżki integracyjne oraz brak pełnego odbioru realnej infrastruktury i niezależnej jakości finansowej. Odbiór kontrolowany nie zastępuje testu na urządzeniu właściciela. Wznowienie od najnowszego commitu develop i CI dla tego SHA, według macierzy. Gdy zabraknie dostępu do realnego środowiska, nie zmieniać statusów BLOCKED na PASS.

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
