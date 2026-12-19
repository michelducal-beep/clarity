# Przegląd bezpieczeństwa Clarity · 15 grudnia 2026

**Zakres** — przegląd kodu aplikacji i testy defensywne w prywatnym środowisku jednoosobowym. To nie jest niezależny audyt bezpieczeństwa infrastruktury. Wersja nie jest zatwierdzona do publicznego wdrożenia.

| Obszar | Stan | Granica ochrony |
|---|---|---|
| Dostęp i sesje | AUTOMATED TESTS PASSED | Prywatne trasy wymagają tokenu Bearer. Sprawdzenie hosta i origin, brak otwartego CORS. Token interfejsu w pamięci, znikający po odświeżeniu. Jeden token upoważnia do całej bazy. |
| Żądania i import | AUTOMATED TESTS PASSED | Limit treści, modele Pydantic, parametry SQL, limity liczby rekordów, kontrola hostów usług. Limity ruchu HTTP na proces nie zastępują ochrony sieciowej. |
| Interfejs i przeglądarka | IMPLEMENTED | React renderuje tekst jako tekst. CSP z ograniczeniem osadzania, nagłówki no-store, service worker przechowuje tylko pliki aplikacji. Nadal dopuszczono style inline. OpenAPI i część tras demo są dostępne bez tokenu. |
| AI | AUTOMATED TESTS PASSED | Oddzielenie poleceń od danych i kontrola struktury, źródeł, części niepopartych liczb oraz fraz. Ryzyko błędnej interpretacji pozostaje. Wynik w unverified_cloud_v1 jest interpretacją, nie faktem. |
| Web Push | AUTOMATED TESTS PASSED | Podpis ES256, kontrola dokładnej domeny, ścieżki i HTTPS, brak przekierowań, szyfrowanie adresu przed zapisem. Odpowiedzi 404 i 410 usuwają aktywną subskrypcję. Dostarczenie do urządzenia BLOCKED do odbioru. |
| Kopie | AUTOMATED TESTS PASSED | SQLite online backup, kontrola integralności i SHA-256, odzyskanie do nowego pliku. Zwykła suma kontrolna wykrywa uszkodzenie, nie potwierdza autora. Zmiana klucza VAPID wymaga ponownej rejestracji urządzeń. |
| Izolacja wielu użytkowników | NOT STARTED | Nie udostępniać jednego serwera niezależnym klientom. Przed komercjalizacją wymagane osobne tożsamości, uprawnienia na każdym rekordzie, audyt, procedury wycofania zgody i usuwania danych. |

## Zasady operatora

- Nasłuch lokalny na 127.0.0.1. Dla telefonu wyłącznie prywatny HTTPS w dozwolonym tailnecie. Nie włączaj publicznego tunelu. Ogranicz profil urządzenia i dostęp do katalogu projektu. Weryfikuj prywatność adresu po zmianach sieci.
- Chronić konfigurację, bazę i kopie niezależnie od Git. Serwer przechowuje wartości i historię portfela. Kopie nie są szyfrowane przez samo SQLite. Używać szyfrowania dysku i niezależnej bezpiecznej kopii. Szyfrowanie adresów push nie chroni przy jednoczesnym dostępie do konfiguracji.
- Trzymać chmurę wyłączoną do czasu sprawdzenia warunków operatora. Wywołanie Claude wymaga włączenia integracji i zgody. Widok USD nie wysyła wag ani transakcji. Przy dodatkowej zgodzie konfiguracyjnej przekazuje wybrane agregaty. Wysyłanie do dostawców danych ujawnia pytane symbole.
- Dzienne i miesięczne limity obejmują konkretną bazę. Rezerwacja kosztu zakłada 65 536 tokenów wejścia i 4096 wyjścia, z cen podanych przez użytkownika. Przy braku danych rozliczeniowych rezerwa pozostaje. Wycena nie obejmuje zmian taryfy, rabatów, podatków ani innych klientów. Limity operatora pozostają konieczne.
- Zależności są sprawdzane w GitHub Actions przez npm audit i pip-audit dla blokady Linux. [Przebieg po dodaniu kryptografii](https://github.com/michelducal-beep/clarity/actions/runs/49531002939). Windows wymaga niezależnego odbioru. Nie deklarujemy braku nieznanych podatności.

## Klient develop

Zgoda CORS domyślnie wyłączona. Włączenie wymaga prywatnego hosta Tailscale i dokładnego aliasu develop. Wymagany pozostaje token. Polityka CSP frontendu ogranicza połączenia do własnego pochodzenia i HTTPS pod ts.net. Testy obejmują fałszywy sufiks, błędny origin, preflight, brak tokenu, wersję API i brak przekierowań. Zgodność wersji nie potwierdza własności urządzenia. Operator musi rozpoznać własną nazwę hosta. Dostęp do kodu pod aliasem oznacza możliwość odczytania wpisanego tam sekretu. Preferowany jest prywatny frontend. [Ograniczenia Chrome](https://developer.chrome.com/blog/local-network-access) mogą wymagać zgody na sieć lokalną. Nie wyłączać zabezpieczeń przeglądarki.

Push utrwala stan próby, identyfikator i terminy. Adres subskrypcji jest przechowywany osobno w postaci zaszyfrowanej. Ponowienia dotyczą głównej księgi w jednym procesie. Błędy sieciowe, 408, 429 i 5xx mogą prowadzić do czterech prób w ciągu 15 minut. 404 i 410 usuwają subskrypcję. Powiadomienia ogólne można łączyć. Zapis alertu i zlecenia jest atomowy. Awaria po wysłaniu, przed potwierdzeniem w bazie, może spowodować ponowne wysłanie. Skrzynka pozostaje źródłem historii.

## Centrum wiedzy

Plan wymaga ponownego potwierdzenia po zmianie zakresu lub dostawców. Klient Windows łączy się tylko z 127.0.0.1:8000, bez przekierowań i proxy środowiska. Zaufanie zakłada kontrolę nad procesami na komputerze. Każdy posiadacz tokenu ma uprawnienia operatora. Brak oddzielnych ról. Zaszyfruj dysk oraz nośniki kopii. Raport operatora może zawierać skład katalogu. Zgoda na budżet przebiegu nie upoważnia do zakupów ani wywołań Claude. Walidacja liczb i jednostek nie rozstrzyga prawdziwości wszystkich twierdzeń modelu.
