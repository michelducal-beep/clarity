# PWA i telefon

React z TypeScriptem w `src/app.tsx` korzysta z modułów JS dla danych, portfela i obliczeń. Build esbuild generuje `dist/`. Aplikację serwuj z katalogu głównego domeny. Routing korzysta z fragmentów URL. Service worker na HTTPS lub localhost zapisuje wyłącznie pliki statyczne. Po zmianie wersji zamknij wszystkie karty aplikacji i ponownie ją otwórz. Token API przechowywany jest w pamięci, operacje portfela w localStorage dla danego adresu. Czyszczenie danych witryny usuwa lokalny portfel.

## Próba na iPhonie bez Maca

1. Otwórz na iPhonie w Safari zatwierdzony, prywatny adres HTTPS wersji testowej z katalogiem `dist/`. Możesz użyć chronionego podglądu gałęzi develop, jeśli Twój hosting go utworzył. Adres localhost komputera nie jest adresem iPhone'a. Nie wystawiaj portu 8000 do internetu.
2. Użyj Udostępnij → Dodaj do ekranu początkowego. Uruchom ikonę, sprawdź nawigację przy dolnej krawędzi, wyszukiwanie i wpisanie ułamkowej ilości. Portfel w aplikacji z ekranu początkowego może mieć oddzielną pamięć.
3. Po pierwszym załadowaniu włącz tryb samolotowy. Otwórz ponownie aplikację, sprawdź wykres, portfel i symulator. Przywróć sieć.
4. Sama wersja statyczna obsługuje scenariusze przeglądarkowe. Funkcje serwerowe sprawdzisz na komputerze. Na telefonie wymagają także skonfigurowanego prywatnego proxy HTTPS pod tym samym adresem, z kontrolą dostępu i przekazaniem do lokalnego API. Nie podawaj tokenu serwera na stronie bez takiego połączenia.

Projekt nie uruchamia automatycznego wdrożenia na produkcję. Plik vercel.json wskazuje wyłącznie wyjście statyczne. Nie zmieniaj gałęzi produkcyjnej w celu testowania demo.
