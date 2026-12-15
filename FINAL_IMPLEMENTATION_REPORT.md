# Clarity Financial Intelligence · raport z 15 grudnia 2026

**Stan całości — PARTIALLY IMPLEMENTED.** Wersja develop jest gotowa do lokalnego odbioru obiegu USD. Nie potwierdzono wszystkich 21 kryteriów w rzeczywistej sesji. Bez scalenia do main, wdrożenia produkcyjnego i zakupu usług.

[Uruchomienie, klucze i diagnostyka](docs/live-setup.md) · [Pełna lista tras, pola, jednostki i błędy](docs/LIVE_API.md) · [Historia projektu](TASK_STATUS.md)

## Co działa i jakie są granice

| Zakres wymagań | Status | Dowód lub brak |
|---|---|---|
| 1–9, aplikacja, wyszukiwanie, ceny i księgowość | IMPLEMENTED AND VERIFIED | Lokalnie z kontrolowanymi odpowiedziami. Oddzielny widok USD, akcje i kryptowaluty, wybór giełdy i źródła, gotówka, dywidendy, prowizje, zakupy i sprzedaże. Brak danych nie uruchamia cen demo. |
| 6–8, instalacja Windows i zewnętrzne źródła | IMPLEMENTED — LOCAL VERIFICATION REQUIRED | Skrypty, autoryzacja i kontrola próbek. Potrzebne uruchomienie na docelowym komputerze i weryfikacja uprawnień do konkretnych instrumentów. |
| 10–12, historia, dane fundamentalne, profile | PARTIALLY IMPLEMENTED | Serie USD, cache, uzupełnianie historii, kontrola rewizji, roczne US-GAAP SEC i dane CoinGecko. Brak pełnego pokrycia globalnego, ciągłej historii danych znanych na daną datę i automatycznego kalendarza wyników. |
| 13–16, stres, analogie i wpływ | PARTIALLY IMPLEMENTED | Rangi cenowe, wykresy, nagłówki, datowane relacje, ekspozycja bezpośrednia i pośrednia, dwa scenariusze jakościowe dla obsługiwanych kategorii. Zdarzenia porównawcze wymagają importu. Brak niezależnego pomiaru emocji inwestorów. |
| 17–20, ryzyko, koncentracja i symulacja | IMPLEMENTED AND VERIFIED | Sprawdzono matematykę, wspólne daty, wagi, delty, niedostępność historii i test koncentracji. Ekran wyjaśnia skalę. Nie ma automatycznego rankingu całego rynku. |
| 21–24, Qwen i Claude | IMPLEMENTED — LOCAL VERIFICATION REQUIRED | Kontekst działa bez generowania tekstu. Lokalne streszczenie przez Ollama, rozszerzenie Claude na żądanie z potwierdzeniem. Sprawdzone struktura, awarie i odrzucanie części niepopartych twierdzeń na atrapach. |
| 25–26, Research Lab | PARTIALLY IMPLEMENTED | Zachowany import, analizy kroczące i opis zdarzeń. Brak pełnego rejestru prognoz z późniejszym automatycznym rozliczeniem wszystkich horyzontów. |
| Ocena skuteczności poza próbą | BLOCKED | Potrzebne licencjonowane szeregi wraz z wycofanymi instrumentami, datami dostępności, rewizjami i niezależnym zbiorem opisanych zdarzeń. |
| 27, alerty wewnętrzne | IMPLEMENTED AND VERIFIED | Reguły, skrzynka, odczyt, kontrola wieku, grupowanie, próg, limit, cisza UTC. Ważność opiera się na ekspozycji i jakości relacji. Pilność nie jest estymowana. |
| Nadawca Web Push i dostarczenie na iPhone | NOT IMPLEMENTED | Istnieją odbiornik i adapter PWA. Brakuje serwera wysyłki, obsługi wygasłych subskrypcji i testu fizycznego urządzenia. Potrzebny prywatny HTTPS, para VAPID, zgoda i instalacja PWA. |
| 28–32, limity, API, testy i diagnostyka | PARTIALLY IMPLEMENTED | Liczniki UTC i blokady przed żądaniem, tokeny Claude, kontrakt, testy i diagnostyka. Brak pełnego przeliczenia jednostek każdego planu na pieniądze oraz zewnętrznego audytu. |

## Architektura i decyzje

React przełącza osobną księgę przez `/#live`. Stare zapisy pozostają dostępne. Serwer FastAPI używa autoryzowanych tras `/live` oraz dotychczasowej bazy SQLite lub PostgreSQL w wersji schematu 2. Rozdzielono przestrzenie rejestru, notowań, transakcji, historii, NAV, cech, profili, wiadomości i alertów. Katalog łączy dotychczasowe identyfikatory z MIC i tickerem albo identyfikatorem CoinGecko. Gdy źródło zwraca starszą cenę lub błąd, poprzedni rekord zachowuje ostrzeżenie. Ceny z transakcji nie zastępują notowań.

Klucze są lokalne. Zapytania do rynku używają kontrolowanej listy hostów. Współdzielony token upoważnia do całej bazy. Serwer uruchamiaj na loopback, a zdalny dostęp ogranicz do prywatnego [środowiska](docs/setup.md). Nie publikuj bazy ani kopii. Walidacja wejścia, parametry SQL, blokady zapisu i testy odmowy dostępu ograniczają ryzyko. Teksty ze źródeł i AI pozostają niezaufane. Kontrola identyfikatorów i liczb nie potwierdza prawdziwości wypowiedzi. W ścieżce USD do Claude trafia ograniczony opis zdarzenia i publiczne identyfikatory bez wag i transakcji. Zawężenie kontekstu ogranicza szczegółowość interpretacji.

## Metody i interpretacja

- Księga odtwarza operacje chronologicznie w Decimal. Koszt średni obejmuje prowizję kupna. Sprzedaż rozlicza proporcjonalną część kosztu i wpływy netto. Brakującą kwotę kupna traktujemy jako wpłatę. Wypłata wymaga gotówki. Wycena jest w USD. Kurs wykonania podaje użytkownik. Poprzednie zamknięcie FX służy do porównania.
- TWR łączy okresy rozdzielone przepływami, o ile znane są potrzebne wyceny. XIRR rozwiązuje równanie wartości bieżącej na bazie ACT/365 dla jednoznacznego układu znaków. Braki zwracają null. Wykres NAV zawiera przepływy. Historia rozpoczyna się od zapisanych wycen. Brak automatycznej korekty jednostek po splitach, rachunku podatkowego i pełnej obsługi zdarzeń korporacyjnych.
- Analiza dotyczy aktywów bez gotówki, do 50 pozycji. Historia do 365 dni, co najmniej 60 wspólnych zwrotów, maksymalna przerwa 10 dni. Roczna skala wynosi 365 dla samych kryptowalut, inaczej 252. Daty wspólne nie eliminują różnic godzin handlu. Historia ryzyka wymaga USD. Notowanie z konwersją FX nie zapewnia historii USD.
- Zmienność korzysta z estymatora Ledoit–Wolfa. Wkłady Eulera opisują wpływ na zmienność. Osobno liczone są HHI, liczba efektywnych pozycji, PCA, korelacje Pearsona, strata ogonowa i obsunięcie. Symulacja utrzymuje stałe wagi na wspólnych datach i pomija koszty, podatki i poślizg. Test koncentracji przesuwa maksymalnie 5 punktów procentowych z największej pozycji na pozostałe po równo, do poziomu równej wagi lidera.
- Dywersyfikacja to 100 razy jeden minus średnia bezwzględnych korelacji ważonych iloczynami wag z przekątną. Pełna próba ma 70% wagi, sesje spadkowe 30% przy co najmniej 20 takich sesjach i poprawnej macierzy. Inaczej dostępna pełna próba ma 100%. Silną ujemną korelację wskaźnik też traktuje jako zależność. Nie wyznacza bezpiecznego progu.
- Stres portfela to ranga ujemnych wahań z 21 sesji. Sentyment cenowy uśrednia rangi momentum, obsunięcia i odwrotności stresu. Odrębny stres instrumentu korzysta z 20 sesji zmienności i obsunięcia oraz 5 sesji strat na tle wcześniejszych 252 obserwacji. Analogie dobierają wynik w odległości do 10 punktów, bez nakładania okresów wyniku. Dopiero 10 przykładów pozwala wyświetlić medianę. Analogie wiadomości są osobnym badaniem nadwyżek nad benchmarkiem.
- Walidacja finansowa musi objąć wektory wag, dywersyfikację w kryzysach, zmianę reżimów, koszty, różnice kalendarzy, waluty, rewizje SEC, selekcję zdarzeń i odporność na błędy mapowania. Porównaj wyniki z niezależnym wyciągiem i benchmarkiem. Nie ma potwierdzonej trafności prognostycznej.

## Testy i wydajność

Lokalnie Linux i Python 3.12. Pełne `python -m pytest -q` w backend obejmuje także dwa pliki testowe obok modułów. **134 zaliczone**, dwie przestrogi o wycofywanych interfejsach pytest i Starlette/httpx. Ruff w zakresie CI, TypeScript, kompilacja oraz **20 testów Node** przeszły. Na SQLite przeszło osiem konfiguracji Chromium i WebKit przy 320, 390, 430 i 1440 px. Przy 390 px oba silniki przeszły zapis NVDA, wycenę, brak wystarczającej próby stresu, ryzyko, symulację BTC, wiadomość, reakcje historyczne, limity i alerty. Odpowiedzi rynkowe były kontrolowane.

Na PostgreSQL przeszło osiem konfiguracji przed ostatnim podłączeniem analogii stresu. W jednej wcześniejszej próbie przebudowa w trakcie testu spowodowała wykrycie rozbieżności wersji. Ponowienie na niezmienionym pakiecie zakończyło się poprawnie. Testy limitów dopuściły 3 z 16 współbieżnych prób przy limicie 3. Wcześniejszy [przebieg CI](https://github.com/michelducal-beep/clarity/actions/runs/49387688021) zakończył się sukcesem. [Kontrola kodu z analogiami](https://github.com/michelducal-beep/clarity/actions/runs/49508190964) zakończyła się sukcesem, w tym audyt zależności, przeglądarki, Compose oraz kopia i odtworzenie PostgreSQL.

Pomiar `tests/benchmark_live.py` na syntetycznych 252 zwrotach, 20 powtórzeń po rozgrzewce, jeden wątek OpenBLAS. Dla 10 aktywów mediana 82,0 ms i p95 94,7 ms. Dla 20 aktywów mediana 143,1 ms i p95 151,7 ms. Pomiar obejmuje compute i wariant koncentracji. Pomija sieć, bazę, generację AI i odrębne analogie. Wyniki nie opisują wydajności docelowego Windows.

## Odbiór i koszty

1. Zachowaj kopię bazy. Wykonaj [instrukcję Windows](docs/live-setup.md) od `.\live.ps1 -CheckOnly`. Wpisz brakujące ustawienia w backend/.env. Dostawcy i zakres planów pozostają do sprawdzenia.
2. Uruchom diagnostykę z `-Probe` i próbę `tests/probe_market.py --probe` w lokalnym środowisku wirtualnym. Próbna baza jest usuwana. Żądania zużywają zewnętrzny limit. Bez modelu nadal można używać wyceny, obliczeń i kontekstu.
3. Uruchom `.\live.ps1`. W [widoku USD](http://127.0.0.1:8000/#live) porównaj źródło, czas, walutę, wartość i koszt z rachunkiem. Sprawdź Qwen, opcjonalnie Claude po zgodzie. Dostarcz licencjonowane zdarzenia [Research Lab](docs/research.md).
4. Cena API i tokenów jest nieznana. Ustaw limity w aplikacji i u dostawcy przed włączeniem cykli. Liczniki mierzą próby w jednej bazie. Nie obejmują pozostałych klientów. Koszty mogą powstać także przy odrzuconej treści AI. Ustawienia harmonogramu i chmury domyślnie wyłączone.

## Zmienione pliki od d39bca8

Uwzględniono także równoległe zmiany autora modułów stresu, które włączono do widoku USD.

- Backend w `backend/` — `main.py`, `transport.py`, `usage.py`, `claude_analysis.py`, `live.py`, `live_market.py`, `live_book.py`, `live_features.py`, `live_profiles.py`, `live_context.py`, `market_stress.py`, `stress_analogues.py`, `stress_context.py` i `.env.example`.
- Testy w `backend/` — `test_market_stress.py`, `test_stress_context.py`. W `backend/tests/` — `test_live.py`, `test_live_book.py`, `test_live_context.py`, `test_live_doctor.py`, `test_live_features.py`, `test_live_profiles.py` i `test_usage.py`.
- Frontend oraz kontrola w `src/` i `tests/` — `app.tsx`, `Live.tsx`, `live.css`, `browser.py`, `benchmark_live.py` i `probe_market.py`.
- Start i materiały — `live.ps1`, `live_doctor.py`, `README.md`, `TASK_STATUS.md`, `FINAL_INTEGRATION_CHECKLIST.md`, `FINAL_IMPLEMENTATION_REPORT.md`, `docs/live-setup.md` i `docs/LIVE_API.md`.
