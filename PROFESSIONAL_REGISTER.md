# Clarity · rejestr prac nad analizą portfela

## 1. Stan bazowy i sposób pomiaru

GitHub develop i upgrade/intelligence-professional wskazywały przy pobraniu na b07e75e1e98e1d8b81acd641ba405f338480bf3b. Czysta kopia zdalna. Brak wglądu w niezapisane zmiany i konfigurację właściciela. Linux, Python 3.12.14 z backend/linux-py312.lock i Node 24.22.3. Kopia bazowa do powtórzeń przechowuje ten sam commit.

Przegląd objął PWA DemoApp (src/app.tsx), FastAPI (main, live), księgę i wycenę USD, SQLite/Postgres, archiwum i procesy newsroom/news_events, graf knowledge, historię i ryzyko live_features/quant, scenariusze quant_lab, SEC i EODHD, routing, lokalny kontekst i kontrolę odpowiedzi oraz konfigurację CI. Dokumenty README, FUNCTIONALITY_MATRIX, QUANTITATIVE_MODEL_REGISTRY, NEWS_INTELLIGENCE_ARCHITECTURE, FINANCIAL_METHODOLOGY, CLARITY_AI_COMPLETION_REGISTER, trzy raporty V8.1 i SECURITY_AUDIT traktowano jako opis historyczny.

* Frontend bazowy przeszedł npm ci, check, 30/30 testów Node, build i npm audit (0 zgłoszeń).
* Nowy zestaw autorski 34 pytań dał 26 zgodnych planów w bazie. Kryterium obejmuje tryb, minimalne narzędzia, brak narzędzi portfelowych w planie publicznym, unikalność i budżet. Nie ocenia odpowiedzi modelu.
* Qwen3 przez Ollamę jest obecny w providers.py. claude_analysis.py korzysta z ANTHROPIC_MODEL. Sam kod nie identyfikuje modelu zainstalowanego u właściciela. Oddzielny kanał Claude wymaga włączenia i zgody. Zachować rozdział publicznego artykułu i prywatnego portfela.
* Istnieją trwałe zadania, rewizje, deduplikacja, stronicowanie, limity, walidacja źródeł i harmonogram. Brakuje odstępu po powtarzanych błędach źródła. last_published pozwala odświeżyć stary temat bez nowej treści. Ranking skali zdarzeń wyprzedza świeżość także na stronie głównej.
* Wskaźnik /100 opiera się na heurystyce powiązań. exposure obejmuje całą wagę ETF. Skład częściowy nie uprawnia do przypisania tej wagi emitentowi. Brakuje jednego profilu, odrębnej miary rozpoznanego udziału i czytelnego rozdziału niepewności. Ryzyko Eulera już istnieje i nie mierzy skutku wiadomości.
* Publiczny plan scenariusza może wskazać prywatny bootstrap, odrzucany później przez wykonawcę. Analiza pojedynczej spółki stosuje wskaźniki przemysłowe także w sektorze finansowym, choć porównanie spółek już stosuje filtr. Otwarta walidacja rzeczywistych danych, sprzętu, modeli i języka.

## 2. Profil i mapowanie · wdrożone częściowo

Bazowe pytest 751/751, chat_benchmark 150/150 (symulowany model), taksonomia 150/150, dopasowanie kontrolne 12 TP bez FP i FN w 20 przypadkach. Final challenge F1 0,9333, jedna niewykryta para bez identyfikacji giełdy. Nie rozluźniano reguł zgodności pod tę parę.

Dodano prywatny profil na żądanie dashboard-news z identyfikatorem zależnym od migawki, metadanych i składów ETF, HHI, lukami danych i rozdzieleniem udziałów kapitału. Testy profilu i news_events przeszły 100/100. Przykład kontrolny daje 28% rozpoznanego udziału przy 100% powiązanych pozycji. Nieznane wagi pozostają puste. Brak automatycznej identyfikacji faktycznej waluty przychodów, kapitalizacji, pełnego grafu wielopoziomowych funduszy w wiadomościach i ekspozycji makro.

## 3. Harmonogram i czas zdarzenia · wdrożone w ramach istniejącego archiwum

newsroom zapisuje kolejne niepowodzenia i termin wznowienia per źródło (15 min × 2 do 6 h). Przerwa obowiązuje przy odpytywaniu przez poll_source. Zachowano budżety, stronicowanie i izolację awarii. news_events zapisuje datę późniejszej publikacji zmienionej treści pod tym samym identyfikatorem. To sygnał redakcyjny, nie dowód zmiany ekonomicznej. Przedruk lub zmiana samej daty nie odnawia wieku. Starsze rekordy bez tej informacji korzystają z pierwszej publikacji. Testy wiadomości i profilu 150/150. Nadal otwarte są tożsamość wzmianek poza oknem grupowania, korekty bez nowej daty publikacji i reprezentatywna walidacja wielojęzyczna.

## 4–5. Ryzyko i agregacja · częściowe

market_sensitivity.context dołącza do prywatnego szczegółu zdarzenia opisowy model SPY i wyniki dla wspólnej macierzy aktywów. Portfel wykorzystuje pełne bieżące wagi. Miary nie przewidują kierunku ceny po informacji. Testy profilu i quant* 188/188, w tym odwrócenie zależności w końcowych 30 obserwacjach, ekstremum, waluta, brak historii i odcięcie dnia publikacji. Kontrolne, bez kalibracji rynkowej. Brak wiarygodnej historii prognoz konsensusu. Bez niej zaskoczenie pozostaje nieznane.

Próba online news_v2_acceptance z publicznymi źródłami na 6145505 przetworzyła Fed 20 i EBC 15 wpisów (4 i 7 w oknie 168 h), FRED zgłosił sukces dla DFF. Odtworzenie historyczne 59 materiałów, bez pomiaru reakcji rynku. Preflight nie wykrył skonfigurowanego modelu (ConnectError). Brak kluczy SEC/Marketaux i indywidualnych usług cenowych.

## 6. Noty i transmisja · częściowe

13 warunkowych kanałów z kontrargumentami i wskaźnikami do obserwacji w feedzie i szczególe. Zgodność kategorii nie tworzy pozycji. Poziom B dotyczy jakościowego powiązania przy udokumentowanej relacji, poziom C oznacza brak podstaw do wyceny wpływu. Sprzeczne hipotezy nie wybierają pierwszego kierunku ani terminu. Testy profilu i news_v2 przeszły 26/26. Nie przeprowadzono niezależnej recenzji treści ani weryfikacji trafności scenariuszy.

## 7. AI i analiza spółek · częściowe

34/34 planów wobec 26/34 w kopii bazowej. Testy profilu, chat, ai i live 288/288. Router kieruje m.in. pytania o płynność, makro portfela, niespodzianki wynikowe, łańcuchy dostaw i scenariusze publiczne do właściwszych źródeł. Dodano filtr archiwum CPI/PCE/GDP/payrolls, kontekst do lokalnej syntezy, warunkową notę bez modelu, kontrolę jednostek i skali liczb w ścieżce Claude, wzorce niedozwolonych twierdzeń o konsensusie, filtr sektora i zgodności okresów oraz capex/przychody. Ograniczenia obejmują reguły leksykalne, brak dowodu poprawności semantycznej, brak testu działającego Sonnet/Qwen i brak automatycznego wysyłania zapytań do chmury. Scenariusze DCF wymagają jawnych danych użytkownika.

## 8. Widok wiadomości i AI · wdrożone w DemoApp

NewsResearch, research-news.css i integracja app.tsx. Widok startowy ogranicza wiadomości do 24 h. Zakładki rozdzielają pierwsze publikacje, zmiany treści, archiwum i nakładający się zbiór analiz AI. Rozwinięcie profilu pokazuje wagi i HHI. Widok szczegółowy oddziela udział, siłę zdarzenia, warunki i ograniczenia. Pomocniczy wskaźnik /100 pozostaje w opisie metody. Czat pokazuje źródło zdarzenia i przebieg wywołań. TypeScript, build i 30/30 testów Node zaliczone.

Podczas próby E2E Chromium zapisało 30 błędów 401 dla /favicon.ico, po czym zwracało 429 także w teście autoryzacji. Dodano jawne odwołanie do publicznej ikony PWA w index.html, bez zmian limitera. Po poprawce kontrola 401 i 403 przeszła przy szerokościach 320 i 390. Przycisk otwierający czat przeniesiono nad kalendarz po wykryciu zasłaniania treści na zrzucie mobilnym. Wstępny równoległy przebieg czatu WebKit przekroczył czas oczekiwania na widoczność nawigacji przy 430 px. Wynik powtórki odnotowano w raporcie.

## 9. Sprawdzenia przekrojowe · kontrolne

Dodano 44 niezależnie opisane oczekiwania testowe dla syntetycznych nagłówków, łącznie z przypadkami braku udokumentowanego połączenia. Pokrycie obejmuje powiązania, kwoty względne, warunkową transmisję i odmowę prognozy. Osobne testy symulują powtórki, zmianę treści, błędy źródła i konflikt kierunków. Zestaw 34 pytań jest w professional_benchmark.py. Testy profilu, korpusu i kalendarza 59/59.

Po przeglądzie błędów odczytu kart sektorowych rozszerzono słownik dla wyszukiwania bez tworzenia powiązań z aktywami. Wersja biblioteki 2. Kontrolne pytania o wybrany artykuł nie zmieniają zakresu po słowach w nagłówku. Tryb portfelowy po jawnym pytaniu używa tego samego wydarzenia. Wybrane terminy BLS dostarczają scenariusz warunkowy również przy braku syntezy. Brak wartości faktycznej do czasu potwierdzenia, bez domyślnych oczekiwań.
