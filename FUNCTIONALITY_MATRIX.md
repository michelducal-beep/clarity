# Clarity · macierz funkcjonalności
Stan techniczny 18.12.2026. Baza audytu bc768512b7c1496d2fce1b401ee1656d940b9514. Dotychczasowy plik o tej nazwie nie był dostępny. Macierz odtworzono z TASK_STATUS.md, CLARITY_1_0_READINESS.md, ENGINEERING_COMPLETION_REPORT.md, dokumentacji API, kodu i testów.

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
| Wiadomości i wpływ | P1 | 1/1/1/1/0 | 70% | 80% | Trwałe klastry i wersje, jedna kolejka lokalnej semantyki niezależna od portfela, źródła i hipotezy w UI; 150 kontrolowanych tytułów, 75 obliczeń ekspozycji. Realny Ollama, niezależna jakość i pokrycie źródeł otwarte. |
| Reakcje historyczne / Research Lab | P2 | 1/1/1/½/0 | 70% | 70% | Rzeczywisty silnik i test historyczny syntetyczny, analogie archiwum. Niepokrywające się analogie i append-only obserwacje; potrzebne niezależne dane. |
| Clarity AI | P0 | 1/1/1/1/0 | 70% | 80% | 126 przypadków regresyjnych, integracja czatu i zmiany portfela. Realna jakość, VRAM, RTX 3070 otwarte. |
| Centrum wiedzy i Factory | P1 | 1/1/1/½/0 | 70% | 70% | test_factory, test_knowledge; widok Integracje; zachowanie kolejności wersji i równoległych rewizji sprawdzone na SQLite i PostgreSQL. Produkcyjny zakres dostawców i pełny przebieg sprzętowy otwarte. |
| Alerty i Web Push | P2 | 1/1/1/½/0 | 70% | 70% | Wewnętrzne alerty i API push, testy delivery; brak pełnego połączenia aktualnego UI i odbioru iOS. |
| Trwałość, kopie, migracje | P0 | 1/1/1/1/0 | 70% | 80% | SQLite, kopia przeglądarki end-to-end, PostgreSQL backup/restore w CI 7291822. Test retencji poprawiony po błędzie Windows. |
| Diagnostyka i limity API | P1 | 1/1/1/½/0 | 70% | 70% | test_usage, test_live_doctor, status i wersja. Rzeczywiste limity, metryki GPU i dostawcy niepotwierdzeni. |
| Windows i uruchomienie | P0 | 1/1/1/½/0 | 60% | 70% | Skrypt uruchomienia, pełny CI Windows Python i frontend PASS dla d3bd808. Natywny live.ps1 -Mode Check PASS dla a8bb885, local_status=ok. Rzeczywisty serwer/Ollama pozostają do odbioru na urządzeniu właściciela. |
| CI / regresja i offline | P0 | 1/1/1/1/0 | 60% | 80% | Aktualny scenariusz PWA plus osobny test czatu. Linux/Compose i Windows PASS dla d3bd808 i 927a005. a8bb885: pełny Linux + Windows PASS, natywny launcher, Compose i PWA; przebieg 50301332202. Dwa wyścigi zegara Windows rozwiązane. |

## Ocena wydania

Technicznie gotowy do dalszego odbioru na develop. RELEASE_READY pozostaje otwarte do czasu potwierdzenia wszystkich istotnych testów, źródeł, modelu i sprzętu. Żaden procent nie jest dowodem jakości inwestycyjnej.
