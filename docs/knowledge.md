# Rejestr, profil aktywa i ETF

Zacznij od **ⓘ → Integracje**, wpisz token, a następnie przejdź do **Analiza → Profil aktywa i skład ETF**. Odczyty rejestru i importy wymagają lokalnego API. Wyszukiwarka transakcji offline nadal zawiera sześć instrumentów z cenami demo oraz osobny katalog informacyjny. Własne instrumenty można też zaksięgować z ceną ręczną zgodnie z [instrukcją](portfolio.md).

## Rejestr

Sekcja Import danych badawczych → Instrumenty przyjmuje listę JSON. Przykład syntetyczny:

```json
[{"id":"USR:DEMO1","ticker":"DEMO1","name":"Przykład","kind":"custom","currency":"PLN","country":"PL","providers":{"local":"demo1"},"source":"fixture","updated":"2025-01-02T08:00:00Z"}]
```

Dopuszczalne typy to equity, etf, crypto, index, bond, commodity, fx, custom, unknown. Opcjonalne pola obejmują MIC, exchange, isin, figi, lei, sector i industry. Kolizje symboli na różnych rynkach rozstrzygaj identyfikatorem konkretnego notowania. Dane z odświeżenia SEC są włączane do rejestru serwera. Opcje GLEIF, OpenFIGI i SEC zwracają kandydatów do sprawdzenia, a nie automatycznie potwierdzone relacje.

## Dowody

Importuj listę relacji według [instrukcji](integrations.md). Opcjonalne pola dimension, weight, confidence, direction, effective_at i expires_at pozwalają opisać typ, udział i czas ważności. Kierunek przyjmuje −1, 0 lub 1. Brak kierunku oznacza nieznaną reakcję. Udział i wiarygodność pochodzą z importu. Domyślna wartość 1 jest założeniem technicznym, nie pomiarem wiarygodności. Nie stosuj jej bez oceny. Równoczesne sprzeczne wersje są wyłączane. Domyślne wygasanie wynosi 730 dni. Algorytm wybiera dominującą ścieżkę do trzech kroków, wyklucza cykle, nie sumuje nakładających się ścieżek i nie propaguje związków statystycznych. Nie wykrywa wszystkich logicznych sprzeczności między różnymi źródłami.

## Składy funduszy

- [State Street SPY](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-500-etf-trust-spy) ma adapter do podglądu dziennego XLSX. Przetestowano arkusz z 11 grudnia 2026. Wynik wyniósł 505 pozycji i 99,948155% wagi. Pozycja USD jest odrębna. Arkusza nie załączono. Zmiana nagłówków może wymagać dostosowania adaptera.
- [Vanguard, IE00BK5BQT80](https://www.vanguard.co.uk/professional/product/etf/equity/9679/IE00BK5BQT80?tab=portfolio-data) udostępnia informacje o portfelu. Dla VWCE zastosuj import legalnie uzyskanego pliku po dopasowaniu ISIN. Nie założono dostępności automatycznego API emitenta.
- [SEC N-PORT](https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets) pozwala szukać zgłoszeń amerykańskich funduszy. Podgląd obsługuje dodatnie pozycje z ISIN i pctVal. Sprawdź pominięcia, instrumenty pochodne i właściwą serię. Wymaga SEC_USER_AGENT zgodnie z [zasadami SEC](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data).

Obsługiwane są arkusze CSV UTF-8, pierwszy arkusz XLSX bez formuł i JSON. Kolumny ticker lub ISIN i weight, np. `NVDA,0.2`. Dla liczb wyrażonych w punktach procentowych zaznacz odpowiednią opcję. Limit pliku w podglądzie to 4 MB. Podaj czas dostępności informacji, nie datę wcześniejszą od publikacji. Dopiero po weryfikacji potwierdź zapis. Niepełne składy pozostawiają nieznaną ekspozycję. Look-through rozwija do ośmiu warstw według składów dostępnych na wybrany moment. Udziały na ścieżce są mnożone, a pozycje końcowe sumowane. Cykl, brak składu, niepełne dane i osiągnięcie limitu pozostawiają jawny udział poza analizą. Dla ochrony zasobów bardzo duże koszyki wymagają podziału. W macierzy sumowane są mniejsze z par wag wspólnych pozycji. Sprawdź różnice dat przy porównaniu. Brak uprawnień do redystrybucji oznacza, że publiczna dostępność dokumentu sama w sobie nie wystarcza do publikacji jego treści.

## Własne szeregi

W Analizie własnych szeregów wczytaj JSON z kluczami name, currency, source, adjusted (true), synthetic (true lub false), weights, series oraz opcjonalnym benchmark i as_of. Wagi to obiekt ID → liczba o sumie 1. Series to obiekt ID → obiekt dat ISO YYYY-MM-DD i dodatnich cen po korektach w jednej walucie. Wymagane 61–5001 cen na instrument i minimum 60 wspólnych zwrotów, maksymalnie 50 instrumentów. Benchmark musi należeć do koszyka, domyślnie pierwsza seria. Ponowne użycie nazwy aktualizuje bieżący raport. Wyniki są przechowywane oddzielnie od księgi portfela.
