# Clarity · przegląd interfejsu

[Widok desktopowy](design/desktop.png) · [Przykładowy portfel mobilny](design/overview.png)

Poniższe ujęcia pokazują identyczny scenariusz dwóch jednostek NVDA w Chromium przy 390 px. Księga ma wartość 1040 PLN. W nowej prezentacji to 260 USD przy stałym przeliczniku demonstracyjnym. Oba zestawy używają syntetycznej historii.

| Ekran | Poprzednia wersja | Po zmianie |
|---|---|---|
| Start | ![Dawny start](design/home-old.png) | ![Nowy start](design/home-new.png) |
| Analiza | ![Dawna analiza](design/analysis-old.png) | ![Nowa analiza](design/analysis-new.png) |
| Wybór aktywa | ![Dawna lista](design/search-old.png) | ![Nowa lista](design/search-new.png) |
| Symulator | ![Dawna symulacja](design/sim-old.png) | ![Nowa symulacja](design/sim-new.png) |
| Wiadomości | ![Dawny kanał](design/impact-old.png) | ![Nowy kanał](design/impact-new.png) |
| Zdarzenie | ![Dawne zdarzenie](design/event0-old.png) | ![Nowe zdarzenie](design/event0-new.png) |

## Decyzje

Przegląd materiałów produktowych i zrzutów obejmował m.in. [Revolut](https://www.revolut.com/blog/post/new-improved-trading-2020/), [OKX](https://x.com/okx/status/1977925601710289111), [Robinhood](https://robinhood.com/eu/en/support/articles/using-charts/), [TradingView](https://pl.tradingview.com/lightweight-charts/), [CoinMarketCap](https://coinmarketcap.com/product-updates/sept-2024/) i [Linear](https://linear.app/now/linear-liquid-glass). To przykłady z różnych wydań, bez testowania prywatnych kont.

- W poprzedniej wersji dwie nawigacje powtarzały te same cele. Teraz pięć głównych miejsc ma jeden pasek, a Start oferuje dodatkowo skróty. Na desktopie osobna kolumna wiadomości i instrumentów uzupełnia wykres.
- Wykres reaguje na dotyk, mysz oraz klawisze strzałek. Zmiana kwotowa oznacza różnicę w modelu o stałych wagach, z końcem w bieżącej wartości instrumentów demo. Rzeczywisty wynik wpisów księgi to jej wartość po odjęciu przepływów netto. Przy braku historii modelowej widoczny jest opisany koszyk przykładowy.
- Kolory i typografia są w src/theme.css, zachowanie mapy i macierzy w Atlas.tsx. Do serii do 504 sesji wybrano natywne SVG z React zamiast kolejnej biblioteki wykresów. Elementy działają bez zewnętrznego CDN. Symbole Apple, Bitcoin i NVIDIA pochodzą z [Simple Icons](https://github.com/simple-icons/simple-icons), CC0. Prawa do znaków zachowują właściciele. Dla pozostałych aktywów użyto monogramów i samodzielnych ilustracji tematycznych.
- W lupie wybierz wiersz, aby otworzyć profil, albo plus, aby przejść do operacji. Tryb kwoty USD wymaga rzeczywistego kursu rozliczenia do PLN. 1000 USD przy cenie 95000 USD daje 0,010526 BTC i wartość wykonania 999,97 USD przed prowizją. Pozostałe 0,03 USD nie są księgowane jako zakup. CSV jest w narzędziach.
- Notowania dostawcy są pobierane na żądanie w profilu, po wprowadzeniu tokenu. Znacznik czasu oznacza pobranie odpowiedzi. Ceny demo oraz kurs prezentacyjny 4 PLN/USD nie służą do wyceny rynkowej. Brak automatycznej wyceny z rachunku maklerskiego.
- Symulator przenosi proporcjonalną część portfela lub dodaje nowy kapitał. Dla dopłaty A i bazy B udział dopłaty wynosi A/(A+B). Porównanie lokalne korzysta z istniejącego silnika, a po 450 ms bez zmian /risk ponownie oblicza zmienność z tej samej macierzy. Błąd nie blokuje widoków offline.
- Wpływ oddziela wagę pozycji od kierunku reakcji. Wykresy scenariuszy są jakościowe. Research Lab otrzymuje dodatkowe trace_actual w kolejności trace. Wynik zrealizowany jest osobny od oszacowania dostępnego przed zdarzeniem. Nie wolno używać tej tablicy do dobierania analogii.
- Stres cenowy porównuje pierwiastek średniej kwadratów ujemnej części zwrotów z 21 sesji z 252 poprzednimi oknami. Wynik to odsetek niższych wartości. SPY i BTC są przykładami. Brak zweryfikowanego wskaźnika emocji, pełnych fundamentów i tokenomiki pozostaje jawny. Odczyty AI wymagają własnej konfiguracji. Interfejs nie wykonuje automatycznych wywołań płatnego modelu.

## Kontrola jakości

Próba 12 widoków × 4 szerokości (320, 390, 430 i 1440) × 2 silniki daje 96 zrzutów. Uruchom po buildzie w środowisku testowym poleceniem `CLARITY_GALLERY=../gallery python tests/layout.py`. Testuje również szerokość dokumentu. Osobny tests/browser.py sprawdza działania użytkownika, offline, wykresy, transakcję według kwoty i zgodność wizualną 22 widoków na podstawie 50 pól jasności. Przejście tych testów nie zastępuje testu na fizycznym iPhonie. W przeglądzie poprawiono łamanie etykiet na 320 px i odróżniono brak danych nastroju od niskiej zmienności. Dalszy odbiór obejmuje VoiceOver, klawiaturę i rzeczywiste źródła danych.
