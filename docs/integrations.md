# Integracje prywatnego demo

Zacznij od [uruchomienia aplikacji](../README.md). Plik `backend/.env.example` zawiera nazwy ustawień. `python setup_demo.py` tworzy lokalny `backend/.env` i generuje brakujący token oraz hasło. Nie umieszczaj tych wartości w GitHubie, czacie, kodzie frontendu ani pliku statycznym.

Po zmianie ustawień uruchom ponownie proces Uvicorn lub wykonaj `docker compose --env-file backend/.env up -d --wait --build`. **ⓘ → Sprawdź połączenie** pokazuje dostępność bazy i obecność konfiguracji. Dopiero wywołanie danej funkcji sprawdza uprawnienia u dostawcy.

| Pole w backend/.env | Miejsce i zakres |
|---|---|
| CLARITY_TOKEN | Jedyny token wklejany do interfejsu w sekcji ⓘ. Minimum 32 znaki. Jeden użytkownik, wspólny dostęp do historii wszystkich ksiąg. |
| POSTGRES_PASSWORD | Generowane lokalnie. Baza Compose działa tylko w sieci kontenerów. |
| DATABASE_URL | Zostaw puste dla SQLite poza Dockerem. Compose ustawia adres automatycznie. |
| EODHD_API_KEY | Analiza → Historia EODHD. Wymaga dostępu do serii instrumentów i USDPLN.FOREX lub EURPLN.FOREX. Mapowanie w backend/registry.json. |
| TWELVE_DATA_API_KEY | Integracje → Pobierz ceny USD. Grupowe zapytanie dla AAPL, NVDA, SPY i GLD. Sprawdź obsługę zapytań zbiorczych w swojej licencji. |
| COINGECKO_API_KEY | Ten sam przycisk. Klucz Demo API dla BTC/USD. Czas przy cenie oznacza odpowiedź aplikacji, możliwy cache do 5 min. |
| MARKETAUX_API_KEY | Wpływ → Marketaux. Angielskie nagłówki, źródła i daty. |
| SEC_USER_AGENT | Identyfikator zgodny z zasadami SEC, zawierający prawdziwe dane kontaktowe. Odświeża osobny rejestr na serwerze. |
| OLLAMA_MODEL | Dokładna nazwa z lokalnego `ollama list`. |
| OLLAMA_URL | Lokalnie `http://127.0.0.1:11434`. Compose nadpisuje adresem `http://host.docker.internal:11434`. |

Kanały ECB RSS i FRED DFF wymagają internetu i tokenu prywatnego API, bez dodatkowych kluczy w aplikacji. Błąd usługi nie uruchamia zamiany danych na symulowane. Sprawdź prawa do przechowywania, przetwarzania i prezentacji danych przed podłączeniem dostawcy. Nie używaj komercyjnie bez odpowiednich licencji.

## Ollama

Zainstaluj lokalnie Ollama. Po sprawdzeniu dostępnej pamięci i warunków modelu możesz wybrać np. `ollama pull qwen2.5:3b`. Uruchom usługę, sprawdź `ollama list` i wpisz `OLLAMA_MODEL=qwen2.5:3b`, jeśli to dokładnie zainstalowany model. Gdy kontener nie ma dostępu do usługi na komputerze, skorzystaj z wariantu bez Dockera. Nie otwieraj portu modelu w internecie.

We Wpływie wybierz nagłówek lub wklej własny tekst, np. `NVDA reports quarterly results.`, po czym uruchom analizę. Połączenie z modelem pomija systemowe proxy. Model dostaje lokalne dopasowania rejestru i najwyżej trzy nagłówki o wspólnych słowach. Wynik wymaga cytatu obecnego w tekście oraz zgodności wymienionych symboli. To kontrola struktury i pochodzenia cytatu. Streszczenie nadal wymaga weryfikacji. Wynik modelu nie tworzy zweryfikowanych relacji i nie zmienia wag portfela.

## Dane badawcze

W **ⓘ → Import danych badawczych** wybierz typ i plik JSON do 10 MB. Poniższe wartości pokazują strukturę. Nie importuj przykładów jako rzeczywistych dowodów. Pole `verified` ustawiaj na `true` dopiero po samodzielnym potwierdzeniu źródła, daty dostępności i licencji. Import o tym samym kluczu aktualizuje rekord. Wszystkie czasy podawaj ze strefą.

### Relacje aktywów

Lista dla `POST /graph`. Pole source może oznaczać ticker lub frazę występującą w nagłówku, w tym nazwę branży, regionu, waluty, kontrahenta lub czynnika makro. Do analizy portfela demo użyj jako celu jednego z sześciu instrumentów. Klucz składa się ze źródła, celu, relacji i chwili obserwacji.

```json
[{"source":"nazwa czynnika","target":"SPY","relationship":"opis ekspozycji","evidence":"adres i fragment dokumentu","observed_at":"2025-01-10T12:00:00Z","verified":false}]
```

### Skład ETF

Jeden obiekt na fundusz dla `POST /holdings`. Suma wag do 1. Dla niepełnego składu wpisz `"partial":true`. Nieznaną część pozostaw bez przypisania. Stosuj te same identyfikatory dla wspólnych pozycji, a dla aktywów demonstracyjnych ich ticker. Aby sprawdzić pokrycie, wczytaj osobno SPY i VWCE na tę samą datę UTC. Przy analizie nagłówka liczy się ostatni skład dostępny przed publikacją. Do aktualizacji użyj identycznego oznaczenia chwili.

```json
{"fund":"SPY","weights":{"AAPL":0.4,"NVDA":0.6},"evidence":"źródło pełnego składu","observed_at":"2025-01-10T12:00:00Z","verified":false}
```

### Wyniki wydarzeń

Lista dla `POST /outcomes`. Indeks 0 oznacza stopy i SPY względem VWCE, 1 wyniki NVDA względem SPY, 2 płynność BTC względem SPY. Wprowadź proste zwroty dziesiętne w jednej walucie za pięć wspólnych sesji po pierwszym zamknięciu po publikacji. Kontrolę kalendarzy i jakości źródeł wykonaj przed importem. Jedna obserwacja na kategorię i dzień UTC. Aplikacja odejmuje benchmark oraz pomija wyniki niedostępne przed datą analizy.

```json
[{"index":1,"observed_at":"2025-01-10T12:00:00Z","outcome_date":"2025-01-17","asset_return":0.01,"benchmark_return":0.005,"evidence":"źródło zdarzenia i notowań","verified":false}]
```

## Granice dostępu

Przeznaczeniem jest prywatny komputer. Połączenie lokalne z tokenem nie zapewnia izolacji kont. Ceny, nagłówki i kopie pozostają w bazie bez automatycznego usuwania. Nie wysyłaj danych wrażliwych. Publiczny hosting backendu wymaga oddzielnej konfiguracji TLS, autoryzacji użytkowników, limitów ruchu, ochrony bazy i weryfikacji praw do danych. Nie przekazuj tokenu do obcej domeny ani do statycznej wersji na Vercelu.
