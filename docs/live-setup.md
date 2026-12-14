# Windows bez Dockera

Zainstaluj Python 3.12 z venv oraz Node.js 22.13+ z npm. Otwórz PowerShell w katalogu repozytorium i uruchom jedno polecenie.

```powershell
.\live.ps1
```

Skrypt zakłada prywatne środowisko .venv, instaluje zależności projektu, sprawdza TypeScript i buduje PWA. Przy kolejnym uruchomieniu porównuje skróty plików zależności. Przygotowuje backend/.env przez istniejący konfigurator. Zachowuje wpisane sekrety, uzupełnia brakujące. Otwiera bazę, wykonuje migracje store.py, sprawdza działanie aplikacji w procesie i uruchamia serwer pod http://127.0.0.1:8000. W ⓘ użyj wartości CLARITY_TOKEN z backend/.env. Zakończ przez Ctrl+C. Nie ma wymogu WSL, Dockera, wielu modeli ani administracyjnej zmiany polityki PowerShell.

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
