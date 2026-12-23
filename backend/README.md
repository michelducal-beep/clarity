# Clarity API

Uruchomienie i konfiguracja są opisane w [README](../README.md) oraz [instrukcji integracji](../docs/integrations.md). Schemat OpenAPI po uruchomieniu jest dostępny pod http://127.0.0.1:8000/openapi.json.

- `GET /health` i analizy obliczeniowe `POST /risk`, `/risk/advanced`, `/simulate`, `/future`, `/demo/risk` oraz `GET /studies/{index}` działają lokalnie bez tokenu. Podawaj dzienne zwroty dziesiętne w wierszach i aktywa w kolumnach. `/simulate` przyjmuje dodatkową serię nowego instrumentu. Symulator przeglądarkowy agreguje także istniejące pozycje.
- Pozostałe trasy danych wymagają nagłówka `Authorization: Bearer <CLARITY_TOKEN>`. Kontrola dostępu jest wspólna dla jednej osoby. Serwer nie obsługuje publicznej rejestracji.
- `store.py` tworzy idempotentnie tabele snapshots i archive przy pierwszym użyciu. Starszy schema.sql pozostaje szkieletem relacyjnym dla nowego wolumenu PostgreSQL. Obecne API zapisuje dokumenty w archive i nie przenosi automatycznie danych z tabel szkieletu.
- `pipeline.py` odpowiada za wspólne daty, waluty, deduplikację i graf. `evidence.py` przyjmuje materiały badawcze. `providers.py` odpowiada za zapytania zewnętrzne, cache odpowiedzi GET przez pięć minut, limit trzech równoległych zapytań GET i maksymalnie trzy próby dla błędów przejściowych. Limity planu u dostawcy nadal obowiązują.
- `tests/test_api.py` zawiera przykłady kontraktów i oczekiwanych odmów. Testy nie potrzebują kluczy zewnętrznych.

## Uzupełnienia do wersji v2

- Pełny kontrakt i modele wejścia daje `GET /openapi.json`. Wygeneruj lokalną kopię poleceniem `curl -fsS http://127.0.0.1:8000/openapi.json -o ../clarity-api.json`. Dodatkowe publiczne obliczenia to POST /lab/risk, /lab/future i /research-lab/demo. Lista wyjątków jest w boundary.py.
- GET /status i /integrations sprawdzają stan. POST /integrations/test/{name} może zużyć limit. GET i POST /snapshots oddzielają księgi przez book.
- knowledge.py udostępnia /knowledge/registry, /knowledge/dna/{key}, /graph, /holdings, /knowledge/preview, /knowledge/lookthrough, /overlap i /knowledge/analyze. Format opisano w [rejestrze](../docs/knowledge.md).
- /research-lab/import, /report, /match, /record, /records, /prospective i /csv korzystają ze wspólnego prefiksu /research-lab. Zobacz [badania](../docs/research.md) oraz [wiadomości](../docs/news.md).
- Błędy dostępu i walidacji opisano w [diagnostyce](../docs/setup.md). Warstwa transport.py kontroluje żądania dostawców. Migracje i wersjonowanie opisano w [raporcie](../docs/roadmap.md).
