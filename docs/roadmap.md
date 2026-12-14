# Raport techniczny · 14 grudnia 2026

## Architektura i audyt

Punktem odniesienia był 9b628a1. Wspólny portfel bez pełnej księgi, płaski graf, ograniczone badania zdarzeń i ręczne czynności instalacyjne utrudniały testowanie integracji. Pozostawiono PWA w React i pojedynczy proces FastAPI. Wartości demonstracyjne działają lokalnie nawet przy awarii usług. Operacje wymagające tajnych kluczy, zapisu na serwerze i bibliotek naukowych mają osobny kontrakt HTTP. Zewnętrzne notowania i importy nie podmieniają po cichu serii demonstracyjnych.

```mermaid
flowchart TD
  UI[React PWA] --> L[Księga lokalna i obliczenia offline]
  UI --> B[FastAPI i kontrola dostępu]
  B --> Q[Ryzyko i symulacje]
  B --> R[Research Lab]
  B --> K[Rejestr i składy]
  B --> N[Wiadomości i wpływ]
  N --> K
  N --> R
  N --> O[Opcjonalna Ollama]
  N --> T[Adaptery HTTP]
  K --> T
  R --> S[store.py]
  K --> S
  N --> S
  B -->|Kopie ksiąg| S
  S --> D[(PostgreSQL lub SQLite)]
```

| Schemat wykonawczy v2 | Funkcja |
|---|---|
| clarity_schema(version PK, applied) | Stan migracji |
| snapshots(id PK, created_at, payload, book) | Ręczne kopie JSON, indeks book i malejące id |
| archive(kind, uid, payload, updated) | Bieżące dokumenty JSON z kluczem złożonym kind i uid oraz indeksem czasu |
| archive_history(id PK, kind, uid, payload, superseded) | Poprzednie wersje przy zmianie treści, zapis wyzwalaczem |

Migracje w store.py utrzymują stare kopie pod domyślną nazwą. Powiązania dokumentów kontroluje kod domenowy. Tabele startowe z schema.sql nie stanowią warstwy ORM. Historia techniczna nie odtwarza automatycznie całej wiedzy rynku na dowolną datę. [Kopie, odzyskiwanie i retencja](setup.md).

## Bezpieczeństwo i koszty

Wprowadzono kontrolę Host i Origin, token Bearer porównywany w stałym czasie, ograniczenie wielkości żądań, odpowiedzi bez szczegółów SQL oraz nagłówki CSP, no-store i ochronę przed osadzaniem. Limity w jednym procesie na adres klienta obejmują 30 błędów uwierzytelnienia i 120 zapisów na minutę. Proxy może łączyć adresy klientów. Token w pamięci, klucze w backend/.env poza Git. Pliki PWA są buforowane oddzielnie. Właściciel urządzenia odpowiada za ochronę localStorage, bazy i zrzutów. Serwer wiąże port Compose tylko z 127.0.0.1. Dozwolone zewnętrzne cele są ograniczone w transporcie. Zmienna modelu jest lokalna. Tekst wiadomości i odpowiedź modelu traktujemy jako niezaufane.

Brak izolacji użytkowników, rotacji sesji i szyfrowania danych przez aplikację. Dokumentacja API oraz część kosztownych obliczeń są dostępne bez tokenu. /docs jest wyjątkiem od CSP. To granice prywatnego demo. Audyt zależności npm i pip-audit nie zgłosiły znanych podatności w badanym zestawie. Wynik jest zależny od wersji i dnia. Nie wykonano zewnętrznego audytu bezpieczeństwa ani certyfikacji. Przed zmianą modelu dostępu wymagany jest osobny przegląd.

Cache odpowiedzi GET, pobieranie zbiorcze, deduplikacja oraz domyślnie wyłączony harmonogram ograniczają liczbę wywołań. Ponowienia i testy dostawców mogą zużyć limit. Nie ma gwarancji budżetu przy płatnym kluczu. Nie zakupiono usług.

## Licencje głównych zależności

| Licencja | Składniki |
|---|---|
| MIT | React, React DOM, esbuild, FastAPI, Pydantic, openpyxl, pytest, Ruff, cachetools |
| Apache-2.0 | TypeScript, Playwright |
| BSD-3-Clause | NumPy, SciPy, scikit-learn, Uvicorn, HTTPX, python-dotenv |
| PSFL | defusedxml |
| LGPL-3.0 | psycopg i psycopg-binary |
| MPL-2.0 | Hypothesis |
| PostgreSQL License / domena publiczna | PostgreSQL / SQLite |

Wersje i zależności przechodnie opisują package-lock.json i backend/linux-py312.lock. Pakiety z binariami mogą zawierać dodatkowe licencje, m.in. BLAS. Przed redystrybucją zachowaj teksty licencji dystrybucji. Model i źródła danych podlegają osobnym warunkom.

## Weryfikacja

Lokalnie przeszły TypeScript, build, 18 testów Node, 77 testów Python (dwa ostrzeżenia bibliotek) i 6 scenariuszy PostgreSQL 16.16 z WebKit i Chromium w 320, 390 i 1280 px. Sprawdzono także działanie offline po zatrzymaniu serwera. CI wykonuje testy przeglądarkowe z tymczasowym SQLite, następnie niezależną próbę Compose z odtworzeniem kopii. [Bieżące wyniki i artefakty](https://github.com/michelducal-beep/clarity/actions?query=branch%3Adevelop). Testy geometrii i stylów uzupełnia przegląd 20 zrzutów. Test porównuje średnią jasność 50 obszarów z lokalnym wzorcem w tests/visual.json. Wykrywa duże zmiany kontrastu i układu, może przeoczyć drobne przesunięcia. Wzorzec wymaga osobnego odbioru na urządzeniu.

Naprawiono wyścig obsługi hash po przeładowaniu w WebKit i kontrast natywnych pól wyboru. W arkuszu SPY uwzględniono stopki, metadane wydruku i gotówkę. Wcześniejsze próby potwierdziły HTTP 200 dla ECB i FRED. [Wynik importu SPY](knowledge.md). Usługi płatne i generacja lokalnego modelu wymagają weryfikacji na docelowych kontach oraz sprzęcie.

Powtórzenie w osobnym środowisku testowym na Linux, Python 3.12 i Node 22 po aktywacji venv, z katalogu projektu:

```sh
npm ci && npm run check && npm test && npm run build
python -m pip install -r backend/requirements-test.txt -c backend/linux-py312.lock
ruff check --select E9,F63,F7,F82 backend tests setup_demo.py
(cd backend && python -m pytest -q)
python -m playwright install --with-deps chromium webkit
export CLARITY_TOKEN=$(python -c 'import secrets; print(secrets.token_hex(32))')
ENGINES=chromium,webkit CLARITY_SHOTS=screenshots python tests/browser.py
OPENBLAS_NUM_THREADS=1 python backend/benchmarks.py
python backend/news_benchmark.py
```

TEST_DATABASE_URL ustawiaj tylko dla osobnej bazy testowej. Testy wykonują zapisy.

## Wydajność

Lokalne pomiary syntetyczne, SQLite, jeden wątek BLAS, pięć powtórzeń po rozgrzaniu. Bez opóźnień dostawców i konkurencyjnego ruchu.

| Operacja | Mediana ms | Maksimum ms |
|---|---:|---:|
| Ryzyko 20 × 2520 | 22,603 | 25,992 |
| Ryzyko 50 × 2520 | 72,774 | 100,524 |
| Wspólne daty 50 × 10 lat | 117,095 | 123,828 |
| Graf 10 tys. relacji bez dat | 3,244 | 5,147 |
| Graf 10 tys. z datami | 122,307 | 139,888 |
| Skan 10 tys. rekordów | 25,188 | 27,799 |
| Odczyt po kluczu z 10 tys. | 0,143 | 0,867 |
| Odczyt 20 tys. wiadomości | 77,129 | 85,663 |
| Ostatnie 50 wiadomości | 0,377 | 0,559 |

Osobna próba wiadomości dała medianę 505,8 ms dla 10 tys. unikalnych i 50,7 ms dla 10 tys. z tysiącem unikalnych. Reguły bez LLM osiągnęły precision, recall i F1 równe 1 na zaledwie 10 przykładach kontrolnych. To test regresji. Nie potwierdza skuteczności rynkowej.

## Ograniczenia metodologiczne

[Portfel](portfolio.md), [ryzyko](quant.md), [zdarzenia](news.md) i [badania](research.md) mają osobne definicje. W historii EODHD użyto przecięcia dostępnych dat i przeliczenia walut na PLN. Wspólne daty zamknięć nie gwarantują jednoczesności ani stałej długości sesji. Możliwe są błędy doboru próby, rewizji, płynności i pominięcia wycofanych instrumentów. Do niezależnej walidacji potrzeba historii dostępnej w danym momencie wraz z wersjami składów. Brak skalibrowanych prawdopodobieństw wyklucza interpretowanie punktacji jako szansy wzrostu i raportowanie jej jako wyniku Briera.
