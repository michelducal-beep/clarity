# Laboratorium ryzyka

## Dywersyfikacja

W widoku Analiza eksperymentalny wynik od 0 do 100 opisuje model syntetyczny. Nie określa bezpieczeństwa inwestycji. Nie podlegał kalibracji rynkowej. Portfel sześciu instrumentów może nie osiągnąć 100 nawet przy równych wagach. Domyślne względne wagi mają uzasadnienie konstrukcyjne.

* 40 dla koncentracji. Średnia z 1 − HHI wag oraz 1 − HHI bezwzględnych wkładów w zmienność znormalizowanych do sumy 1. Połączenie w grupę ogranicza powtórzenie informacji. Znaki wkładów zachowano w widoku bazowym.
* 35 dla niezależności. Dla każdej pary, także na przekątnej, agregujemy bezwzględną korelację Pearsona z wagą będącą iloczynem dwóch udziałów. Udziały są proporcjonalne do wagi kapitałowej razy RMS dziennej stopy zwrotu. Odejmujemy agregat od jedności. Uśredniamy cały okres i podpróbę spadków SPY. Silna ujemna korelacja wskazuje na zależność, choć może obniżać zmienność. Spadki SPY są przybliżeniem stresu.
* 25 dla struktury. Symulowane składy SPY i VWCE w src/diversification.js rozdzielamy na bezpośrednie składniki i reszty regionalne. Następnie dla każdej znanej części portfela grupujemy udziały, normalizujemy i liczymy 1 − HHI sektora lub klasy, regionu i waluty notowania. Tylko sektor i region wykorzystują rozbicie funduszu. Waluta notowania nie mierzy faktycznego zabezpieczenia walutowego. Nakładanie składników nie dostaje osobnej premii ani kary.

Wynik to zaokrąglona średnia ważona razy 100. Wagi wymiarów strukturalnych mnożymy przez udział objęty danymi. Pokrycie oznacza sumę użytych wag względem zaplanowanych. Wysokie pokrycie syntetyczne nie mierzy wiarygodności danych. Suwaki zmieniają wagi grup. Zakres wrażliwości obejmuje sześć przeliczeń z pojedynczą wagą podwyższoną lub obniżoną o 20%. Dodatkowe testy sprawdzają małe zmiany alokacji. Powiązania między grupami mogą nadal występować.

## POST /lab/risk

Wejście JSON zawiera weights, returns i opcjonalnie benchmark. Przy braku benchmarku rolę tę przyjmuje pierwsza seria. W aplikacji jest to SPY z tej samej próby. Wymagane 60–5000 wspólnych sesji, 1–50 aktywów, dzienne zwroty proste większe od −1, nieujemne wagi sumujące się do 1. Dla danych zewnętrznych przygotuj skorygowane notowania i kursy na wspólnych datach. Funkcja aligned_returns przyjmuje końcową datę as_of, odrzuca zbyt rzadkie serie i raportuje luki oraz ruchy ponad 30%, bez automatycznego usuwania obserwacji. Brak rekonstrukcji składu indeksów sprzed delistingu. Skuteczność korekty splitów i dywidend zależy od danych źródłowych.

Pierwsze 80% obserwacji służy wyznaczeniu estymatorów, pozostałe mierzą zrealizowaną zmienność. Dla próby i redukcji szumu LW oraz OAS usuwamy średnią. EWMA zakłada średnią zero, stosuje znormalizowane wagi geometryczne 0,94. Porównanie pojedynczego okna nie wybiera zwycięzcy. Pozostałe statystyki opisują całą próbę przy stałych wagach.

* PCA wykorzystuje spektrum kowariancji z próby. Udział ryzyka składowej jest proporcjonalny do wartości własnej pomnożonej przez kwadrat projekcji wag. Odwrotność HHI tych udziałów mierzy efektywną liczbę źródeł. Łączymy zdegenerowane przestrzenie własne, brak wariancji skutkuje brakiem miary.
* Klasteryzacja hierarchiczna używa średniego wiązania i odległości sqrt((1 − korelacja)/2). Brak macierzy dla stałej kolumny. Korelacje spadkowe wymagają minimum 30 spadkowych dni benchmarku. Reżim opisuje stosunek odchylenia z 21 sesji do całej próby.
* VaR to historyczny kwantyl straty z ogona 5%. ES obejmuje dokładnie 5% masy, z ułamkowym udziałem granicznej obserwacji. Obie miary są jednodniowe. Maksymalne obsunięcie uwzględnia początkowy kapitał. Beta to kowariancja z benchmarkiem podzielona przez jego wariancję.

## POST /lab/future

Wariant z nowym kapitałem zwiększa nominał porównywany po zmianie. W przeciwnym razie pozostałe wagi są skalowane proporcjonalnie. Jedyna pozycja nie może zostać usunięta bez odbiorcy. W panelu obowiązują domyślne wagi score.

Symulujemy 500 wspólnych ścieżek obu portfeli. Losujemy ze zwracaniem bloki 1–60 sesji, identyczne dla wszystkich składników. Blok 1 oznacza niezależne losowanie historycznych dni. Po szoku początkowym co 21 sesji pobierana jest proporcjonalna opłata miesięczna wynikająca z rocznego mnożnika 1 − fee. Następnie wpłaty rozdzielamy według wag docelowych lub wypłacamy proporcjonalnie do salda do jego wyczerpania. Opcjonalne przywracanie wag odbywa się po przepływie. Raport pokazuje kwantyle po korekcie o stałą roczną inflację i liczbę ścieżek wyczerpanych. Kwoty przepływów są nominalne. Nie modelujemy podatków, spreadów ani zależności reżimów poza blokami. Parametry i limity podaje OpenAPI.

## Powtarzalność

Testy backend/tests/test_quant_lab.py i tests/diversification.test.cjs obejmują m.in. idealną współliniowość, ujemną korelację, niezależne składowe, zerową zmienność, ES, obsunięcie, wpływ wpłat i ziarna losowania. W środowisku roboczym mediana pięciu pomiarów po rozgrzaniu na demo_returns (504 × 6, równe wagi) wyniosła 7,3 ms dla diagnostics i 24,1 ms dla project (60 miesięcy, 500 ścieżek). Bez HTTP, serializacji i obciążenia równoległego.
