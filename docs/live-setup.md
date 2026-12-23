# Windows bez Dockera

[Aktualne tryby i jedno polecenie odbioru](../OWNER_ACTIONS.md). Jeśli używasz trybu Probe, pomiń osobne próby dostawców poniżej.

Zainstaluj Python 3.12 z venv oraz Node.js 22.13+ z npm. Otwórz PowerShell w katalogu repozytorium i uruchom jedno polecenie.

```powershell
.\live.ps1
```

Skrypt zakłada prywatne środowisko .venv, instaluje zależności projektu, sprawdza TypeScript i buduje PWA. Przy kolejnym uruchomieniu porównuje skróty plików zależności. Przygotowuje backend/.env przez istniejący konfigurator. Zachowuje wpisane sekrety, uzupełnia brakujące. Otwiera bazę, wykonuje migracje store.py, sprawdza działanie aplikacji w procesie i uruchamia serwer pod http://127.0.0.1:8000. Na komputerze z backendem otwórz http://127.0.0.1:8000/ bez logowania. Token serwerowy pozostaje wymagany dla klientów spoza tego lokalnego kontekstu. Widoczny portfel przeglądarki i prywatna księga API są rozdzielone. Zakończ przez Ctrl+C. Nie ma wymogu WSL, Dockera, wielu modeli ani administracyjnej zmiany polityki PowerShell.

| Polecenie | Skutek |
|---|---|
| `.\live.ps1 -CheckOnly` | Jak wyżej, bez nasłuchiwania i bez harmonogramu wiadomości. Wykonuje migracje i zapis raportu. Przy pierwszym użyciu potrzebuje internetu do pobrania zależności. |
| `.\live.ps1 -CheckOnly -Probe` | Dodatkowo próbuje odczytów źródeł z Centrum integracji i metadanych wybranego modelu Claude. Używa limitów dostawców. |
| `.\live.ps1 -Refresh` | Odświeża instalację zależności, następnie uruchamia serwer. |
| `python live_doctor.py --check-only --probe` | Odpowiednik dla aktywnego środowiska Python z zależnościami backend/requirements.txt. Można pominąć obie flagi. |

Przy pustym DATABASE_URL domyślną bazą jest clarity.sqlite3 w katalogu repozytorium. Dotychczasową bazę w innym miejscu wskaż w backend/.env jako CLARITY_DB z pełną ścieżką. Dla PostgreSQL ustaw DATABASE_URL. Przed aktualizacją zachowaj [kopię](setup.md). Aplikacja nie przenosi danych automatycznie między bazami. Sprawdź również zmienne odziedziczone z systemu, które mają pierwszeństwo. Jeżeli nie chcesz uruchamiać cyklicznych odczytów, ustaw NEWS_INTERVAL_MINUTES=0.

## Diagnostyka i granice testu

JSON ze stanem lokalnej aplikacji i testów znajdziesz w .venv/live-diagnostic.json. Dane z portfela, treści odpowiedzi dostawców, klucze i ścieżki do baz nie są kopiowane do raportu. W przypadku niepowodzenia przed uruchomieniem Pythona raport może pochodzić z wcześniejszego uruchomienia. Sprawdź pole utc.

- configured informuje wyłącznie o obecności konfiguracji. Wartość null oznacza źródło bez obowiązkowego klucza. not_tested oznacza brak próby sieciowej.
- metadata_verified potwierdza wpis w lokalnym katalogu Ollama lub odpowiedź [API modeli Anthropic](https://platform.claude.com/docs/en/api/http/models/retrieve). Test Claude wymaga CLARITY_CLOUD_AI_ENABLED=1, ANTHROPIC_API_KEY i ANTHROPIC_MODEL. Wysyła nazwę modelu w zapytaniu GET. Nie uruchamia generacji ani nie przekazuje wiadomości lub portfela.
- sample_verified oznacza zakończony test próbnego odczytu i kontrolę odpowiedzi dostawcy. Nie potwierdza uprawnień do wszystkich instrumentów ani opóźnienia notowań.
- local_api_with_auth weryfikuje obsługę health, pliku wersji interfejsu oraz odmowę i autoryzowany dostęp do statusu bazy przez ASGI. Pełny odbiór wymaga dodatkowo uruchomionej aplikacji na urządzeniu, sprawdzenia konkretnego symbolu i porównania wyniku z dostawcą. Wynik local_status dotyczy lokalnej części i nie gwarantuje działania opcjonalnych dostawców.
- failed_stage wskazuje etap awarii. Dla frontend sprawdź wersję Node, dostęp do npm i uprawnienia. Dla configuration skontroluj format backend/.env. Dla schema sprawdź połączenie z bazą. Dla smoke sprawdź aktualność zależności i CLARITY_TOKEN. Dla port_8000 sprawdź proces zajmujący port. Skrypt nie zatrzymuje obcych usług.

## Ścieżka odbioru USD

W PowerShell w katalogu istniejącej kopii z zachowanymi lokalnymi zmianami i kopią bazy wykonaj poniższe polecenia. W razie konfliktu Git zatrzymaj aktualizację i zachowaj własne pliki.

```powershell
git switch develop
git pull --ff-only origin develop
.\live.ps1 -CheckOnly
```

Wpisz lokalnie w `backend/.env` brakujące zmienne. Nie podawaj ich w rozmowie ani w repozytorium.

| Ustawienie | Co sprawdzić |
|---|---|
| TWELVE_DATA_API_KEY | Wyszukiwanie akcji i aktualna cena z MIC, walutą i znacznikiem czasu. Rynek zagraniczny może wymagać odrębnych uprawnień. |
| COINGECKO_API_KEY | Klucz Demo do api.coingecko.com. Katalog, cena, historia i profil używają trwałego identyfikatora monety. |
| EODHD_API_KEY | Historia skorygowana w USD i, jeśli potrzebne, dostęp do par FOREX. |
| MARKETAUX_API_KEY | Nagłówki anglojęzyczne, źródło, czas i identyfikatory podmiotów. Pokrycie konkretnej giełdy sprawdź na próbie. |
| SEC_USER_AGENT | Identyfikacja klienta i kontakt dla EDGAR. Odśwież katalog SEC w Integracjach. FRED DFF korzysta z istniejącego publicznego CSV. |
| OLLAMA_MODEL | Z `ollama list` wybierz dokładny tag lokalnego modelu tekstowego, np. `qwen3:8b` jeśli jest zainstalowany. Zostaw lokalny OLLAMA_URL. Drugi model nie jest potrzebny. |
| CLARITY_CLOUD_AI_ENABLED | Domyślnie 0. Tylko jeśli chcesz korzystać z Claude, podaj ANTHROPIC_API_KEY, ANTHROPIC_MODEL, ustaw limity i włącz wartość 1. Analiza w widoku USD wymaga dodatkowego potwierdzenia konkretnego wysłania. |
| CLARITY_CHAT_PROVIDER | Domyślnie `ollama`. Wybór `anthropic` dotyczy interaktywnego Clarity AI na localhost. [Konfiguracja eksperymentu i powrót do Ollama](claude-chat-experiment.md). |

Dodatkowe odczyty poniżej zużywają limity. Pierwsze polecenie sprawdza integracje. Drugie korzysta z odrębnej, tymczasowej bazy SQLite. Odczytuje ceny NVDA i BTC, zapisuje próbne zakupy w tej bazie i sprawdza dostęp do wspólnej historii. Brak kompletu danych daje niezerowy kod wyjścia. Próba ma własne liczniki, więc jej wywołań nie zobaczysz w głównej bazie. Uruchom ją jednorazowo po sprawdzeniu dostępnego limitu.

```powershell
.\live.ps1 -CheckOnly -Probe
.\.venv\Scripts\python.exe tests\probe_market.py --probe
.\live.ps1
```

Otwórz [Clarity](http://127.0.0.1:8000/) i utwórz osobny portfel testowy w Portfel → Pozycje. Zweryfikuj źródło i czas notowań. W Analizie uruchom porównanie Ledoit–Wolf. W Clarity AI zadaj pytanie o widoczne pozycje. Wpływ czyta archiwum, a istniejący harmonogram i narzędzia backendu odpowiadają za jego zasilanie. Nie wpisuj próbnych operacji do właściwego portfela.

## Limity i odświeżanie

`LIVE_REFRESH_MINUTES=0` oraz `LIVE_MAX_ASSETS=0` wyłączają harmonogram USD. Włącz go po sprawdzeniu limitów, ustawiając interwał co najmniej 15 minut oraz limit 1–50 instrumentów. Jeden proces obsługuje księgę main. Przekroczenie liczby aktywów pomija cały cykl. Przy poprawnej wycenie harmonogram pobiera nagłówki, jeśli włączono alerty lub ustawiono LIVE_MONITOR_NEWS=1 w backend/.env. Druga opcja pozwala pobierać wiadomości bez powiadomień. Po zmianie uruchom serwer ponownie. Weryfikuj limity Marketaux. Nie wywołuje AI.

Dostawcy obsługiwani przez transport.py i generacja Claude mają zmienne `CLARITY_<NAZWA>_DAY_LIMIT` i `CLARITY_<NAZWA>_MONTH_LIMIT`. Nazwy to TWELVE_DATA, COINGECKO, EODHD, MARKETAUX, SEC, FRED, FED, ECB, GLEIF, STATE_STREET i CLAUDE. Puste ustawienie pomija dodatkowy limit. 0 blokuje nowe połączenia. Wartość niepoprawna blokuje ruch danego źródła. Zrestartuj aplikację po zmianie. Każde ponowienie zużywa próbę, trafienie w cache jej nie zużywa. Liczniki dotyczą jednej bazy. Nie obejmują innych instalacji, odczytu metadanych Claude ani niezależnych narzędzi dostawcy. Żądanie może zużyć wiele jednostek planu. Ustaw też limity po stronie dostawcy.


## Odbiór gałęzi naprawczej

Przed przełączeniem skopiuj katalog i bazę, zachowaj prywatny plik `backend/.env` oraz eksport portfela. Weryfikuj gałąź na osobnej kopii i bazie testowej. W PowerShell można nadpisać ustawienia tylko dla uruchamianego procesu (bez zmiany istniejących sekretów):

```powershell
$env:NEWS_INTERVAL_MINUTES = '30'
$env:CLARITY_CHAT_PROVIDER = 'anthropic'
$env:CLARITY_CLOUD_AI_ENABLED = '1'
.\live.ps1
```

Wymagany jest lokalnie skonfigurowany model i limity Anthropic zgodnie z [instrukcją](claude-chat-experiment.md). Ustaw również `OLLAMA_MODEL` na zainstalowany tag Qwen z `ollama list` — harmonogram i worker News używają lokalnego modelu niezależnie od dostawcy czatu. Jeżeli istniejące `NEWS_INTERVAL_MINUTES=0`, launcher celowo nie zmieni tego ustawienia; 0 nadal oznacza wyłączenie. Nowa instalacja domyślnie odpyta źródła co 30 minut. Odczyty zużywają limity dostawców.

W `GET /news/schedule` sprawdź scheduler, licznik kolejki oraz pokrycie źródeł. W `POST /live/dashboard-news` odrębne `items` i `unassessed_items` rozróżniają ocenione wiadomości i kandydatów wymagających analizy. Na Start wyświetlane są pierwsze publikacje i rzeczywiste zmiany treści z ostatniej doby; starsze wiadomości z siedmiodniowego okna pozostają w archiwum. Brak danych nie jest równoważny brakowi ważnych wydarzeń.

`diagnostics.selected_provider=anthropic` to wybór konfiguracji, nie dowód generacji. Sprawdź również `diagnostics.inference`, faktyczny identyfikator modelu i odpowiedź dostawców. Cloud nie przyjmuje prywatnych pozycji ani historii transakcji; pytania wymagające danych portfela wymagają jawnego przełączenia do lokalnego trybu. Nie ma automatycznego fallbacku generacji do Ollama przy błędzie Anthropic.
