# Presja portfela

Wersja pressure-2 wykorzystuje [fear-1](FINANCIAL_METHODOLOGY.md) z wagą 50%, wiadomości 25% i otoczenie makro USA 25%. FEAR_WEIGHT_PRICE, FEAR_WEIGHT_NEWS i FEAR_WEIGHT_MACRO przyjmują dodatnie wartości do 100. Wymagana część cenowa, minimum dwa komponenty oraz pokrycie co najmniej 70% wagi. Wagi dostępnych składników normalizujemy ponownie. Interfejs pokazuje też wariant równoważony.

Dla siedmiu dni rozpatrujemy do 500 nagłówków. Powtarzające się tytuły po normalizacji liter i odstępów liczymy raz. Potrzeba pięciu tytułów z ocenami i dwóch źródeł. Waga wiadomości zależy od udziału przypisanych pozycji i maleje o połowę co 48 godzin. Ocena ujemna zwiększa wynik. Źródłem jest sentyment podmiotu od dostawcy.

Makro jest medianą co najmniej dwóch bieżących rang z VIXCLS, BAMLH0A0HYM2 i NFCI. Okno odniesienia zawiera 60–252 wcześniejszych odczytów, remisy otrzymują połowę wagi. Pomocnicza standaryzacja używa mediany i 1,4826 × MAD z obcięciem do ±5. Zerowy MAD daje brak standaryzacji.

Wykres zachowuje jeden dostępny pomiar dziennie spośród 365 ostatnich zapisów przy zgodnych wagach komponentów i ich dostępności. Skład portfela może się zmieniać. Nie rekonstruujemy dawnych odczytów z dzisiejszych danych makro. Wagi to hipoteza badawcza. Nie potwierdzono trafności w kryzysach, niezależności komponentów ani pomiaru emocji globalnego rynku.
