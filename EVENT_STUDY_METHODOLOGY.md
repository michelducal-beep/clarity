# Reakcja względem rynku

GET /live/factory/study przyjmuje asset, category i horizon równy 1, 5, 10, 20 lub 60. Źródłem jest do 3000 ostatnich zgłoszeń automatycznych oraz standardowa historia z pamięci lokalnej. Benchmark to SPY dla akcji USD i BTC dla pozostałych wspieranych kryptowalut. Badanie własnego benchmarku jest odrzucane.

Pierwsza wspólna cena po dniu dostrzeżenia wiadomości UTC stanowi bazę. Estymacja liniowa OLS wykorzystuje 120 zwrotów przed bazą z jednym pominiętym zwrotem. AR to zwrot aktywa pomniejszony o alfa i beta razy zwrot benchmarku. CAR sumuje AR w oknie po bazie. AAR uśrednia AR w danym kroku. CAAR sumuje AAR. Dodatkowo zwracana jest suma prostych różnic zwrotu względem benchmarku. To inna statystyka niż różnica końcowych zwrotów skumulowanych.

Wspólne daty wejścia są scalane. Kolejne nakładające się reakcje, luki ponad pięć dni w próbie i płaski benchmark wykluczają okno. Minimum dziesięć okien. Przedział 95% dotyczy końcowej średniej CAR. Użyto 2000 kołowych prób blokowych ze stałym ziarnem 42 i blokiem wielkości zaokrąglonego pierwiastka sześciennego liczebności, minimum dwa. Metoda nie eliminuje zależności reżimowych, rewizji danych, selekcji i ryzyka wielokrotnych porównań. Wynik retrospektywny nie jest podstawą wnioskowania o przyczynowości.
