# Instalacja, obsługa i odzyskiwanie

## Pierwsze uruchomienie

Zainstaluj lokalnie Git, Python 3.12 i Docker z wtyczką Compose v2 z obsługą --wait. Uruchom Docker. W terminalu wykonaj `git clone --branch develop https://github.com/michelducal-beep/clarity.git`, następnie `cd clarity`. Użytkownik istniejącej kopii powinien najpierw sprawdzić `git status` i zachować własne zmiany.

| Operacja w katalogu repozytorium | Windows PowerShell | Linux / macOS |
|---|---|---|
| Pierwsza konfiguracja i start | `.\setup.ps1` | `sh setup.sh` |
| Start po zmianie konfiguracji | `.\start.ps1` | `sh start.sh` |
| Diagnostyka | `.\doctor.ps1` | `sh doctor.sh` |
| Zatrzymanie | `.\stop.ps1` | `sh stop.sh` |

Skrypty wywołują jeden program `setup_demo.py`. Gdy polityka komputera nie pozwala uruchomić skryptu PowerShell, użyj bezpośrednio `py -3 setup_demo.py setup`. Zamiast setup możesz podać start, stop albo doctor. Nie obniżaj ustawień zabezpieczeń systemu. Instalator sprawdza narzędzia i port 8000, uzupełnia brakujące pola pliku backend/.env, generuje sekrety, buduje interfejs w kontenerze oraz uruchamia API i PostgreSQL. Nie instaluje systemowego oprogramowania. Node.js, Ollama i Tailscale na hoście są opcjonalne dla wariantu Docker. Polecenie `python setup_demo.py` bez argumentu przygotowuje samą konfigurację.

Otwórz http://127.0.0.1:8000. Na ekranie ⓘ wpisz wartość CLARITY_TOKEN z backend/.env. Dostęp jest wspólny dla jednej osoby. **Sprawdź połączenie** potwierdza autoryzację i bazę. **Odczytaj konfigurację** nie odpytuje dostawców. Testy usług mogą zużyć jednostki z Twoich limitów, również przy ponowieniach. Bez kluczy pozostaw harmonogram wyłączony. Dopiero po weryfikacji warunków danych ustaw NEWS_INTERVAL_MINUTES np. na 60.

## Diagnostyka

| Objaw | Sprawdzenie i działanie |
|---|---|
| Nie ma strony | Wykonaj doctor i `docker compose --env-file backend/.env ps`. Jeśli port zajmuje inny proces, ustal jego właściciela. |
| 401 | Wartość CLARITY_TOKEN wpisz ponownie po przeładowaniu, bez nazwy pola i bez prefiksu Bearer. |
| 403 lub Invalid host | Sprawdź dokładny adres, schemat i prywatną nazwę hosta. Nie dodawaj gwiazdki do dozwolonych domen. |
| 422 | Sprawdź strefę czasową, jednostki wag, kolizje symboli i format w /docs. |
| 429 | Poczekaj na odnowienie limitu. Sprawdź harmonogram i plan dostawcy. |
| 502/503 | Przejrzyj ⓘ oraz `docker compose --env-file backend/.env logs --tail 40 api`. Nie wysyłaj logów bez sprawdzenia, czy nie zawierają danych prywatnych. Dla Ollamy sprawdź nazwę i dostęp hosta z kontenera. |
| Stary wygląd | Zamknij wszystkie karty i aplikację z ekranu początkowego, połącz się z serwerem i uruchom ponownie. Nie usuwaj pamięci witryny bez kopii. |

## Kopie zapasowe

Serwer otrzymuje transakcje dopiero po ręcznym zapisaniu kopii. Dla każdego portfela wybierz **Portfel → Zapisz kopię na serwerze** i zachowaj dodatkowy eksport CSV. Chroń pliki kopii i konfigurację osobno. Kopie nie są szyfrowane przez aplikację. Przechowuj je na zabezpieczonym nośniku poza repozytorium.

```sh
python backend/maintenance.py pg-backup ../clarity-01.dump
python backend/maintenance.py pg-restore ../clarity-01.dump clarity_restore_01
```

Odtwarzaj tylko zaufany zrzut. Polecenie zakłada działający Compose i tworzy nową bazę o unikalnej nazwie rozpoczynającej się od clarity_restore_. Sprawdza tabele, pozostawia aplikację na dotychczasowej bazie. Aby użyć kopii w odrębnym lokalnym procesie, skonfiguruj DATABASE_URL do tej bazy. W Compose zmień samą końcową nazwę bazy w adresie usługi api w docker-compose.yml i uruchom start. Najpierw zatrzymaj zapisy, zachowaj oryginał. Dla SQLite z katalogu projektu użyj `python backend/maintenance.py sqlite-copy clarity.sqlite3 ../clarity-backup.sqlite3`. Do odtworzenia wybierz inną, wolną nazwę pliku oraz ustaw CLARITY_DB w procesie lokalnym. Nie wystawiaj bazy na zewnątrz.

Przed aktualizacją wykonaj kopię, zachowaj konfigurację i sprawdź `git status`. Przy czystym drzewie wykonaj `git switch develop`, `git pull --ff-only origin develop` i start. Sprawdź doctor. Nie stosuj `down -v`. Migracje są automatyczne przy otwarciu bazy. Powrót do starszej wersji wymaga zgodnej kopii sprzed migracji.

Podgląd retencji bez kasowania: `docker compose --env-file backend/.env exec -T api python maintenance.py retention --days 180`. Flaga `--apply` usuwa wyłącznie stare rewizje, dlatego użyj jej dopiero po kopii i kontroli liczby rekordów. Aktywne dane i kopie portfeli mają osobny cykl życia.

## Czy widzę aktualną wersję?

Wybierz **ⓘ → Wersja aplikacji → Sprawdź wersję serwera**. Pierwsze 12 znaków wskazuje bazowy commit, a druga część identyfikuje pliki interfejsu. Lokalna modyfikacja może mieć ten sam commit i inny identyfikator plików. Bez metadanych Git zobaczysz „lokalna”. Weryfikacja porównuje aktualnie otwarty ekran z plikiem version.json na tym samym serwerze. Nie pobiera zmian z GitHuba i nie czyści danych.

1. Porównaj kod z wynikiem `git rev-parse --short=12 HEAD` na komputerze. Po zmianie gałęzi wykonaj `python setup_demo.py start` i `python setup_demo.py doctor`. Instalator przekaże SHA do kompilacji bez kopiowania katalogu Git do obrazu.
2. Jeśli serwer jest nowszy, zapisz formularze, zamknij wszystkie karty oraz aplikację i ponownie otwórz stronę online. Ponownie podaj token.
3. Jeśli adres publiczny nadal pokazuje stary commit, sprawdź źródło konkretnego podglądu. Push na develop nie aktualizuje automatycznie strony produkcyjnej ani archiwalnego ZIP. Użyj artefaktu Clarity-PWA z właściwego przebiegu Actions lub lokalnego Compose.
