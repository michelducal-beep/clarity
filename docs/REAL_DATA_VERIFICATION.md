# Granice weryfikacji

Nie wykonano zapytań z kluczami właściciela. Żaden wynik testu z odpowiedzią kontrolowaną nie potwierdza dostępności planu dostawcy.

| Źródło | Ścieżka weryfikacji |
|---|---|
| Twelve Data | NVDA, zgodność symbolu, waluty i rynku, czas obserwacji, cena w pozycji. XNGS, XNMS i XNCM mogą odpowiadać XNAS. Nadal odrzucamy inną giełdę |
| CoinGecko | BTC, identyfikator monety, USD i czas aktualizacji |
| EODHD | Historia instrumentu, pokrycie wspólnych sesji i data raportu ryzyka |
| Marketaux | Tytuł i źródło, zapis, ponowne otwarcie Start i zgodność udziału z wagami |
| Ollama | Zdarzenie, Analiza lokalna, zgodny cytat i polskie streszczenie. Wymagana obsługa schematu JSON przez model i serwer |
| Claude | Wyłącznie po świadomej zgodzie, bez automatycznych prób |
| FRED, Fed, ECB, SEC, GLEIF i OpenFIGI | Brak nowego potwierdzenia połączenia, pokrycia i świeżości |

[Odbiór na Windows](../OWNER_ACTIONS.md). Próby dostawców mogą zużyć limit. Nie udostępniaj plików .env ani pełnych odpowiedzi prywatnego API.
