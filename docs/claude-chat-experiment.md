# Lokalny eksperyment Clarity AI z Claude

Ustawienia dotyczą procesu uruchomionego z bieżącego PowerShella. Uruchom polecenia w katalogu repozytorium i zatrzymaj poprzednią instancję przez Ctrl+C w jej konsoli albo przez `New-Item .venv/stop-request -ItemType File -Force`. Po zmianie dostawcy poczekaj na zatrzymanie portu 8000 przed ponownym startem.

Jeśli klucz jest już w lokalnym `backend/.env`, launcher go wczyta. W przeciwnym razie użyj wejścia maskowanego. Polecenie nie zapisuje klucza do pliku ani historii wejścia.

```powershell
$claudeSecret = Read-Host 'Klucz Anthropic' -AsSecureString
$env:ANTHROPIC_API_KEY = [System.Net.NetworkCredential]::new('', $claudeSecret).Password
Remove-Variable claudeSecret
```

Wprowadź limity zatwierdzone dla tego testu. Oba okresy liczą się według UTC i współdzielą lokalny rejestr z pozostałymi jawnie autoryzowanymi wywołaniami Claude. Wprowadź stawki zweryfikowane dla konkretnego modelu na swoim koncie. Nie zakładaj poprawności nazwy marketingowej ani stawek.

```powershell
$env:ANTHROPIC_MODEL = Read-Host 'Dokładny dostępny identyfikator Sonnet'
$env:CLARITY_CLOUD_AI_ENABLED = '1'
$env:CLARITY_CLAUDE_USD_INPUT_PER_MILLION = Read-Host 'USD za milion tokenów wejścia'
$env:CLARITY_CLAUDE_USD_OUTPUT_PER_MILLION = Read-Host 'USD za milion tokenów wyjścia'
$env:CLARITY_CLAUDE_USD_DAY = Read-Host 'Zatwierdzony dzienny limit USD'
$env:CLARITY_CLAUDE_USD_MONTH = Read-Host 'Zatwierdzony miesięczny limit USD'
$env:CLARITY_CLAUDE_DAY_LIMIT = Read-Host 'Zatwierdzony dzienny limit wywołań'
$env:CLARITY_CLAUDE_MONTH_LIMIT = Read-Host 'Zatwierdzony miesięczny limit wywołań'
$env:CLARITY_CHAT_PROVIDER = 'anthropic'
.\.venv\Scripts\python.exe live_doctor.py
```

W `http://127.0.0.1:8000/` otwórz Clarity AI i zadaj pytanie o publiczną spółkę lub gospodarkę. W narzędziach programistycznych przeglądarki otwórz odpowiedź żądania `POST /live/chat`. `diagnostics.selected_provider` wskazuje wybraną konfigurację. Rzeczywiste wnioskowanie potwierdza wpis `diagnostics.inference` z `api_invoked: true`, `response_model` i zliczonymi tokenami. `diagnostics.outcome` pokazuje wynik walidacji odpowiedzi. Samo notowanie może być zwrócone deterministycznie, bez wywołania modelu. Claude pracuje na publicznym zakresie. Pytania o prywatny portfel korzystają z Ollama po przełączeniu konfiguracji.

`CLARITY_CHAT_TOOL_SELECTION=1` włącza dodatkowy, ograniczony wybór publicznych narzędzi po zebraniu podstawowych dowodów. Wartość domyślna to `1` dla Claude i `0` dla Ollama. Przy porównywaniu wyboru narzędzi w obu modelach użyj `1` dla obu sesji.

Przełączenie na Ollama po zatrzymaniu instancji:

```powershell
$env:CLARITY_CHAT_PROVIDER = 'ollama'
.\.venv\Scripts\python.exe live_doctor.py
```

Ponowna aktywacja Claude po zatrzymaniu instancji, w tej samej sesji PowerShell z nadal obowiązującymi limitami:

```powershell
$env:CLARITY_CHAT_PROVIDER = 'anthropic'
.\.venv\Scripts\python.exe live_doctor.py
```
