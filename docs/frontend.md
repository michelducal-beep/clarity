# PWA i telefon

React z TypeScriptem w `src/app.tsx` korzysta z modułów JS dla danych, portfela i obliczeń. Build esbuild generuje `dist/`. Aplikację serwuj z katalogu głównego domeny. Routing korzysta z fragmentów URL. Service worker na HTTPS lub localhost zapisuje wyłącznie pliki statyczne. Po zmianie wersji zamknij wszystkie karty aplikacji i ponownie ją otwórz. Token API przechowywany jest w pamięci, operacje portfela w localStorage dla danego adresu. Czyszczenie danych witryny usuwa lokalny portfel.

## Próba na iPhonie bez Maca

1. Otwórz na iPhonie w Safari zatwierdzony, prywatny adres HTTPS wersji testowej z katalogiem `dist/`. Możesz użyć chronionego podglądu gałęzi develop, jeśli Twój hosting go utworzył. Adres localhost komputera nie jest adresem iPhone'a. Nie wystawiaj portu 8000 do internetu.
2. Użyj Udostępnij → Dodaj do ekranu początkowego. Uruchom ikonę, sprawdź nawigację przy dolnej krawędzi, wyszukiwanie i wpisanie ułamkowej ilości. Portfel w aplikacji z ekranu początkowego może mieć oddzielną pamięć.
3. Po pierwszym załadowaniu włącz tryb samolotowy. Otwórz ponownie aplikację, sprawdź wykres, portfel i symulator. Przywróć sieć.
4. Sama wersja statyczna obsługuje scenariusze przeglądarkowe. Funkcje serwerowe sprawdzisz na komputerze. Na telefonie wymagają także skonfigurowanego prywatnego proxy HTTPS pod tym samym adresem, z kontrolą dostępu i przekazaniem do lokalnego API. Nie podawaj tokenu serwera na stronie bez takiego połączenia.

Projekt nie uruchamia automatycznego wdrożenia na produkcję. Plik vercel.json wskazuje wyłącznie wyjście statyczne. Nie zmieniaj gałęzi produkcyjnej w celu testowania demo.

## Prywatny dostęp do całej aplikacji

Rekomendowany wariant demo to [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve) z ograniczoną listą urządzeń, bez Funnel. Instrukcja i zmienna CLARITY_PRIVATE_HOST są w [checkliście](../FINAL_INTEGRATION_CHECKLIST.md). Po zakończeniu dedykowanego testu możesz wyłączyć przekierowanie poleceniem `tailscale serve --https=443 off`. Nie zmieniaj istniejących usług innych aplikacji. Komputer musi być włączony, gdy korzystasz z API. Po wyłączeniu usługi sprawdź brak dostępu z telefonu.

| Wariant | Ograniczenia |
|---|---|
| Prywatna sieć i HTTPS | Wymaga klienta na obu urządzeniach, zaufania do sieci i kontroli ACL |
| Zwykłe HTTP w LAN | Brak prywatnego HTTPS, nie używaj do przesyłania tokenu. Compose nasłuchuje na pętli lokalnej |
| Vercel statyczny | Wyłącznie wygląd i obliczenia lokalne, bez danych prywatnych |
| Publiczny tunel | Poza założeniami demo, nie włączaj |
| Prywatny hosting | Wymaga utrzymania systemu, TLS, uwierzytelniania i kopii |

Playwright WebKit emuluje rozmiary okna. Safari na fizycznym iPhonie, uprawnienia powiadomień i zachowanie w tle wymagają osobnego odbioru.
