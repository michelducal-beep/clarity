# Clarity · przegląd wizualny · 16 grudnia 2026

**Status VISUAL RECONSTRUCTION IN PROGRESS**

Pierwsze wdrożenie tej iteracji [16d5504](https://github.com/michelducal-beep/clarity/commit/16d5504aff95275238973f957d66ee3e734d5099) · [Vercel](https://clarity-ksn4bj3b5-clarity-1cc0.vercel.app/). Aktualny [podgląd develop](https://clarity-git-develop-clarity-1cc0.vercel.app/) zachowuje ochronę. Wersję podaje /version.json.

## Zmiany względem 62f1b5d

- Symulator pokazywał suwak i tabelę. Teraz karta wyniku zestawia dywersyfikację, HHI, zmienność i udział technologii. Wniosek można przekazać do rozmowy. Analiza nie zapisuje transakcji.
- Porównanie ma pięć przekrojów. Źródła finansowania obejmują nowy kapitał, gotówkę przy istniejących pozycjach modelowych i proporcjonalną zmianę alokacji. Wagi dotyczą instrumentów. Przelicznik demonstracyjny to 4 PLN za USD.
- Future Lab pokazuje mediany i pasmo P10–P90 dla zmienionego portfela. Opcjonalny szok działa na cały kapitał początkowy. Model losuje bloki po 20 sesji z danych syntetycznych. Nie prognozuje cen.
- Pełnoekranowa rozmowa ma przewijaną historię, kontekst aktywa, karty danych i dolne pole wiadomości. Historia podglądu jest tymczasowa i resetuje się przy zmianie księgi. Odpowiedzi podglądu powstają według reguł. Uruchomienie analizy tekstu przeniesiono do integracji.
- Karty, nagłówki, nawigacja i stany aktywne mają wspólną kolorystykę. Desktop otrzymał boczną nawigację. Wykresy korzystają z lokalnych danych. Kafelki ryzyka i korelacji kierują do konkretnych perspektyw analizy.

## Pomiary 390 × 844

| Element | x | y | Szerokość | Wysokość |
|---|---:|---:|---:|---:|
| Wartość portfela | 16 | 192 | 358 | 100 |
| Trzy wskaźniki | 16 | 302 | 358 | 118 |
| Pierwsze wydarzenie | 16 | 474 | 358 | 75 |
| Struktura w Portfelu | 16 | 365 | 358 | 174 |
| Karta analizy | 16 | 137 | 358 | 130 |
| Wpływ symulacji | 16 | 320 | 358 | 150 |
| Struktura po zmianie | 16 | 479 | 358 | 166 |
| Nawigacja | 0 | 770 | 390 | 74 |

Po normalizacji referencji szerokość karty wartości to około 362 px, wysokość 96 px. Różnice dotyczą liczby aktywów, etykiet demo, pokrycia sektorów, dodatkowych kontrolek i typografii. Zamiast niezweryfikowanej prognozy jest ocena dywersyfikacji. Nie ma wiarygodnej historii reakcji dla prywatnego portfela. Podgląd nie rysuje w jej miejsce przykładowego pasma.

## Weryfikacja

npm ci w izolowanym katalogu, npm run check, npm run build i 24 testy Node zakończyły się powodzeniem. Lokalny zestaw Python obejmował 185 testów. Scenariusze przeglądarkowe uruchomiono w Chromium i WebKit przy 320, 390, 430 i 1440 px, a widoki podglądu dodatkowo przy 375 i 768 px. Pierwszy Windows CI przeszedł. Linux CI ujawnił dezaktualizację wzorców wizualnych po zmianie interfejsu. Po sprawdzeniu zrzutów odświeżono wzorce sześciu przebudowanych widoków w obu silnikach. Progi porównania w tests/visual.py pozostają bez zmian.

Uruchomienie po buildzie przez python tests/capture_premium.py odtwarza zrzuty 390 i 1440 px. Skrypt tests/visual-preview.py obejmuje nawigację, pytania z kontekstem i wykresy. W pakiecie oddanym do przeglądu katalog new zawiera aktualne widoki, old poprzednią wersję, comparisons referencje obok obu implementacji. W before-after.jpg górny rząd pokazuje poprzednią wersję.

## Ograniczenia

Prywatny Live korzysta z osobnych danych, zgód, autoryzacji i istniejącego mechanizmu odpowiedzi. Testy integracji używały lokalnej bazy i kontrolowanych odpowiedzi dostawców. Nie potwierdzają działania konta właściciela, usług płatnych ani fizycznego iPhone’a. Wyszukiwarka obejmuje katalog SEC i lokalne logotypy. Sześć aktywów ma szeregi modelowe. Pozostałe są opisane jako niedostępne do symulacji w demo.

Vercel pobiera podczas budowania zamknięty zasób [Federal Reserve](https://commons.wikimedia.org/wiki/File:Federal_Reserve.jpg) autorstwa Dana Smitha z korektą Dontworry na [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/). Zdjęcie jest kadrowane i przyciemniane. Lokalna wersja offline używa ilustracji referencyjnej. Brakuje pełnego katalogu zdjęć dla wszystkich kategorii wydarzeń. Ostateczna akceptacja wizualna należy do właściciela.
