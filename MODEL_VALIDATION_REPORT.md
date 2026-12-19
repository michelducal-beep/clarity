# Walidacja modeli i wydajność

**AUTOMATED TESTS PASSED** dla mechanizmów obliczeniowych. **BLOCKED** dla niezależnej walidacji na rzeczywistych danych finansowych. Nie przypisano żadnemu modelowi statusu FINANCIALLY VALIDATED.

## Sprawdzone

Pełny pytest w backend uruchamia również testy w katalogu głównym backend. GitHub Actions od 45313ca również uruchamia pełny zestaw. Lokalnie 161 zaliczonych, dwie przestrogi zgodności środowiska. TypeScript, kompilacja, 21 testów Node, Ruff w konfiguracji CI i Chromium oraz WebKit na 320, 390, 430 i 1440 px zakończyły się powodzeniem.

- Testy sprawdzają m.in. rozliczenie częściowej sprzedaży po splicie i scaleniu, zerowe przepływy, brak notowań, ponowienie zapisu oraz ochronę starego symbolu.
- Weryfikacja obejmuje referencyjne obliczenia VaR, Sharpe, Sortino, sumę wkładów, zgodność bety i korelacji dla identycznych zwrotów, zmianę ekspozycji i ten sam dzień stresu przed i po. Stałe szeregi lub zbyt małe próby mogą nie dać wyniku.
- Porównano reżim obciętej próby z odpowiadającym punktem pełnej historii. To kontrola przyczynowości czasowej okna, nie dowód braku wszystkich postaci wycieku informacji. Wagi dzisiejsze odwzorowane w historii są symulacją.
- Sprawdzono reakcje bez ścieżek, spójność końca ścieżki, czas powrotu oraz podział chronologiczny. Dane testowe mają znaną konstrukcję. Nie wyciągamy z nich wniosków o skuteczności inwestycyjnej.
- Zasymulowano awarie modeli, odpowiedzi z niepopartą liczbą, nadmierną pewnością i ponowne użycie zapisanej odpowiedzi po utracie pamięci procesu. Brak testu generacji na rzeczywistym Qwen i Claude.

## Pomiary

Linux, Python 3.12, stały generator danych, jeden wątek OpenBLAS, skrypt tests/load_suite.py. Pięć powtórzeń po rozgrzewce dla compute, 252 wspólne zwroty, w tym test koncentracji i dodatkowe miary. W tle działały też testy. Mała próba nie jest gwarancją czasu odpowiedzi.

| Aktywa | Mediana | p95 |
|---|---:|---:|
| 10 | 202 ms | 219 ms |
| 50 | 616 ms | 739 ms |
| 100 | 1305 ms | 1505 ms |

100 aktywów jest próbą obciążeniową funkcji. Publiczny zakres analizy prywatnego API pozostaje do 50. Pomiary nie obejmują dostawców ani generacji AI. Osobna próba stresu 1825 cen trwała 1390 ms. Zapis 10 000 i 100 000 małych rekordów wiadomości SQLite trwał odpowiednio 188 i 2182 ms. Odczyt ostatnich 100 rekordów z rozgrzanej bazy zajął 2,6 i 0,7 ms. Są to pojedyncze pomiary zapisu i odczytu, bez klasyfikacji tekstów. Nie należy interpretować różnicy jako przyspieszenia większej bazy.

## Procedura walidacji finansowej

1. Zamrozić hipotezę, grupę aktywów, horyzont i wersję metody przed analizą końcową. Użyć punktowych wersji danych z datami dostępności, łącznie z aktywami wycofanymi z obrotu.
2. Dla porównywalnych zdarzeń /research-lab/experiments oddziela 60% treningu, 20% walidacji i 20% testu według dostępności. Usuwa z końców wcześniejszych części obserwacje o wyniku dostępnym dopiero w następnym przedziale. Minimum 50 wpisów i po 10 w każdej części po odcięciu. Wynik porównuje błąd bezwzględny z zerem i medianą zbioru uczącego. Po walidacji test używa poprzednich dwóch części. Pozostaje badaniem retrospektywnym.
3. Dodatkowo wykonać istniejący raport kroczący oraz zapisy /research-lab/record przed wejściem i /research-lab/prospective po zaimportowaniu wyniku. Analizować stabilność po zmianie reżimu. Weryfikować niezależność zdarzeń oraz błąd wielokrotnych porównań osobno.
4. Sprawdzić koszty, podatki, płynność, opóźnienia, rewizje i wpływ braku danych. Potrzebne niezależne przeliczenie względem rachunku. Nie wdrażać progów, prognoz i prawdopodobieństw bez zewnętrznego zbioru kontrolnego. Brak automatycznej promocji modeli.

## Rejestr i kontrola błędu

Walidacja w Centrum wiedzy grupuje dodatnio ocenione zweryfikowane obserwacje po instrumencie, kategorii, walucie, benchmarku i horyzoncie. Do 20 najliczniejszych grup trafia do oceny. Minimum 50 obserwacji przed oczyszczeniem. Powyżej 2000 wymagane jest zawężenie. Skrót zbioru i wersja metody chronią przed ponownym uruchomieniem identycznego badania. Status research_only nie uruchamia prognozowania.

Wzrost testowego MAE o ponad 25% względem walidacyjnego oznacza potrzebę przeglądu. Raport osobno sprawdza przewagę nad zerem i historyczną medianą. To kontrola pomiędzy wycinkami próby, a nie ciągły monitoring zmian rozkładu w produkcji. Brak danych nie daje pozytywnego wyniku.
