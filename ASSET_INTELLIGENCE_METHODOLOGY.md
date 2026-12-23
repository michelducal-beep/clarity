# Karta instrumentu

Wyszukaj instrument w Aktywach i użyj jego identyfikatora w Centrum wiedzy. Przy zasilaniu startowym akceptowane jest pojedyncze dokładne dopasowanie tickera SEC lub identyfikatora CoinGecko. Niejednoznaczność pozostawia zadanie do wyjaśnienia. Brak identyfikatora profilu nie jest zerem finansowym.

Karta card-1 łączy profil live_profiles i cechy z szeregów USD. Dane roczne spółek pochodzą z SEC, a charakterystyki rynku kryptowalut z CoinGecko. Zmienność wykorzystuje minimum 30 zwrotów, próbne odchylenie i pierwiastek z 252 albo 365. Maksymalne obsunięcie pochodzi z indeksu skumulowanego. Zliczane są ruchy powyżej 30%. Luka ponad 10 dni, mniej niż 81 zwrotów lub wiek powyżej 5 dni dla akcji i 2 dni dla krypto wyłącza wynik presji w karcie.

GET /live/factory/cards wymaga q i opcjonalnie at z przesunięciem UTC. Zwraca maksymalnie 20 wyników. Kompletność techniczna nie ocenia atrakcyjności zakupu. Brak pełnego modelu podaży tokenów, harmonogramów odblokowania i płynności z księgi zleceń.
