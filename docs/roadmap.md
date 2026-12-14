# Stan Clarity Demo na develop

## Metody

- Przeglądarka przelicza sześć pozycji po przykładowych cenach w PLN. Historia operacji zachowuje ilości i czas. Saldo gotówki, podatki, dywidendy i rozliczenia brokera są poza modelem. Po zamknięciu ostatniej pozycji analiza wraca do oznaczonego przykładu, a portfel nadal pokazuje zero.
- Wykres stosuje dzienne równoważenie do bieżących wag i 504 sztuczne sesje. Przeglądarka i `/demo/risk` mają osobne deterministyczne generatory. Porównanie Ledoit–Wolf wysyła do `/risk/advanced` dokładnie macierz przeglądarki.
- Zmienność korzysta z 252 sesji rocznie. Efektywna liczba pozycji to odwrotność sumy kwadratów wag. Wkłady do ryzyka sumują się do zmienności. Beta opisuje współzmienność z syntetycznym SPY podzieloną przez jego wariancję. Ryzyko spadków to pierwiastek średniej kwadratów ujemnej części zwrotu pomnożonej przez 252 przed pierwiastkowaniem.
- Historia EODHD korzysta z adjusted_close i kursu zamknięcia do PLN. Używa przecięcia dat bez uzupełniania, wymaga 31 wspólnych cen. Zwrot między dostępnymi datami może obejmować kilka dni. BTC jest próbkowany na wspólnych sesjach z FX. Wycena własnych jednostek wykorzystuje zwykłe zamknięcie z ostatniej wspólnej daty. Wynik nie nadpisuje cen demo. Różne godziny zamknięcia mogą zniekształcać korelacje.
- Symulator skaluje wszystkie wagi przez 1 − udział i dodaje uwolnioną wagę do wybranego symbolu. Future Lab losuje wspólne bloki 20 sesji dla obu wariantów. Wyniki 1000 ścieżek zależą od próby, stałych wag i pominięcia kosztów.
- Znaczenie wydarzenia to suma wag bezpośrednich i połowy pośrednich razy 100. Znany udział składnika ETF dodatkowo skaluje odpowiednią ekspozycję pośrednią. Liczymy jedną relację na pozycję z pierwszeństwem bezpośredniej. Brak danych nie jest sygnałem bezpieczeństwa. Scenariusze w widokach demonstracyjnych są ilustracyjne.
- Próba syntetyczna porównuje skumulowane zwroty instrumentu i benchmarku za pięć sesji. Ostatnie 20% osi czasu służy do porównania błędu mediany z zerowym punktem odniesienia. Okna przecinające granicę są pomijane. Importowane analogie pozostają wyłącznie statystyką opisową. Minimum 10 obserwacji nie gwarantuje istotności. Brak kalibracji rynkowej.
- 100 różnych identyfikatorów CIK z katalogu SEC w `backend/sec.json` ma podane źródło, datę pobrania i skrót odpowiedzi. Jest to spis emitentów. Nie stanowi potwierdzenia ekspozycji sektorowych ani łańcuchów dostaw. Relacje pochodzą z jawnych importów. Kolizje symboli i niejednoznaczne nazwy wymagają kontroli człowieka.

## Weryfikacja

Lokalnie 14 grudnia 2026 przeszły kontrola TypeScript, build, 6 testów Node, 16 testów pytest oraz 6 przebiegów Playwright z PostgreSQL 16.16. Chromium i WebKit sprawdzono przy szerokościach 320, 390 i 1280 px. Scenariusz obejmował m.in. wyszukiwanie, zapis transakcji, ryzyko, symulację, wydarzenie, import JSON, kopię i przywracanie oraz przeładowanie po wyłączeniu serwera. Dwa ostrzeżenia bibliotek testowych dotyczyły pytest i TestClient.

[Przebieg z kontrolą Compose](https://github.com/michelducal-beep/clarity/actions/runs/49305639202) potwierdził uruchomienie kontenerów, strony i prywatnego endpointu bazy. Aktualne wyniki kolejnych zmian znajdują się w [Actions](https://github.com/michelducal-beep/clarity/actions?query=branch%3Adevelop).

Powtórzenie w środowisku testowym po zainstalowaniu zależności z README:

```sh
npm run check
npm test
npm run build
cd backend
python -m pytest -q
cd ..
python -m pip install playwright
python -m playwright install chromium webkit
ENGINES=chromium,webkit python tests/browser.py
```

Testy przeglądarkowe domyślnie tworzą tymczasowy SQLite. Zmienna TEST_DATABASE_URL może wskazywać wyłącznie osobną bazę testową. Testy zapisują dane.

## Do weryfikacji zewnętrznej

Sprawdzono pobranie danych SEC oraz rzeczywiste wywołania prywatnych tras ECB i FRED (HTTP 200 na SQLite). Marketaux, EODHD, Ollama i dane o składach testowano z podstawionymi danymi. Nie potwierdzono sesji z płatnymi dostawcami, praw do danych, rzeczywistej jakości modelu, fizycznego iPhone'a ani prywatnego hostingu. Następnym etapem po integracji jest walidacja w przesuwanych oknach czasowych na licencjonowanej historii, z kontrolą zmian składu, rewizji, doboru benchmarku i błędów poza próbą.
