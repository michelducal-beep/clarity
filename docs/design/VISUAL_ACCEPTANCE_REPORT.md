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


## Clarity · 16.12.2026 · VISUAL ACCEPTANCE REPORT

Chromium, 320/375/390/430/768/1440 px, sześć tras bez poziomego przewijania. Sprawdzono pytanie o koncentrację, kwotę 10 000 i kontekst Fed. npm run build, npm run check i 24 testy Node w lokalnej kopii frontendu. Test nazw obejmował lokalny indeks src i testów. Uruchom python tests/visual-preview.py po buildzie. Zrzuty przedstawiają standardowy koszyk demo. tests/reference-portfolio.json to osobny zestaw ośmiu pozycji do testów wizualnych, bez podłączenia do sześciopozycyjnego silnika. Brak odbioru iOS, prywatnego konta i pełnej regresji backendu.

Pomiary 390 × 844 (x y szerokość wysokość)

```
home horizon 16 72 358 110
home compact 16 192 358 98
home three 16 300 358 118
home story row full 16 472 358 73
home story row full 16 545 358 73
home mix 16 928 358 284
home cdock 0 770 390 74
portfolio mix 16 360 358 174
portfolio cdock 0 770 390 74
analysis rating 16 137 358 130
analysis mix 16 277 358 174
analysis cdock 0 770 390 74
impact eventCover 16 72 358 149
impact story row full 16 830 358 73
impact story row full 16 903 358 73
impact story row full 16 976 358 73
impact cdock 0 770 390 74
sim rating 16 392 358 130
sim allocation 16 532 358 197
sim cdock 0 770 390 74
ai cdock 0 770 390 74
OK
```
