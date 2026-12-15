# Portfel USD, Future Lab i rozmowa lokalna

## Odbiór w aplikacji

1. W Portfelu otwórz Pozycje i sprawdź stan wyceny. Użyj odświeżenia w Przeglądzie, gdy brakuje notowań. Zapytania do dostawców mogą zużywać limit.
2. Wybierz Analiza portfela, następnie Pobierz historię i oblicz. Sprawdź datę i liczbę wspólnych zwrotów. Przegląd pokazuje dywersyfikację i koncentrację. Dywersyfikacja zawiera udział nieznanych kategorii. Ryzyko pokazuje pełny raport. Korelacje pozwalają wybrać aktywo odniesienia i zestawić współczynniki z całej próby oraz okresów stresu.
3. Na ekranie Start otwórz Historia 90 dni. Zbyt mała próba nie daje wyniku. Analiza portfela i symulacja mają oddzielne stany. Zmiana wyceny unieważnia porównanie.
4. W Symulatorze wybierz instrument, kwotę USD i źródło środków. Porównanie korzysta z tych samych obserwacji dla obu alokacji. Wzrost zmienności lub koncentracji jest oznaczony czerwienią. Symulacja nie dopisuje operacji do księgi.
5. Otwórz Future Lab i przesuń suwak jednej pozycji. Wyzerowanie zmian przywraca aktualną wartość portfela. Drugi suwak obejmuje wszystkie pozostałe instrumenty. Gotówka jest stała.
6. W Clarity AI wybierz pytanie albo wpisz własne. Odpowiedź można porównać z rozwijanymi danymi z chwili pytania. Wyczyść rozmowę usuwa historię po stronie aplikacji. Zdarzenia mają też osobną funkcję ekstrakcji cytatu.

## Jak odczytywać liczby

- Obsunięcie to najgorsza względna zmiana od dotychczasowego maksimum indeksu części zainwestowanej, z uwzględnieniem poziomu początkowego. Nie jest oceną jakości portfela.
- Historia 90 dni korzysta z indeksu stałych wag na wspólnych zamknięciach. Dla każdej końcowej daty bierzemy ostatnią dostępną obserwację w dniu lub przed datą sprzed 90 dni, z tolerancją pięciu dni. Pomijamy zwrot prowadzący do początkowego zamknięcia. Wymagamy co najmniej 30 okien. Publikujemy medianę, kwartyle i skrajne okresy. Okna nakładają się. Nie wyznaczają prognozy ani przedziału ufności. Nie modelują przepływów, opłat ani zmian składu.
- Zmiana USD w Future Lab odpowiada sumie wartości pozycji pomnożonych przez wskazane zmiany cen. Zmiana procentowa odnosi się do wartości portfela łącznie z gotówką. To test zadanych założeń, bez modelu transmisji stóp i inflacji.
- Wykres reakcji wykorzystuje pełne trajektorie zmian względem benchmarku. Linia to punktowa mediana, obszar to empiryczne percentyle 10 i 90. Wartości podajemy w punktach procentowych. Brak trajektorii pozostawia wyłącznie statystyki dostępnych obserwacji.

## API i prywatność

POST /live/chat wymaga autoryzacji jak księga. Treść zawiera question do 600 znaków, revision z GET /live/portfolio i opcjonalnie previous do czterech krótkich wypowiedzi. Błąd 409 oznacza niezgodność wersji operacji. Kontekst liczbowy buduje backend na nowo. Zawiera stan księgi, maksymalnie 50 największych wag bez gotówki, maksymalnie trzy bieżące powiązane wiadomości i opcjonalne statystyki zapisane dla tych samych wag i bieżącej metodologii, najwyżej pięć dni od ostatniej obserwacji.

Ustaw w backend/.env OLLAMA_URL=http://127.0.0.1:11434 i OLLAMA_MODEL zgodnie z nazwą lokalnie zainstalowanego modelu z ollama list. Używaj modelu działającego na urządzeniu, z obsługą schematu JSON. Nie wpisuj sekretów. Dostęp do usługi lokalnej wymaga jej uruchomienia. Należy sprawdzić konfigurację logowania i przetwarzania danych po stronie własnego serwera modelu.

Aplikacja przechowuje do 12 wymian w pamięci widoku. Do modelu przekazuje maksymalnie dwie ostatnie wymiany. Ścieżka nie wywołuje Claude, nie przesyła surowego dziennika transakcji i nie zapisuje rozmów w bazie. Sprawdzamy strukturę odpowiedzi oraz przynależność kluczy źródeł do kontekstu. To nie gwarantuje prawdziwości wszystkich zdań. Przy braku modelu, timeout lub niepoprawnym wyniku pokazujemy stan niedostępności i dane źródłowe. Testy używają kontrolowanych odpowiedzi modelu.
