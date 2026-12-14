# Wiadomości i wpływ

Otwórz Wpływ i po wpisaniu tokenu wybierz źródło. Marketaux wymaga MARKETAUX_API_KEY. SEC pobiera oficjalne zgłoszenia 8-K, 10-K, 10-Q dla dwóch emitentów z rejestru (NVDA, AAPL) i wymaga SEC_USER_AGENT. ECB i Fed pobierają RSS. FRED podaje osobno DFF. Warunki dostępu i archiwizacji należy sprawdzić przed włączeniem regularnego pobierania. Nie ma pobierania wskazanych przez użytkownika adresów.

## Harmonogram

Opcjonalnie w backend/.env ustaw NEWS_INTERVAL_MINUTES=60 i uruchom ponownie API z jednym procesem Uvicorn. Wartość poniżej 15 lub jej brak wyłącza zadanie. Po starcie pobiera ECB i Fed, SEC oraz Marketaux tylko przy obecnych ustawieniach. Kolejny cykl zaczyna się po odczekaniu podanej liczby minut od zakończenia poprzedniego. GET /news/schedule zwraca ostatni wynik dla każdego źródła. Awaria jednego nie przerywa pozostałych. Jeśli plan ma limity zapytań lub opłaty, pozostaw harmonogram wyłączony do ich sprawdzenia.

## Ocena

Kluczem zdarzenia jest SHA-256 z dnia UTC i znormalizowanego tytułu. Przechowujemy czas publikacji i pierwszego pozyskania. Zmiana nagłówka oznacza nowy rekord. Korekta treści pod tym samym tytułem zachowuje identyfikator tego dnia. Ponowne pobranie nie zapisuje wag portfela. Podobieństwo w ramach odpowiedzi wymaga wspólnego dnia, klasy tematycznej, bezpośrednich instrumentów i minimum trzech wspólnych słów przy indeksie Jaccarda co najmniej 0,6. Flaga źródła urzędowego opisuje kanał i nie potwierdza interpretacji.

Słownik w impact.py rozpoznaje 15 klas i kategorię pozostałą. Przy nakładających się frazach wygrywa pierwsza reguła. Identyfikację opieramy na wzmiankach oraz grafie na moment publikacji. Na każdy instrument przypada jedna ścieżka. Dla wzmianki bezpośredniej liczymy wagę pozycji, dla pośredniej połowę wagi razy siła ścieżki i wiarygodność relacji. Znany skład ETF może zastąpić słabszą ścieżkę. Wynik razy 100 zaokrąglamy. Udział powiązanych pozycji liczony jest oddzielnie przed dyskontem. Tytuły historyczne są przypisywane do bieżących wag, bez rekonstrukcji składu portfela z daty publikacji.

Przycisk „Porównaj z archiwum badań” uruchamia GET /news/history/{uid}. Analogię liczy Research Lab tylko na podstawie dostępnych wcześniej wyników. Statystyki mają charakter warunkowy. Brak danych, w tym konsensusu i skali zaskoczenia, nie uprawnia do nadawania kierunku czy pewności. Te pola pozostają puste. Scenariusze tekstowe zależą od kategorii. Nagłówki SEC identyfikują zgłoszenia, nie zawierają automatycznie treści całych raportów.

## Model lokalny

Wybierz nagłówek lub wklej własny tekst. POST /news/extract przekazuje maksymalnie 16 000 znaków. Kolejka w jednym procesie serializuje zapytania. Całkowity limit z oczekiwaniem to 120 s. Pierwszy błędny JSON lub niepoparte wskazanie skutkuje ponowieniem. Kod 502 oznacza dwie nieudane walidacje, 503 niedostępność usługi, 504 przekroczenie czasu. Walidator wymaga cytatu obecnego w tekście, instrumentów potwierdzonych w cytacie i obecności liczb ze streszczenia w źródle. Sprawdza wybrane wzorce nieuprawnionych instrukcji, lecz nie gwarantuje prawdziwości streszczenia ani odporności na wszystkie manipulacje.

Pamięć procesu przechowuje do 256 wyników przez godzinę, według wersji promptu, modelu, adresu usługi, tekstu i wybranych fragmentów. Po zmianie wykorzystanego materiału poprzedni wpis nie zostanie użyty. Wyniki AI nie są używane jako zweryfikowane relacje ani liczby w ocenie portfela. Testy deterministyczne sprawdzają mechanizmy na podstawionych odpowiedziach. Do oceny jakości konkretnego modelu potrzebna jest lokalna instancja i niezależnie oznaczone przykłady.

## Moment analizy AI

Wybranie nagłówka ustawia as_of na czas jego publikacji. Edycja tekstu przełącza na analizę bieżącą. Serwer odrzuca datę z przyszłości. Przekazuje maksymalnie trzy podobne nagłówki, dwie aktywne relacje i dwa opisy zdarzeń zakończonych przed badanym dniem, bez liczbowych stóp zwrotu. Dla analizy datowanej wymagane są czas publikacji i czas pozyskania powiązanych nagłówków ze strefą czasową. Starsze wpisy bez czasu pozyskania mogą posłużyć wyłącznie do analizy bieżącej.

Przeszukiwane jest ostatnie 500 zapisów wiadomości oraz po 250 ostatnio aktualizowanych relacji i wyników. Rejestr i treści mogą być korygowane. Filtry czasu ograniczają ryzyko użycia późniejszej informacji, lecz nie gwarantują historycznie pełnego odtworzenia archiwum. Liczba fragmentów nie jest miarą wiarygodności.
