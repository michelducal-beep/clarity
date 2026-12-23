# Uruchomienie na Windows

Wymagane Git, Python 3.12 i Node.js zgodnie z [instalacją](docs/live-setup.md). Wykonaj w katalogu repozytorium po zatrzymaniu starego procesu. Zachowaj istniejący backend/.env. Sprawdź limity u dostawców. Pierwsze uruchomienie może instalować zależności.

```powershell
$ErrorActionPreference = 'Stop'
if (git status --porcelain) { throw 'Zachowaj zmiany lokalne przed aktualizacją.' }
git switch develop
if ($LASTEXITCODE) { throw 'Brak develop' }
.\intelligence.ps1 -Mode Update
.\intelligence.ps1 -Mode Initialize -Seed -Limit 130 -Budget 30 -Years 1 -Macro -News
```

Initialize uruchamia lokalny serwer, jeśli nie działa. Zobaczysz plan. Dopiero wpisanie START uruchamia zadania. Budżet 30 oznacza konserwatywny pilotaż, nie wystarczy do pobrania kompletnej listy. Zmień zakres przed zatwierdzeniem według uprawnień. Budżet liczy próby HTTP w kolejce, nie pieniądze, kredyty dostawcy ani inne procesy. Zwykłe limity obowiązują równolegle. Do pracy bez dodatkowych wywołań użyj Budget 0 bez Seed i wybierz istniejący katalog. Zapytania diagnostyczne Probe są odrębne.

Połącz się z http://127.0.0.1:8000 i rozwiń API v1 → Centrum wiedzy. Wybierz Odśwież raport. Nie wysyłaj raportu bez przeglądu, może zawierać identyfikatory instrumentów. Plan, Status, Validate i Report wymagają czynnego serwera. Pause czeka na zakończenie bieżącej jednostki. Resume może ponownie uruchomić serwer. Cancel kończy kolejkę bez kasowania kart. Stop zatrzymuje lokalny proces. Update aktualizuje kod. Check, Probe, Backup i Restore korzystają z live.ps1. Restore wymaga -Source i oddzielnego pliku zgodnie z [procedurą](OWNER_ACTIONS.md). Report zapisuje .venv/intelligence-report.json.

W pliku środowiska można podać CLARITY_EQUITIES i CLARITY_COINS jako listy rozdzielone spacjami. Pierwsza zawiera tickery SEC, druga identyfikatory CoinGecko. Po zmianie zrestartuj serwer. Limit jednego planu to 500 instrumentów. Kolejne partie można dodawać po identyfikatorach z wyszukiwarki Live. Windows i GPU wymagają odbioru na urządzeniu.

Wybierz opcjonalnie -Cycles 7 -IntervalHours 24 przy Initialize dla maksymalnie siedmiu przebiegów, z dobą przerwy po zakończeniu każdego. Limit Budget jest wspólny dla nich wszystkich. Po wyłączeniu komputera kolejka czeka na ponowny start serwera. Pause i Resume zachowują termin. Cancel wycofuje pozostałe cykle.
