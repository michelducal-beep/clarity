# Wiadomości i wpływ

Lokalnie otwórz Clarity (DemoApp) bez ekranu logowania. Start i Wpływ odczytują archiwum i przeliczają ekspozycję aktualnych pozycji. Marketaux wymaga MARKETAUX_API_KEY. SEC pobiera oficjalne zgłoszenia 8-K, 10-K, 10-Q dla dwóch emitentów z rejestru (NVDA, AAPL) i wymaga SEC_USER_AGENT. ECB i Fed pobierają RSS. FRED podaje bieżące dane makro. Przed włączeniem pobierania sprawdź warunki licencyjne i limity; nie ma pobierania adresów wskazanych przez użytkownika.

## Harmonogram
W backend/.env ustaw NEWS_INTERVAL_MINUTES=60 (minimum 15) po weryfikacji warunków źródeł. 0 wyłącza pobieranie. Ustaw istniejący OLLAMA_MODEL=qwen3:8b i lokalny OLLAMA_URL. Nowe unikalne wydarzenia trafiają do trwałej kolejki niezależnie od portfela. W razie niedostępności modelu zadania czekają z ograniczonym tempem ponowień, nie giną po restarcie. GET /news/schedule pokazuje stan źródeł i kolejki (API zgodnie z dotychczasową autoryzacją; lokalne UI bez logowania). 
Opcjonalne LIVE_DAILY_REACTIONS=1 uruchamia również monitoring publicznych reakcji na zdarzenia (maks. 24 serie dziennie, z istniejącymi limitami dostawców). Komputer i lokalny backend muszą pracować; nie jest to monitoring przy wyłączonym urządzeniu.

## Ocena
Identyfikator klastra pozostaje stabilny w kolejnych rewizjach. Artykuły, ich źródła, fragmenty, czas publikacji/pozyskania oraz rewizje są zapisywane trwale. Duplikaty grupowane przez konserwatywny algorytm tekstowy z ochroną przed mieszaniem liczb, podmiotów i przeciwnych działań. Wiele publikacji nie dowodzi niezależności źródeł. Pierwsza kategoria pozostaje zgodna z istniejącą metodą Research Lab, dodatkowe kategorie wynikają z tekstu.
Istotność 0–100 jest nieskalibrowaną heurystyką wag portfela i udokumentowanych powiązań; nie jest prognozą ani oceną liczbową modelu. Brak wyceny lub potwierdzonego związku oznacza nieustaloną ocenę. Hipotezy AI są oddzielone od zweryfikowanej wiedzy. Analogie przed datą wydarzenia, aktualny kontekst makro, scenariusz mechanicznego szoku i zaobserwowane późniejsze reakcje mają osobne statusy.
Dokładne ograniczenia i wyniki: [architektura](../NEWS_INTELLIGENCE_ARCHITECTURE.md), [metodologia](../IMPACT_METHODOLOGY.md), [benchmark](../NEWS_BENCHMARK_RESULTS.md).

## Model lokalny

Wybierz nagłówek lub wklej własny tekst. POST /news/extract przekazuje maksymalnie 16 000 znaków. Kolejka w jednym procesie serializuje zapytania. Całkowity limit z oczekiwaniem to 120 s. Pierwszy błędny JSON lub niepoparte wskazanie skutkuje ponowieniem. Kod 502 oznacza dwie nieudane walidacje, 503 niedostępność usługi, 504 przekroczenie czasu. Walidator wymaga cytatu obecnego w tekście, instrumentów potwierdzonych w cytacie i obecności liczb ze streszczenia w źródle. Sprawdza wybrane wzorce nieuprawnionych instrukcji, lecz nie gwarantuje prawdziwości streszczenia ani odporności na wszystkie manipulacje.

Pamięć procesu przechowuje do 256 wyników przez godzinę, według wersji promptu, modelu, adresu usługi, tekstu i wybranych fragmentów. Po zmianie wykorzystanego materiału poprzedni wpis nie zostanie użyty. Wyniki AI nie są używane jako zweryfikowane relacje ani liczby w ocenie portfela. Testy deterministyczne sprawdzają mechanizmy na podstawionych odpowiedziach. Do oceny jakości konkretnego modelu potrzebna jest lokalna instancja i niezależnie oznaczone przykłady.

## Moment analizy AI

Wybranie nagłówka ustawia as_of na czas jego publikacji. Edycja tekstu przełącza na analizę bieżącą. Serwer odrzuca datę z przyszłości. Przekazuje maksymalnie trzy podobne nagłówki, dwie aktywne relacje i dwa opisy zdarzeń zakończonych przed badanym dniem, bez liczbowych stóp zwrotu. Dla analizy datowanej wymagane są czas publikacji i czas pozyskania powiązanych nagłówków ze strefą czasową. Starsze wpisy bez czasu pozyskania mogą posłużyć wyłącznie do analizy bieżącej.

Przeszukiwane jest ostatnie 500 zapisów wiadomości oraz po 250 ostatnio aktualizowanych relacji i wyników. Rejestr i treści mogą być korygowane. Filtry czasu ograniczają ryzyko użycia późniejszej informacji, lecz nie gwarantują historycznie pełnego odtworzenia archiwum. Liczba fragmentów nie jest miarą wiarygodności.

### Dostęp do FRED
Domyślnie działa dotychczasowa publiczna ścieżka CSV. Opcjonalnie skonfiguruj własny zarejestrowany FRED_API_KEY tylko w prywatnym backend/.env, jeżeli chcesz używać oficjalnego API JSON. Obowiązuje ten sam budżet dostawcy. Nie przesyłaj klucza w czacie ani do przeglądarki. Rzeczywiste połączenie z kluczem nadal wymaga odbioru na urządzeniu właściciela.
