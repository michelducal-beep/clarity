# Kontrola wizualna

Pierwszy przebieg po zmianie nawigacji obejmował Chromium oraz WebKit na 320, 390, 430 i 1440 px, osobno z SQLite i PostgreSQL. Oba zestawy ukończyły po osiem scenariuszy. Weryfikacja obejmuje szerokość dokumentu i zachowanie ścieżek użytkownika. tests/layout.py obejmuje 13 tras demo w dwóch silnikach i czterech rozmiarach.

Archiwum Clarity-QA w GitHub Actions zawiera screenshots z kontrolowanego testu 390 px, w tym pliki z członem live. Nie są to dane właściciela. Test luminancji w tests/visual.py porównuje wcześniejsze trasy demonstracyjne. Nowe zrzuty prywatne wymagają oceny wizualnej. Nie ma porównania pikselowego z planszami ani odbioru na urządzeniu.

[Mapa różnic](SCREEN_MAPPING.md). Do uzupełnienia pozostają zdjęcia, wizualizacja przedziałów reakcji i gęstość układu przy wielu wydarzeniach.
