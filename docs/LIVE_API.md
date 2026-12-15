# Clarity · prywatny kontrakt USD

[Dodane trasy, zmiany księgi i nowe pola v1](../API_CONTRACTS.md).

Interfejs pod `/#live` używa poniższych tras. Wyślij `Authorization: Bearer <CLARITY_TOKEN>` i JSON. Zawsze koduj parametr `asset_id` jako część zapytania. Wszystkie czasy z przesunięciem, rozliczenia w UTC. Księgi wskazuje `?book=main`, do 40 znaków ASCII z liter, cyfr, podkreślnika i myślnika. Jeden token daje dostęp do wszystkich ksiąg. Katalog, ceny, dane analityczne i liczniki są wspólne.

| Metoda i ścieżka | Wejście i wynik |
|---|---|
| GET /live/search | `q` od 1 do 80 znaków i `kind` z wartości registry, equity lub crypto. Zwraca status i do 40 items z id, ticker, name, exchange, mic, currency i providers. Id jest trwałe, symbol może być niejednoznaczny. Zewnętrzne wyszukiwanie zapisuje mapowanie. |
| GET /live/quote | `asset_id`. Pola price_usd, observed_at, retrieved_at, market, source, status, error. Gdy dostępne, także native_price, fx_usd, fx_at. Brak ceny daje null. Brak deklarowanego opóźnienia nie oznacza zera. |
| GET /live/fx | `currency=PLN&at=2025-01-08T10:00:00Z`. Zwraca fx_usd za jednostkę, symbol i session ostatniego zamknięcia w pięciu wcześniejszych dniach UTC. Kurs informacyjny. Użytkownik podaje rzeczywisty kurs rozliczenia. |
| GET /live/profile | `asset_id`. Zwraca source, status, metrics z value, unit i quality, dostępne okresy i luki. Zależne od mapowania CIK lub identyfikatora CoinGecko. |
| GET /live/stress | `asset_id`. Historia USD do 1095 dni EODHD lub 365 CoinGecko. price_stress.score w skali 0–100. historical_reactions dla 5, 20, 60 obserwacji. Pola zakończone _pct są w procentach. Brak mediany przy n poniżej 10. |
| GET /live/portfolio | Wycena z bazy bez wywołań dostawców. trades, holdings, quotes, weights, cash_usd, total_usd, realized_usd, unrealized_usd, fees_usd, dividends_usd, net_flows_usd, flows, twr, mwr i nav. Wagi odnoszą się do części zainwestowanej. |
| POST /live/refresh | Bez treści. Jak portfolio, odświeża notowania z uwzględnieniem cache i zapisuje pełne wyceny co najwyżej raz na minutę w danym kluczu. Zwraca do 500 obserwacji NAV. |
| POST /live/trades | Pojedynczy zapis jak poniżej. Zwraca uid i status. Ponowienie wymaga identycznego uid **i** treści. |
| POST /live/risk | Bez treści. assets odpowiada kolejności macierzy. metrics zawiera correlation, downside_correlation, contributions, volatility, capital_hhi, effective_bets, drawdown, exposures i wskaźniki. charts zawiera dates, index, stress, sentiment, drawdown i diversification. sources podaje źródło i ostatni dzień. Opcjonalne sensitivity opisuje mechaniczny test koncentracji. |
| POST /live/simulate | `{"asset_id":"BTC","amount_usd":250,"funding":"additional"}`. Tryb cash wymaga gotówki, rebalance przesuwa kapitał proporcjonalnie z całej części zainwestowanej. proposed, after i delta dotyczą wspólnej próby. Bez transakcji. |
| POST /live/news | Bez treści. items zawierają id, title, source, published, stale, evidence, direct, indirect, exposure, importance i scenarios. Przy poprawnej wycenie może zapisać alerty. |
| POST /live/explain | `{"uid":"identyfikator z news","mode":"context","consent":false}`. Tryb local wymaga Ollama. Tryb claude wymaga true oraz konfiguracji serwera. context.historical_data według instrumentu i horyzontu, opcjonalne analysis z summary, mechanisms, scenarios, missing_data i evidence_ids. |
| GET /live/alerts | rules i do 100 items. |
| POST /live/alerts | Zastępuje reguły. `{"enabled":true,"minimum":0.15,"quiet_from":22,"quiet_until":6,"daily_limit":5}`. Godziny UTC od 0 do 23, koniec wyłączny, równe godziny wyłączają ciszę. Limit 1–20. |
| POST /live/alerts/{uid}/read | Oznacza pojedynczy alert i zwraca skrzynkę. |
| GET /live/usage | providers według źródła, day i month UTC, calls, limity, metered_responses oraz input_tokens i output_tokens Claude. Nieznany koszt ma wartość null. |

## Zapis operacji

```json
{"uid":"example-001","at":"2025-01-08T15:00:00Z","kind":"buy","asset_id":"NVDA","quantity":"2","price":"120","currency":"USD","fee":"1","fx_usd":"1"}
```

Dla buy i sell ilość w jednostkach, cena za jednostkę i prowizja w walucie wykonania. Dividend to kwota brutto w quantity bez price. Dla deposit i withdraw użyj CASH, kwoty netto w quantity, bez price i prowizji. Opcjonalne nav_before_usd to łączna wycena tuż przed przepływem zewnętrznym. Nie używaj wartości dzisiejszej do uzupełniania wycen historycznych. Łącznie do 10 000 wpisów w księdze. Po utracie odpowiedzi najpierw sprawdź historię.

## Interpretacja

- Wagi, zwroty, TWR, MWR, udziały i zmienność są ułamkami. Wkłady Eulera sumują się do zmienności. Wynik stress_score portfela, stress instrumentu i sentiment_proxy to osobne miary 0–100.
- Odpowiedź HTTP 200 wymaga sprawdzenia statusu. success opisuje konkretne zapytanie. partial lub partial_data sygnalizuje luki. stale lub stale_data oznacza archiwum. missing, insufficient_evidence, no_matches, invalid, invalid_response, provider_unavailable i rate_limited wymagają obsługi braku danych. unverified_interpretation wymaga weryfikacji tekstu AI.
- 401 oznacza brak uprawnień, 403 brak zgody, 404 nieznany identyfikator, 409 konflikt wpisu lub brak aktualnej wyceny do obliczeń, 422 błędne dane albo niedozwoloną operację. Dla 429 odczekaj do zwolnienia limitu. Operacji księgowej nie ponawiaj z nowym uid.
- Wskaźnik ważności to heurystyka ekspozycji. Powiązania pośrednie wymagają źródła i daty. Nie interpretuj liczby jako szansy wzrostu. Zdarzenia historyczne trzeba wcześniej zaimportować według [Research Lab](research.md).
