# Integracja interfejsu USD

Prywatny portfel pozostaje w backendzie. Aplikacja używa jednej nawigacji w obu trybach. Źródła danych i część komponentów ekranów wciąż są osobne. Zapis transakcji pozostaje w widoku pozycji. Symulator wywołuje live/simulate i nie pokazuje formularza zapisu.

GET live/news odczytuje archiwum, oblicza ekspozycję według bieżących wag i zwraca wersję księgi. Interfejs odrzuca odpowiedź z innej wersji. Odczyt odbywa się po zmianie księgi, po operacjach oraz co minutę w widocznej karcie. POST live/news aktualizuje źródło. Harmonogram opisuje [konfiguracja](live-setup.md). Brak nowej usługi i nowych zależności.

Utrata autoryzacji prywatnego API kończy sesję interfejsu. Kod pozostaje w pamięci karty. Wylogowanie nie rotuje sekretu serwera. Dostęp Claude nadal wymaga potwierdzenia.
