# Research Lab

Wybierz próbę syntetyczną, horyzont i limit sąsiadów. Kliknij **Uruchom test historyczny**. Raport JSON zawiera również daty graniczne każdej estymacji. Widok wymaga działającego API. Próba syntetyczna generuje 120 zdarzeń ze stałym ziarnem 591. Etykiety symulują dwa reżimy i losowe reakcje. Wyniki służą wyłącznie do sprawdzenia mechanizmu.

## Badanie na własnych danych

Po podaniu prywatnego tokenu wybierz próbę z importu. Wskaż plik JSON do 10 MB, maksymalnie 2000 wierszy w partii. Ponowne przesłanie tej samej kombinacji event_id, category, asset, benchmark, currency i horizon aktualizuje rekord. Nie używaj skrótów kolidujących między giełdami. Jeden komunikat dotyczący wielu aktywów lub horyzontów zapisz w kilku wierszach z tym samym event_id. Do ponownego raportu pozostaw pole pliku puste. Limit wynosi 2000 obserwacji w badanej grupie. Kategoria, symbol, benchmark, waluta i horyzont muszą być zgodne z importem.

Poniższy szablon ma celowo wyłączone potwierdzenie. Podstaw własne dane i ustaw verified na true wyłącznie po sprawdzeniu dowodów, praw do danych oraz momentów ich dostępności.

```json
{"rows":[{
  "event_id":"issuer-release-id",
  "category":"earnings","asset":"NVDA","benchmark":"SPY","currency":"PLN",
  "horizon":5,"title":"Nagłówek źródłowy","source":"URL dokumentu i notowań",
  "published":"2024-01-08T12:00:00Z","available":"2024-01-08T12:01:00Z",
  "entry":"2024-01-08T21:00:00Z","outcome":"2024-01-16T21:00:00Z",
  "asset_return":0.012,"benchmark_return":0.005,"quality":0.9,
  "regime":"normal","rate":0.05,"inflation":0.03,"volatility":0.21,
  "expected":1.0,"actual":1.1,"mapped":["NVDA"],"confirmed":["NVDA"],
  "verified":false
}]}
```

- Horyzont to 1, 5, 20 sesji lub tekst „1h”. Podaj proste łączne zwroty instrumentu i benchmarku po korektach oraz przeliczeniu do tej samej waluty. Reakcja względna równa się ich różnicy. Okno zaczyna się po udostępnieniu komunikatu. Import sprawdza porządek czasowy i minimalny odstęp, a poprawność kalendarza sesji zależy od źródła.
- Wszystkie daty wymagają strefy. Published oznacza publikację, available moment dostępności cech, entry pierwszą cenę bazową, outcome moment poznania wyniku. Nie używaj późniejszych rewizji ani etykiet jako cech wejściowych. Jakość w przedziale 0–1 należy ocenić na moment dostępności. Zero wyklucza rekord z analizy.
- Opcjonalne są pola od regime do confirmed. Oczekiwanie i wynik podaj w tych samych jednostkach. Zaskoczenie to actual minus expected. Mapped to zamrożony zbiór wskazań algorytmu, confirmed to niezależna weryfikacja. Puste listy oznaczają brak przypisań. Pominięcie pola oznacza brak pomiaru.
- Opcjonalna para embedding_model i embedding pozwala używać własnych wektorów tekstowych do 1024 wymiarów. Porównanie kosinusowe wymaga tego samego modelu, długości i dodatnich norm. W pozostałych przypadkach system używa współczynnika Jaccarda słów tytułu.
- Źródła do przygotowania danych obejmują [historię zgłoszeń SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) i [wersje historyczne ALFRED](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html). Dla danych makro trzeba ustalić wersję dostępną danego dnia oraz godzinę publikacji. Sam aktualny odczyt FRED nie wystarcza do odtworzenia dawnych oczekiwań. Import nie zapewnia licencji ani automatycznego pozyskania konsensusu czy intraday.

## Metoda

Analog musi pochodzić z tej samej grupy i mieć wynik znany ściśle przed available celu. Wybór do k obserwacji opiera się w 40% na podobieństwie zaskoczenia, stóp, inflacji i zmienności, w 25% na tekście, w 20% na reżimie i w 15% na jakości. Dla każdej cechy liczbowej stosujemy 1/(1+odległość w odchyleniach standardowych próby wcześniejszej). Brak cechy nie daje punktów. Wagi są heurystyczne. Przy co najmniej 10 analogach podajemy średnią, medianę, odchylenie standardowe, kwartyle i P10–P90. Rozrzut próby nie jest przedziałem ufności średniej.

Test obejmuje ostatnie 30% uporządkowanych zdarzeń. W każdym kroku dopuszcza tylko znane etykiety, również z wcześniejszych zakończonych obserwacji testowych. Porównuje medianę analogów z zerem i zamrożoną medianą dostępną na początku testu. Raport wymaga co najmniej 10 ocen. Porównuje MAE dla limitów 10, 40 i ustawionego k, pokazuje RMSE, błąd średni, zgodność znaku i pokrycie P10–P90. Klasa dodatnia oznacza zwrot względny powyżej zera. Metryki mapowania sumują trafienia i błędy po oznaczonych parach zdarzenie–aktywo. Brak mianownika daje pusty wynik. Bez skalibrowanych prawdopodobieństw nie obliczamy Brier Score. Prób nie należy optymalizować na tym samym okresie, na którym potem raportuje się skuteczność. Selekcja spółek, rewizje, zależność nakładających się okien i niepełny skład historyczny mogą zniekształcać wyniki.

## API i rejestr uprzednich estymacji

Wszystkie trasy mają prefiks /research-lab. Tylko POST /demo jest dostępny lokalnie bez tokenu. POST /report przyjmuje category, asset, benchmark, currency, horizon i k. POST /import przyjmuje strukturę rows. POST /match oblicza analogie dla pojedynczej cechy wydarzenia. POST /record zapisuje jednorazową estymację z czasem serwera przed poznaniem wyniku. Obie ostatnie trasy przyjmują pojedynczy wiersz bez entry, outcome, asset_return, benchmark_return, verified, mapped i confirmed. GET /records zwraca rejestr.

Po poznaniu wyniku dołącz brakujące pola i użyj /import. POST /prospective przyjmuje te same filtry grupy co /report i ocenia zapisane estymacje dla co najmniej 10 zrealizowanych zdarzeń z identycznymi cechami, zapisanych przed ceną bazową. Używa zapamiętanych wyników dla stałego k=20. Rejestr chroni przed ponownym wpisem przez API, ale administrator bazy może zmienić dane. Wyniki historyczne w pozostałych trasach są rekonstrukcją według deklarowanych czasów.

### Alternatywny import CSV

W tym samym formularzu wybierz plik CSV w UTF-8 z przecinkiem jako separatorem pól i kropką dziesiętną. Nagłówki odpowiadają nazwom pól jednego wiersza JSON z powyższego przykładu. Listy zapisz jako tablice JSON z prawidłowym cytowaniem CSV. Puste komórki oznaczają brak danych. Pole verified musi zawierać słowo true po weryfikacji. Interfejs wysyła POST /research-lab/csv z polem content zawierającym tekst pliku. Błąd w jednym wierszu odrzuca całą partię przed zapisem.

## Obserwacje z publicznych wydarzeń
Serwer przechowuje potwierdzone technicznie ścieżki cen w pokwitowaniach, bez prywatnego portfela. W prywatnym API odczytaj GET /research-lab/observed; candidate ma observation_id, price_receipt_hash, review_eligible i dotychczasową review. Po niezależnym sprawdzeniu dowodu użyj POST /research-lab/observed/review z observation_id, decision (approve lub reject), confirmed_by_operator=true, evidence_url (HTTPS), note (20–1000 znaków). Nie udostępniaj tokenu w czacie. Zatwierdzenie nie oznacza potwierdzenia wpływu przyczynowego wiadomości. Niepełne pokwitowania nie mogą zostać zatwierdzone. Factory kompiluje wyłącznie zatwierdzone mierzalne obserwacje przy wystarczającej próbie. 
