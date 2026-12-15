# Kontrola wizualna

Pierwszy przebieg po zmianie nawigacji obejmował Chromium oraz WebKit na 320, 390, 430 i 1440 px, osobno z SQLite i PostgreSQL. Oba zestawy ukończyły po osiem scenariuszy. Weryfikacja obejmuje szerokość dokumentu i zachowanie ścieżek użytkownika. tests/layout.py obejmuje 13 tras demo w dwóch silnikach i czterech rozmiarach.

Archiwum Clarity-QA w GitHub Actions zawiera screenshots z kontrolowanego testu 390 px, w tym pliki z członem live. Nie są to dane właściciela. Test luminancji w tests/visual.py porównuje wcześniejsze trasy demonstracyjne. Nowe zrzuty prywatne wymagają oceny wizualnej. Nie ma porównania pikselowego z planszami ani odbioru na urządzeniu.

[Mapa różnic](SCREEN_MAPPING.md). Do uzupełnienia pozostają zdjęcia, wizualizacja przedziałów reakcji i gęstość układu przy wielu wydarzeniach.

## Porównanie z planszami właściciela

Uruchom npm run build, następnie python tests/reference_ui.py w środowisku testowym z Chromium Playwright. Test blokuje service worker i przechwytuje wszystkie żądania. Dane ośmiu pozycji i odpowiedzi serwera służą wyłącznie do sprawdzenia wyglądu. Test nie służy do walidacji metodologii. Zrzuty w rozmiarze 390 × 844 pochodzą z tego testu.

| Plansza | Implementacja | Wynik przeglądu |
|---|---|---|
| A lewa | [Start](implementation/start.png) | Zachowano trzy karty i linię wartości. Ukryto zbędny suwak na małym wykresie. Ikony zastępują zdjęcia |
| A środkowa, B lewa | [Portfel](implementation/portfolio.png) | Cztery zakładki, pierścień i interaktywny wykres. Brak etykiet osi i bety w nagłówku |
| A prawa | [Wpływ](implementation/impact.png) | Wyróżniono parametry wydarzenia. Rozkład reakcji wymaga obserwacji. Brakuje zdjęcia |
| B środkowa | [Analiza](implementation/analysis.png) | Wskaźnik półkolisty i pierścień. Metodologia jest rozwijana. Podzakładki rozdzielają miary i korelacje |
| B prawa | [Symulator](implementation/simulator.png) | Zwijany wybór aktywa pozwala zobaczyć wynik na pierwszym ekranie. Poziome słupki porównują pozycje zamiast sektorów |

Zestawienie prywatne z dwoma oryginalnymi planszami dostarczono właścicielowi oddzielnie.

Aktualizacja obejmuje również [Future Lab](implementation/future-lab.png) i [Clarity AI](implementation/chat.png). Skrypt kontroluje odczyt wybranego okresu z pasma P10–P90.
