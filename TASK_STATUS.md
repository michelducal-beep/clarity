# Clarity · rejestr historyczny

**Aktualny punkt wznowienia (18 grudnia):** [IMPLEMENTATION_PROGRESS.md](IMPLEMENTATION_PROGRESS.md) i [FUNCTIONALITY_MATRIX.md](FUNCTIONALITY_MATRIX.md). Poniższe wpisy są historyczne, w szczególności opisy startu Live USD i logowania nie dotyczą zaakceptowanego DemoApp.

**[Clarity 1.0](CLARITY_1_0_READINESS.md)** · [Odbiór Windows i iPhone](OWNER_ACTIONS.md) · [Windows bez Dockera](docs/live-setup.md) · [Kontrakt API](API_CONTRACTS.md) · [Raport odbioru](FINAL_IMPLEMENTATION_REPORT.md)

Uruchom `.\live.ps1` i otwórz [prywatny portfel USD](http://127.0.0.1:8000/#live). Tryb demonstracyjny na stronie startowej zachowuje dotychczasowe dane. Oba tryby używają osobnych ksiąg.

## Analiza i rozmowa z portfelem

Backend 141410e i kolejne zmiany interfejsu opisano w [instrukcji odbioru](docs/PORTFOLIO_INSIGHTS.md). Wyniki 185 testów Python i 22 Node dotyczą środowiska kontrolowanego. Pozostaje odbiór lokalnego modelu, dostawców oraz urządzeń właściciela. Zakres otwarty opisuje raport produktu.

## Nowy interfejs USD

Zacznij od [raportu produktu](docs/FINAL_PRODUCT_STATUS.md). Główny adres otwiera logowanie. Test syntetyczny jest dostępny przez #home. Sprawdź najnowszy przebieg Actions na develop oraz pliki Clarity-QA. Poprzednie liczby i opisy poniżej dotyczą wcześniejszych wersji.

## Stan integracji USD

Działa osobna ścieżka portfela, cen, analiz i powiadomień. Lokalnie przeszło 147 testów Pythona, 20 JavaScript oraz Chromium i WebKit na czterech szerokościach. Sprawdzono SQLite, PostgreSQL, brak danych i limity. Testy ścieżki USD korzystały z kontrolowanych odpowiedzi dostawców. Otwarte są weryfikacja rzeczywistych usług, historyczna walidacja modeli i odbiór powiadomień na fizycznym urządzeniu.

## Wcześniejsze etapy demonstracyjne

**Prywatne demo do integracji i odbioru.** Gałąź develop. Bez połączenia z main, publikacji aplikacji i zakupów. Nie potwierdzono pełnego kryterium Integration Ready dla wszystkich wymagań. Gotowość poszczególnych funkcji poniżej.

| Zakres | Stan i granica |
|---|---|
| 1–5 audyt i architektura | [Raport](docs/roadmap.md) oraz [pełna lista zmienionych plików](https://github.com/michelducal-beep/clarity/compare/9b628a1...develop) |
| 6–7, 10 rejestr, graf i ETF | Działają identyfikatory, własne aktywa badawcze, datowane relacje, profile, import i ekspozycje. Rozwinięcie funduszy obejmuje do ośmiu warstw z wykrywaniem cykli. SPY sprawdzono na rzeczywistym pliku, VWCE wymaga dostarczenia składu. [Formaty](docs/knowledge.md) |
| 8–9, 16–17 ryzyko, dywersyfikacja i symulatory | Działają obliczenia offline i API, porównania, wrażliwość i symulacje przepływów. [Metoda](docs/quant.md). Wyniki syntetyczne bez kalibracji rynkowej |
| 11–13 wiadomości, AI i wpływ | Pobieranie, harmonogram, reguły, cytaty i powiązania z portfelem. Testy AI z atrapami. Wymagany rzeczywisty model i próba jakości. [Ograniczenia](docs/news.md) |
| 14–15 zdarzenia i Research Lab | [Import, analogie i badanie kroczące](docs/research.md). Brak niezależnej walidacji na licencjonowanej historii. Przy braku podstaw nie określamy prawdopodobieństwa kierunku |
| 18 portfele | Wiele ksiąg, gotówka, dywidendy, prowizje, waluty, TWR, MWR, CSV i ręczne kopie. [Metoda](docs/portfolio.md). Transakcje SEC i USR, datowane wyceny ręczne, wagi całego portfela w analizie składów i imporcie PLN |
| 19 powiadomienia | Wewnętrzne alerty i preferencje działają lokalnie. Web Push obejmuje adapter connectPush w src/services.js i odbiór w service workerze. Brak usługi nadawczej i subskrypcji na fizycznym telefonie |
| 20, 24 PWA | Offline i sześć konfiguracji Playwright. [Odbiór iOS](docs/frontend.md) i ręczna ocena dostępności pozostają otwarte |
| 21–23 integracje i instalacja | Centrum dla 12 usług, test zbiorczy, kalkulator kosztu, wspólne skrypty dla powłoki i PowerShell. Windows i macOS nie były uruchamiane natywnie. [Start i diagnostyka](docs/setup.md) |
| 25–29 baza, bezpieczeństwo i CI | Migracje v2, rewizje, retencja, kopie, testy, artefakty i pomiary. Jednoosobowy dostęp, brak izolacji kont. Automatyczna kontrola jasności 50 pól na 20 ekranach, odbiór iOS pozostaje ręczny |
| 30–33 przekazanie | [Zadania właściciela](FINAL_INTEGRATION_CHECKLIST.md), [instrukcja](README.md), [API](backend/README.md), [pomiary i licencje](docs/roadmap.md) |

## Historia i wznowienie

1. b8479c6 ograniczył dostęp i wielkość żądań. 1304e09 połączył główne moduły i instalację. [CI](https://github.com/michelducal-beep/clarity/actions/runs/49310189867).
2. 1ee3851 dodał interfejsy grafu, ETF, alerty i rozszerzony CI. Po błędzie WebKit, 33e070b poprawił nawigację. [Zielona kontrola z odtworzeniem PostgreSQL](https://github.com/michelducal-beep/clarity/actions/runs/49312501104).
3. d2f8673 dodaje kontrast formularzy, kontrolę stylów i testy dwóch kolejnych usług. Dalsze rozszerzenie analizy ETF obsługuje cykle i niepełne składy zagnieżdżone. Lokalnie 78 testów Python, 18 Node, TypeScript, wybrane reguły Ruff i build. [Sprawdź przebieg dla bieżącego SHA](https://github.com/michelducal-beep/clarity/actions/workflows/checks.yml?query=branch%3Adevelop). Artefakty Clarity-PWA i Clarity-QA mają retencję 14 dni.
4. Wznów od `git status -sb`, `git log -5 --oneline` i `python setup_demo.py doctor`. Przy nowej instalacji najpierw użyj setup. Powtórz procedurę z raportu na osobnej bazie. Sprawdź najpierw integracje bez kluczy, potem dostępne źródła prywatne. Nie oznaczaj danych jako zweryfikowane bez potwierdzenia pochodzenia i czasu dostępności.
5. Po 761c428 połączono rejestr z księgą i dodano regresję wizualną. Sprawdź import własnego zbioru PLN i zweryfikuj wzorzec na iPhonie. Wbudowane modele demo nie mają historii własnych instrumentów. Odbiór lokalnego modelu i walidacja wyników wymagają docelowych danych.

## Kontynuacja po 2a8eb2f

Dołączono identyfikator kompilacji PWA, kontrolę zgodności z serwerem i diagnostykę w Compose. Analiza Ollama używa daty publikacji i klucza cache uwzględniającego kontekst. Testy korzystają z lokalnych odpowiedzi kontrolnych. Pozostaje odbiór modelu i integracji właściciela według checklisty. Wersję porównaj w ⓘ z SHA przebiegu Actions. Wcześniejsze artefakty nie aktualizują się automatycznie.

## Przebudowa interfejsu po 44ed4fc

[Widoki przed i po, sposób działania i ograniczenia](docs/DESIGN.md). Dodano pięć pozycji nawigacji, wizualizacje portfela i ryzyka, profile, kwoty USD, analizę dopłat, jakościowe scenariusze i wskaźnik stresu. Zachowano wcześniejsze prywatne trasy Intelligence. Stan testów po zmianie obejmuje 78 przypadków Python, 20 Node oraz 8 konfiguracji przeglądarkowych. Aktualny przebieg na develop sprawdź w Actions. Dane z rynku, model lokalny i iOS nadal wymagają osobnego odbioru.

## Silnik USD po d39bca8

Pierwszy etap obejmuje osobny rejestr i księgę /live, pobieranie notowań, szeregi USD, profile, analizę zdarzeń i zgodę na AI. 115 testów pytest przeszło lokalnie z kontrolowanymi odpowiedziami. Nie potwierdzono sesji dostawców na komputerze właściciela. Instrukcja Windows bez Dockera w docs/live-setup.md. Widok rynkowy i testy E2E dodano w kolejnym etapie.

## Clarity 1.0 · 15 grudnia 2026

AUTOMATED TESTS PASSED · rozszerzenia ryzyka, reżimu, symulacji i splitów. 136 przypadków Python i 20 Node. Próby kontrolowane.

AUTOMATED TESTS PASSED · FRED, wersjonowane migawki, import 10 i 60 sesji, reakcje oraz eksperymenty. 138 testów Python.

AUTOMATED TESTS PASSED · podpis VAPID, rejestracja i usuwanie subskrypcji na odpowiedź 410, rezerwacja kosztów Claude. 140 Python i 20 Node. Fizyczne doręczenie oraz rzeczywista faktura wymagają odbioru.

AUTOMATED TESTS PASSED · 142 testy Python. Odtworzenie do nowej bazy SQLite, retencja siedmiu kopii automatycznych, wznowienie procesów UTC i benchmarki. Natywne uruchomienie PowerShell pozostaje do sprawdzenia.

AUTOMATED TESTS PASSED · 145 Python. Pełne okno CoinGecko przy zmianie daty, wyszukiwanie SEC poza pierwszymi 100 spółkami, porównania SPY, BTC i ETH, pamięć obliczeń oraz kontekst zdarzenia.

AUTOMATED TESTS PASSED · 146 Python, 20 Node. Trwała pamięć odpowiedzi Claude, kontrola nieuzasadnionej pewności, opis koncentracji i ograniczeń w widoku USD.

AUTOMATED TESTS PASSED · 147 Python. Historia zmian oznaczeń, kolizje giełdowe i nieaktywne notowania. Zmiany wymagają potwierdzonego identyfikatora oraz źródła.

END-TO-END VERIFIED w środowisku testowym · [CI kodu 08a09e3](https://github.com/michelducal-beep/clarity/actions/runs/49532330411) zaliczone. [Macierz bieżącego odbioru](CLARITY_1_0_READINESS.md) ma pierwszeństwo przed opisami historycznymi.

Live USD otwiera się domyślnie. Dodano prywatne połączenie API v1 i korekty z kontrolą zależnych operacji. Lokalnie 149 Python i 20 JS, build poprawny.

Historia dzienna USD i import zdarzeń EODHD do weryfikacji. 152 testy Python i 20 JS, build poprawny. Dane dostawców testowane na kontrolowanych odpowiedziach.

Dodano analizę ekspozycji, obrotu i stabilności, diagnostykę integracji i trwałe ponowienia push. Lokalnie 154 Python i 21 JS. Powtórka E2E po usunięciu podwójnego potwierdzenia w teście.

Dziennik rewizji, historyczne FX, stronicowanie operacji, powrót online i atomowy zapis alertu oraz kolejki. Lokalnie 156 testów Python, 21 JS, TypeScript, build i Ruff przeszły. Na poprzedniej rewizji 45313ca pełne CI zakończone sukcesem.

[Checkpoint 0af09cb](ENGINEERING_COMPLETION_REPORT.md) · 156 Python, 21 JS, 16 kombinacji E2E, CI i Vercel READY. Odbiór całości BLOCKED.

Wznowienie po b479004 · automatyczne obserwacje dla Wpływu i presja spadkowa w Ryzyku. 159 Python, 21 JS. Dane rzeczywiste wymagają osobnego odbioru.

Wydzielenia i pełna wymiana bezgotówkowa, wykres zweryfikowanych reakcji. 161 Python i 21 JS. Wydzielenie i anulowanie przetestowane w Chromium i WebKit z SQLite i PostgreSQL.

Centrum wiedzy, limity pojedynczego przebiegu, datowane karty, 16 serii FRED i rejestr walidacji. 165 Python, 21 JS. Brak danych produkcyjnych w testach.

174 testy Python, 21 JS. Próba restartu po zapisie karty bez duplikatów. Dodano presję wieloźródłową, kontrolę jednostek odpowiedzi i polecenia odbioru Windows. Natywny PowerShell niezweryfikowany.

Badanie zdarzeń w archiwum, estymacja OLS, CAR, AAR, CAAR i bootstrap blokowy. Lokalnie 175 testów Python, 21 JS. Bez deklaracji skuteczności rynkowej.

Wersjonowane ustalenia z niepokrywających się zweryfikowanych obserwacji, wycofanie po spadku pokrycia i filtr czasu w kontekście. 176 Python, 21 JS. Poprawiono niejednoznaczny selektor testu formularza.

Cykliczne zasilanie katalogu z pauzą i wspólnym limitem. 177 Python, 21 JS. Raport i dalszy zakres w ENGINEERING_COMPLETION_REPORT.md. Odbiór rzeczywistych danych i urządzenia pozostaje otwarty.

Windows · a29bc90. Na windows-latest przeszły npm ci, TypeScript, build oraz testy Node. Oba moduły pomocnicze mają unikalne nazwy, a test kontroluje ścieżki z indeksu Git. Poprawiono też wyszukiwanie kart według daty. Test obejmuje 1950 syntetycznych wersji 130 kart w 15 latach i wyklucza nazwy zastąpione oraz przyszłe. Lokalnie 178 testów Python i 22 Node.

