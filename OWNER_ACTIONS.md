# Odbiór Clarity 1.0 na Windows

Zachowaj istniejący `backend/.env`. Nie kopiuj tutaj ani do rozmowy żadnego tokenu. Pomiń kroki, które masz już zweryfikowane dla aktualnej wersji. Polecenia PowerShell wykonuj w głównym katalogu swojej kopii projektu.

## 1. Aktualizacja i sprawdzenie urządzenia

Potrzebna jest Twoja sesja Windows, żeby potwierdzić działanie PowerShell, lokalnych poświadczeń i Ollama. Jeżeli masz ważną bazę, zachowaj jej kopię i osobno zabezpiecz konfigurację przed aktualizacją. Zatrzymaj poprzedni proces Ctrl+C. Poniższy blok zatrzymuje się w razie lokalnych zmian. Próba odczytu zużywa limity API. Nie uruchamia generacji Claude.

```powershell
$ErrorActionPreference = 'Stop'
if (git status --porcelain) { throw 'Zachowaj swoje zmiany przed aktualizacją.' }
git switch develop
if ($LASTEXITCODE) { throw 'Nie udało się przełączyć gałęzi.' }
git pull --ff-only origin develop
if ($LASTEXITCODE) { throw 'Nie udało się pobrać zmian.' }
.\live.ps1 -Mode Probe
```

Oczekiwany wynik to `local_status=ok` oraz osobno `NVDA`, `BTC`, `valuation` i `risk` z wartością success. Druga próba używa tymczasowego SQLite i jej zapytania nie doliczają się do liczników głównej bazy. Metadane modelu potwierdzają tylko dostępność. Nie powtarzaj próby przy wyczerpanym limicie. Do pomocy technicznej wystarczą nazwa niedziałającej integracji, status i etap błędu. Raport lokalny jest w `.venv/live-diagnostic.json`. Przejrzyj go przed udostępnieniem.

## 2. Start i pierwsza kontrola

```powershell
.\live.ps1
```

Otwórz [Clarity](http://127.0.0.1:8000/) bez logowania na komputerze, na którym działa backend. W oddzielnym portfelu testowym sprawdź giełdę, walutę, godzinę notowania i wycenę względem rachunku. W Analizie uruchom porównanie Ledoit–Wolf, w Symulatorze sprawdź hipotezę, a w Clarity AI zadaj pytanie o wybrany portfel. Wpływ pokazuje archiwum, jeśli są kwalifikujące się wydarzenia i komplet cen. Nie wpisuj próbnych operacji do właściwego portfela.

W razie braków sprawdź [mapowanie ustawień](docs/live-setup.md). Jeśli masz już zainstalowany model, `ollama list` pozwala lokalnie sprawdzić jego tag. Model tekstowy wskazuje OLLAMA_MODEL. Model wizyjny nie jest obowiązkowy.

## 3. Opcjonalne usługi, tylko po weryfikacji warunków

- Claude pozostaje wyłączony bez `CLARITY_CLOUD_AI_ENABLED=1`. Ustaw lokalnie ANTHROPIC_MODEL i ANTHROPIC_API_KEY wyłącznie przy dostępie do wybranego modelu. Nie zakładamy dostępności konkretnej nazwy handlowej. Ceny z własnej umowy podaj jako CLARITY_CLAUDE_USD_INPUT_PER_MILLION i CLARITY_CLAUDE_USD_OUTPUT_PER_MILLION. Limity kwotowe to CLARITY_CLAUDE_USD_DAY oraz CLARITY_CLAUDE_USD_MONTH. Ustaw też limity operatora. Włącz CLARITY_SHARE_AGGREGATES tylko jeśli akceptujesz przesyłanie agregatów historycznych i publicznych odczytów FRED. Po restarcie `.\live.ps1 -Mode Check` sprawdzi aplikację bez generacji. Płatny test wymaga Twojej decyzji w interfejsie. Wystarczy status, bez treści rozmów.
- Harmonogram wymaga działającego komputera. Po sprawdzeniu planów ustaw LIVE_REFRESH_MINUTES od 15 i LIVE_MAX_ASSETS od 1 do 50. Oddzielne przełączniki LIVE_DAILY_ANALYSIS, LIVE_DAILY_MACRO, LIVE_DAILY_PROFILES przyjmują 1. Po restarcie sprawdź GET /live/jobs. Nie udostępniaj identyfikatorów aktywów z historii.
- Dla iPhone’a ustaw CLARITY_PRIVATE_HOST na własną nazwę urządzenia w tailnecie i CLARITY_VAPID_SUBJECT na swój kontakt w formacie mailto. Klucz VAPID generuje konfigurator. Zachowaj go przy aktualizacji. Uruchom serwer oraz w drugim terminalu `tailscale serve http://127.0.0.1:8000`. Sprawdź, że dostęp jest ograniczony do Twojego tailnetu. Otwórz prywatny adres HTTPS bez końcówki `/#live`, dodaj PWA na ekran początkowy i uruchom ją stamtąd. Rejestracja Web Push przez aktualny DemoApp wymaga dalszej integracji. Nie uznawaj doręczeń za zweryfikowane. Po kwalifikującym się zdarzeniu oczekuj ogólnego powiadomienia i sprawdź skrzynkę. Zweryfikuj wyłączenie. Przekaż tylko wynik doręczenia i wersję iOS. Nie wysyłaj adresu subskrypcji.
- Do walidacji finansowej potrzebne są historyczne zdarzenia z datami dostępności, ścieżkami i benchmarkiem oraz prawem do przetwarzania. [Format](API_CONTRACTS.md). Właściciel potwierdza licencję i zakres, a do oceny wystarczą zagregowane liczności i wyniki.

## 4. Eksploatacja i odzyskanie danych

| Polecenie | Wynik |
|---|---|
| `.\live.ps1 -Mode Stop` | Prośba o łagodne zatrzymanie serwera uruchomionego przez ten skrypt w tym katalogu. Poczekaj na zakończenie procesu. |
| `.\live.ps1 -Mode Diagnostics` | Kompilacja, kontrola lokalna i raport bez prób zewnętrznych. Podobnie działa Check. |
| `.\live.ps1 -Mode Update` | Tylko na develop, aktualizacja fast-forward oraz odświeżenie zależności i kontrola. |
| `.\live.ps1 -Mode Backup` | Ręczna kopia SQLite i suma kontrolna. |
| `.\live.ps1 -Mode Restore -Source 'C:\kopie\plik.sqlite3'` | Użyj własnej ścieżki z Backup. Plik .sha256 musi leżeć obok. Wynik trafia do nowego pliku restored-*.sqlite3. |

Automatyczne kopie SQLite powstają obok bazy w katalogu .clarity-backups. Pozostaje siedem ostatnich automatycznych kopii oraz ręczne. Zabezpiecz folder lokalnymi uprawnieniami i szyfrowaniem dysku. Zachowaj niezależną kopię poza komputerem. Po odtworzeniu zatrzymaj aplikację, ustaw CLARITY_DB na pełną ścieżkę nowego pliku, uruchom Check i porównaj historię. Powrót do poprzedniego CLARITY_DB nie wymaga usuwania danych. PostgreSQL ma [oddzielne procedury](docs/setup.md). Przekazuj wyłącznie wynik kontroli, nigdy kopię bazy, ścieżki użytkownika ani pliki konfiguracyjne.

## Połączenie poza komputerem

Najprostszy odbiór wykonaj przez prywatny HTTPS jak w punkcie dotyczącym iPhone’a. Nie wystawiaj portu 8000 na Internet. Jeżeli chcesz użyć [podglądu develop](https://clarity-git-develop-clarity-1cc0.vercel.app), zweryfikuj najpierw autorów i wersję buildu. Każdy przyszły build pod tym aliasem staje się zaufanym klientem. W `backend/.env` ustaw `CLARITY_PRIVATE_HOST` na własną nazwę hosta bez protokołu i `CLARITY_FRONTEND_ORIGIN=https://clarity-git-develop-clarity-1cc0.vercel.app`. Uruchom serwer ponownie. W ekranie połączenia wpisz własny adres HTTPS Tailscale. Jeśli przeglądarka blokuje sieć prywatną, skorzystaj z odnośnika do aplikacji bezpośrednio na tym serwerze. Puste CLARITY_FRONTEND_ORIGIN wyłącza zgodę po restarcie.

W panelu API v1 otwórz stan integracji. Testuj tylko usługi, do których masz dostęp. Dla Claude wymagane są włączona integracja i model. Test pobiera metadane. W Aktywach porównaj kalendarz i dywidendy z wyciągiem. Dzienny import ustawiaj dopiero po ocenie limitu, przez `LIVE_DAILY_ACTIONS=1` przy czynnym harmonogramie głównej księgi. Zatrzymaj import ustawiając 0. Nie przesyłaj kluczy, tokenu, adresów urządzeń ani bazy.

## Opcjonalne zbieranie reakcji

Wiadomości w zakładce Wpływ inicjują obserwacje. Przy kolejnych pobraniach aplikacja wykorzystuje zapisane historie. Aby harmonogram sam odświeżał potrzebne szeregi, ustaw LIVE_DAILY_REACTIONS=1 w backend/.env i uruchom ponownie aktywny harmonogram. Włącz wiadomości w Alertach do automatycznego pobierania. Opcja domyślnie wyłączona, bo odświeżenia zużywają limity. Sprawdź zadanie reactions w /live/jobs. Brak wyników w pierwszych dniach jest oczekiwany.

W przypadku rzeczywistego wydzielenia lub pełnej wymiany wybierz w Aktywach instrument otrzymany, następnie rodzaj operacji i pozycję źródłową. Sprawdź datę, ilość, identyfikator pozycji wyciągu i procent przenoszonego kosztu. Nie używaj tej ścieżki przy rozliczeniach mieszanych. Przed zatwierdzeniem porównaj podsumowanie z wyciągiem.

## Zasilanie wiedzy

Rozpocznij od [jednego bloku Windows](INTELLIGENCE_FACTORY_SETUP.md). Jeżeli masz już czynny serwer właściwej wersji, plan można zatwierdzić w panelu API v1 → Centrum wiedzy. Limit prób dobierz po sprawdzeniu warunków dostawców. Odbiór po zasileniu wykonaj według [scenariusza prezentacji](INVESTOR_DEMO_READINESS.md). Nie przesyłaj kluczy ani pliku .env.

