# News Intelligence V2 — odbiór 2026-12-19

**NOT RELEASE READY**. Bazowy develop: `6a2b18174deb52f5618da61218692e470bb7a351`, CI [50435629124](https://github.com/michelducal-beep/clarity/actions/runs/50435629124), success. Nie zmieniano main ani zatwierdzonego DemoApp. AGENTS.md nie ma w repozytorium; zastosowano dyrektywę V2 właściciela z rozmowy.

## Bramki §46 (15 niezależnych wierszy kryteriów, nie procent kodu)

| Bramka | Status | Dowód / brak |
|---|---|---|
| Ruchome 168 h | VERIFIED | dokładna granica UTC, o 1 µs za stary tekst odrzucony; realne Fed i ECB |
| Grupowanie F1 ≥.95 | BROKEN | odłożony kontrolowany challenge 16 par: F1 .667 (4 TP, 0 FP, 4 FN); nowy test wspólnego excerptu PASS, nie rozwiązuje semantycznego holdoutu |
| Encje F1 ≥.95 | PARTIAL | 8 kontrolowanych przypadków F1 1.00, niezależne realne oznaczenia brak |
| Klasyfikacja Macro-F1 ≥.90 | PARTIAL | 150 prostych tytułów Macro-F1 1.00, nowe etykiety V2 bez niezależnego pomiaru |
| Recall ≥.95 | PARTIAL | 12/12 znanych powiązań, 8/8 wykluczeń z 20 syntetycznych, bez niezależnej prawdy rynkowej |
| Kompletność AI ≥95% | BLOCKED_EXTERNAL | 0/50 rzeczywistych generacji |
| 0 krytycznych błędów faktograficznych | BLOCKED_EXTERNAL | walidator testowany kontrolowanie, brak rzeczywistej analizy i zewnętrznego review |
| 0 krytycznych błędów matematycznych | VERIFIED | kontrolowane przypadki referencyjne, bez dowodu rzeczywistej kalibracji |
| 100% krytycznych obliczeń | VERIFIED | 75 wcześniejszych testów ekspozycji + nowe testy ścieżek i wzorów |
| Fallback <3% | BLOCKED_EXTERNAL | rzeczywisty mianownik 0 |
| Ucięte odpowiedzi <2% | BLOCKED_EXTERNAL | rzeczywisty mianownik 0 |
| Jakość ekonomiczna i komunikacyjna ≥90/100 | BLOCKED_EXTERNAL | brak niezależnego eksperta i użytkowników początkujących |
| 50 generacji Qwen3 | BLOCKED_EXTERNAL | brak skonfigurowanego lokalnego Qwen3 8B / GPU |
| 0 nieautoryzowanych zmian UI | VERIFIED | nie modyfikowano źródeł UI, CSS identyczny |
| 0 otwartych P0/P1 | BROKEN | grupowanie, źródła, odbiór modelu i kalibracja nadal otwarte |

**4/15 VERIFIED (26.7%); 3 PARTIAL; 2 BROKEN; 6 BLOCKED_EXTERNAL.** Osobne kryteria V2; nie porównywać bezpośrednio do 14/20 V1. VERIFIED oznacza dowód w podanym zakresie (matematyka i integracje kontrolowane), nie certyfikację jakości finansowej.

## Rejestr modułów §6, priorytet i pozostałe działania

| Etap | Priorytet | Stan | Dowód / zadanie |
|---|---|---|---|
| Pobranie wiadomości | P0 | PARTIAL | Fed 20, ECB 15; Marketaux/SEC bez konfiguracji, FRED niedostępny |
| Walidacja źródeł | P0 | PARTIAL | daty, statusy, błędy transportu; niezależna weryfikacja treści brak |
| Normalizacja | P0 | VERIFIED | 168 h, UTC, migracja v2→v3, 24 równoczesne artykuły |
| Ocena jakości | P0 | PARTIAL | official/media, excerpt vs headline, brak niezależnej klasyfikacji źródeł |
| Deduplikacja | P0 | BROKEN | F1 .667, przypadki synonimiczne nierozpoznane |
| Klastrowanie | P0 | PARTIAL | wersjonowane decyzje i rewizje, niespełniony recall dedup |
| Klasyfikacja | P1 | PARTIAL | 150 kontrolowanych, rozszerzona taksonomia wymaga odbioru |
| Encje i sektory | P1 | PARTIAL | F1 1.0 na 8 + 19 kart; niepełne pokrycie światowe |
| Analiza AI / kolejka | P0 | BLOCKED_EXTERNAL | trwała kolejka testowana, Qwen3 0/50 |
| Mechanizmy gospodarcze | P1 | PARTIAL | conditional references, nie dowód przyczynowości |
| Skala gospodarcza | P1 | PARTIAL | reguły ordinalne oddzielone od portfela, brak kalibracji |
| Powiązanie bezpośrednie | P1 | VERIFIED | tytuł/encje, kontrolowane przypadki |
| Powiązanie pośrednie | P1 | VERIFIED | zweryfikowane relacje, ETF, brak automatycznych fikcyjnych ścieżek |
| Wiedza sektorowa | P1 | PARTIAL | 147/152 kontrolowana recall; zewnętrzne review brak |
| Analogie historyczne | P2 | PARTIAL | wyłącznie archiwalne odniesienia, nie prognozy |
| Bieżące makro | P0 | BLOCKED_EXTERNAL | rzeczywisty FRED nie dostarczył danych |
| Ekspozycja | P1 | VERIFIED | 75 referencyjnych przypadków i niepodwójne zliczanie |
| Ranking | P1 | PARTIAL | additive impact_v2, bez empirycznej kalibracji/UI |
| Scenariusze | P1 | PARTIAL | matematyka warunkowa sprawdzona, szok jawny, nie statystycznie oszacowany mechanizm zdarzenia |
| Notatka dla początkującego | P1 | PARTIAL | wersjonowany kontrakt, brak modelu i użytkowników, nie gwarantuje 60–100 słów |
| Walidacja analizy | P0 | PARTIAL | kontrola cytatów, jednostek, liczb, rodzaju twierdzeń; rzeczywiste review brak |
| Publikacja i chatbot | P1 | PARTIAL | API współdzielone, replay, bez zgody na rozszerzenie widoku |
| Monitoring | P2 | PARTIAL | status źródeł, coverage i kolejki; brak produkcyjnego pomiaru |
| Obserwacja reakcji rynku | P2 | PARTIAL | istniejące OLS/CAR i pokwitowania; brak nowych rzeczywistych dojrzałych obserwacji |
| Walidacja historyczna | P2 | BLOCKED_EXTERNAL | brak niezależnego korpusu ceny/zdarzenie i eksperta |
| Aktualizacja wiedzy/Factory | P2 | VERIFIED | poprzedni test 10 kontrolowanych zatwierdzeń → 1 finding, nie automatyczna prawda |

**5/26 VERIFIED (19.2%); 17 PARTIAL; 1 BROKEN; 3 BLOCKED_EXTERNAL.** Pokrycie implementacji: 26/26 etapów ma co najmniej istniejący mechanizm lub ścieżkę integracji; nie oznacza pełnej funkcjonalności. Wynik jakości ekonomicznej: brak pomiaru.

## Uruchomienie na Windows (w repo, po wcześniejszej konfiguracji Clarity)

```powershell
git switch develop
git pull --ff-only origin develop
.\live.ps1 -Mode Check
.\news_acceptance_v2.ps1
.\news_acceptance_v2.ps1 -PublicSources
.\news_acceptance_v2.ps1 -Model
.\news_acceptance_v2.ps1 -PublicSources -Model
```

Skrypt tworzy izolowaną SQLite, nie sięga do portfela ani kluczy komercyjnych; publiczny test Fed/ECB/FRED bez kluczy tylko po jawnym przełączniku. Model wymaga skonfigurowanego lokalnego Qwen3 8B; brak modelu daje kod 2. Raport JSON zawiera czas, wynik i statusy, szczyt alokacji raportowany przez tracemalloc (nie całkowity RSS), szczyt RSS procesu Python (nie Ollama) oraz próbki VRAM i GPU w trakcie generacji (jeśli nvidia-smi dostępny; nie gwarantują prawdziwego maksimum). Uruchom `ollama ps` i monitoring Windows podczas obliczeń, szczyt RAM Ollama nadal otwarty. Nie publikować .env ani zawartości prywatnego portfela. Weryfikacja integracji z kluczami wyłącznie na sprzęcie właściciela, w istniejących budżetach. 

Regresja przeglądarkowa: Chromium/WebKit 16/16 online/offline (4 szerokości × 2 × 2) i 8/8 chat browser z jawnym statusem unverified_interpretation. Zewnętrzny CI nowej wersji wymaga potwierdzenia po publikacji.

Łączne przełączniki PublicSources+Model oznaczają tylko rzeczywiste pobrane zdarzenia, bez dopełniania fikcyjnymi. W próbie 35 dostępnych klastrów, 0 rzeczywistych generacji, FRED DFF access_denied; peak RSS procesu Python 156069888 B, GPU brak. Próg 50 rzeczywiście zakończonych analiz pozostaje niezrealizowany; raport oddziela próby od realnie wygenerowanych tokenów. Status insufficient_cases przy nieosiągnięciu 50.

Ostateczna lokalna regresja: Python 421/421, Node 25/25, TS/build/Ruff PASS, browser 16/16, chat browser 8/8, chat replay 126/126. Kryteria i status nie zmieniły się po dodaniu 5 regresji. Tabela grup procentowych w FUNCTIONALITY_MATRIX.md. Poprzedni CI 50435629124 success, pierwszy CI V2 50482127448 rozpoczęty.

## V3.0 — 19.12.2026, §63 (odrębny mianownik)

Stan: **NOT_RELEASE_READY**. Baza zdalna 6e61c277, CI 50482482887 success; pierwszy commit V3 74696ea. Nie zmieniono main ani UI. Zamrożony korpus 300 oficjalnych nagłówków Fed 2021–2025 (674 pobrane, 60 z każdego rocznika); 59/60 komunikatów holdout ma deklarowaną minutę publikacji EST/EDT i powiązany URL. To retrospektywne materiały źródłowe, nie niezależne etykiety, ceny lub stan wiedzy historycznej. Izolowany replay 59 artykułów → 59 klastrów → 59 pending; Qwen 0/50, brak konfiguracji i GPU. W osobnej próbie live: Fed niedostępny, ECB 15 (6 w 168 h), FRED DFF access_denied, SEC/Marketaux niekonfigurowane. Poprzednia próba Fed 20 + ECB 15 pozostaje historycznym wynikiem, nie bieżącą dostępnością. Raport źródłowy: NEWS_V3_ACCEPTANCE_EVIDENCE.json.

| §63 | Kryterium | Status | Dowód / ograniczenie |
|---:|---|---|---|
| 1 | Okno 168 h | VERIFIED | regresja granic UTC |
| 2 | Jawne pokrycie źródeł | PARTIAL | realne snapshoty, archiwum Fed; niepełna ciągłość i coverage |
| 3 | Dedup F1 >= .95 | BROKEN | wcześniejszy challenge .667 → .933 po dostrojeniu; nowy kontrolowany 24/24, nie niezależny |
| 4 | Encje F1 >= .95 | PARTIAL | poprzednie 8 przypadków F1 1.0; brak niezależnych etykiet rzeczywistych |
| 5 | Macro-F1 >= .90 | PARTIAL | 150 kontrolowanych 1.0, brak niezależnej klasyfikacji |
| 6 | Recall >= .95 | PARTIAL | 20 kontrolowanych 1.0, brak reprezentatywnego corpus etykiet |
| 7 | >=50 realnych analiz Qwen3 | BLOCKED_EXTERNAL | 59 dostępnych materiałów, 0 generacji |
| 8 | Kompletność >=95% | BLOCKED_EXTERNAL | mianownik 0 |
| 9 | Jakość >=90/100 | BLOCKED_EXTERNAL | brak generacji, review eksperckiego i user test |
| 10 | 0 krytycznych błędów faktograficznych | BLOCKED_EXTERNAL | kontrolowany walidator, brak realnego zbioru ocenionego |
| 11 | 0 krytycznych matematycznych | VERIFIED | kontrolowane wzory i niezależne testy referencyjne; nie kalibracja |
| 12 | Fallback <3% | BLOCKED_EXTERNAL | mianownik 0 |
| 13 | Ucięcie <2% | BLOCKED_EXTERNAL | mianownik 0 |
| 14 | 100% krytycznych testów matematycznych | VERIFIED | kontrolowane ścieżki, ekspozycja, test chronologiczny |
| 15 | Scenariusze empiryczne poza próbą | BLOCKED_EXTERNAL | mechanizm walk-forward, brak odpowiednich rzeczywistych zweryfikowanych zwrotów |
| 16 | 0 nieautoryzowanych zmian UI | VERIFIED | wyłącznie backend, skrypt odbioru, dokumentacja |
| 17 | 0 otwartych P0/P1 | BROKEN | brak dedup progu, modelu, źródeł i kalibracji |

**V3: 4/17 VERIFIED (23,5%), 4 PARTIAL, 2 BROKEN, 7 BLOCKED_EXTERNAL.** V2: 4/15 (26,7%) bez zmiany definicji. Wyniki nie są porównywalnymi procentami ukończenia kodu; progi nie obniżono. Statusy BLOCKED_EXTERNAL dotyczą dowodów na prawdziwych danych, nie całkowitego braku implementacji.

Odbiór właściciela, istniejący skrypt (bez płatnych API):
```powershell
git switch develop
git pull --ff-only origin develop
.\news_acceptance_v2.ps1 -HistoricalCorpus -PublicSources -Model
```
Sam `-HistoricalCorpus -Model` korzysta z 59 zamrożonych rzeczywistych dokumentów, bez aktualnych zapytań do publicznych źródeł. Nie zastępuje testu źródeł; w obu wariantach jakość wymaga niezależnego review. Model 0/50 jest blokadą, nie zaliczonym benchmarkiem. Wariant sam -Model pozostaje kontrolowanym replayem, nie realnym odbiorem.
Regresja V3 P0 CI 50485115342 success. P1 local Python 430/430, Node 25/25, TS/build/Ruff PASS, testy News/Research 40/40; kontrolowany import 10 zatwierdzonych zwrotów kwalifikuje się do próbki, 0 OOS. Raport odbiorowy liczy zakończony transport z dodatnimi tokenami, nie samą próbę lub uciętą odpowiedź. Maks. 60 realnych zdarzeń, stop po 50 zakończonych transportach, kompletność strukturalna oddzielnie >=95% wszystkich prób kwalifikujących się przypadków. Brak realnego transportu: nieobliczalne metryki.

## V5 cross-cutting AI update
No change to V2/V3 News acceptance gates, taxonomies, corpus, real-source or event calibration evidence. Event research now requires returned news within the same request; dependency failure stays explicit. V5 separate LLM_RELEASE_ACCEPTANCE.md records 2/29 gates (6.9%, not product readiness) and 0 actual Qwen syntheses. Existing news_acceptance_v2.ps1 extended, not replaced. RELEASE_READY remains false.
