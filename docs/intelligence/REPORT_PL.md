# Clarity · raport wdrożenia News Intelligence i Clarity AI

[PR #2 do develop](https://github.com/michelducal-beep/clarity/pull/2) · [Historia i dalsze prace](../../PROFESSIONAL_REGISTER.md) · [Dane z pomiarów](evidence.json) · [CI kodu aplikacji](https://github.com/michelducal-beep/clarity/actions/runs/51371996824)

**Rekomendacja dla właściciela**. Gałąź jest gotowa do przeglądu i lokalnej oceny. Najważniejsza zmiana dotyczy odpowiedzi na pytanie, jakiej części portfela dotyczy dana wiadomość. Aplikacja podaje rozpoznany udział, wskazuje podstawę powiązania i pokazuje, kiedy nie da się wiarygodnie określić reakcji ceny. Odbiór produkcyjny pozostaje otwarty. Brakuje niezależnej kalibracji rynkowej i wyników rzeczywistych modeli językowych.

## 1. Stan początkowy

Przy pobieraniu oba zdalne odgałęzienia, `develop` i `upgrade/intelligence-professional`, wskazywały `b07e75e1e98e1d8b81acd641ba405f338480bf3b`. Pracowałem na osobnej kopii GitHub. Nie miałem dostępu do lokalnego środowiska właściciela ani jego niezapisanych zmian. Poprzednie raporty posłużyły do ustalenia zakresu powtórnych prób.

Clarity miało działającą PWA w React, FastAPI, SQLite i PostgreSQL, archiwum z rewizjami, zadania modelu, graf powiązań, analitykę ryzyka, scenariusze i integracje Ollama oraz Anthropic. Zidentyfikowałem cztery problemy wpływające na interpretację wyników.

* Cała pozycja w funduszu mogła pojawić się jako powiązana z emitentem przy śladowym udziale jego akcji. Wskaźnik /100 łatwo było odczytać jako skalę straty.
* Data kolejnego wydania mogła odmłodzić historię. Błędy źródeł nie powodowały osobnych, rosnących przerw w odpytywaniu.
* Plan dla pytania publicznego mógł wskazać prywatne narzędzie odrzucane później przez wykonawcę. Nagłówek zdarzenia mógł zmienić intencję. Filtry fundamentalne różniły się między analizą jednej spółki a porównaniem.
* Ekran zestawiał rangę, świeżość i ekspozycję bez czytelnej informacji o niepełnym składzie funduszu. Brakowało wspólnego profilu łączącego szczegół i listę.

## 2. Zmiany w kodzie i interfejsie

| Commit | Moduły | Rezultat |
|---|---|---|
| `6de0090` | PROFESSIONAL_REGISTER.md | Stan początkowy, ścieżki wykonania i luki |
| `696c3f0` | backend/portfolio_profile.py, live.py, live_context.py | Prywatny profil przy odczycie, bieżące wagi, HHI, pokrycie ETF, identyfikator danych i atrybucja |
| `6145505` | newsroom.py, news_events.py, live_context.py | Trwałe przerwy od 15 minut do 6 godzin, wiek z pierwszej publikacji lub późniejszej zmiany treści |
| `9fa40af` | market_sensitivity.py, live_context.py | Wspólne obserwacje, beta względem SPY, niepewność i diagnostyka poza próbą estymacji |
| `3ae06eb` | transmission.py, economic_intelligence.py | 13 mechanizmów ekonomicznych z warunkiem, kontrargumentem i sygnałem do obserwacji. Jawna niepewność przy sprzecznościach |
| `0b29ca2` | chat_router.py, portfolio_chat.py, chat_guard.py, claude_analysis.py, financial_analysis.py | Wybór źródeł, kontekst wybranego zdarzenia, kontrola liczb i konsensusu, filtry okresów i sektorów |
| `7ae7c70` | src/NewsResearch.tsx, src/app.tsx, src/research-news.css, index.html, tests/release_browser.py | Filtry czasu, profil i źródła, szczegóły metod, ślad narzędzi czatu, nawigacja klawiaturą i poprawka ikony |
| `033f45e` | economic_calendar.py, sector_mechanisms.json, professional_benchmark.py, tests/test_research_corpus.py, tests/test_professional.py w backend/ oraz obsługa kontekstu | Zestawy kontrolne, neutralizacja tekstu tytułu w wyborze trybu, rozszerzenie wyszukiwania kart i scenariusze wybranych publikacji BLS |

**News Intelligence.** Widok początkowy obejmuje 24 godziny. Filtry odróżniają pierwsze publikacje, zmiany treści, archiwum i nakładający się zbiór analiz AI. Zmiana tekstu może być redakcyjna. Zmiana samej daty nie odnawia wieku. Dopasowanie kategorii nie tworzy automatycznie relacji z aktywem. Nota rozdziela obserwację, możliwy mechanizm, horyzont i warunki podważające interpretację. Termin w kalendarzu nie potwierdza odczytu.

**Clarity AI.** Reguły PL/EN wybierają m.in. makro, historię, ryzyko, skład ETF i powiązania. Wybór zdarzenia wiąże jego treść z kontekstem, a użycie portfela wymaga odpowiedniego zakresu pytania. Gdy brakuje modelu, pozostaje analiza regułowa. Zachowano lokalną Ollamę oraz osobno włączaną ścieżkę Claude z limitem wydatków, zgodą i instrukcją 1.7. Sprawdzane są m.in. identyfikatory dowodów, jednostki i wybrane nieuzasadnione twierdzenia o oczekiwaniach rynku. Kontrole leksykalne mogą przepuścić parafrazę lub odrzucić poprawny tekst. Nie wdrożono automatycznego przekazywania trudnych pytań do chmury. Kod integracji nie potwierdza wersji lokalnego Qwen ani dostępu do wybranego Sonnet.

**Widok po zmianach.** Materiały pochodzą z Chromium z danymi testowymi. Na telefonie przycisk czatu przeniesiono nad kalendarz, aby odsłonić treść. Szczegóły metody można rozwinąć bez opuszczania zdarzenia.

| Lista | Szczegół |
|---|---|
| [Telefon, 390 px](chromium-feed-390.png) | [Telefon, 390 px](chromium-note-390.png) |
| [Komputer, 1440 px](chromium-feed-1440.png) | [Komputer, 1440 px](chromium-note-1440.png) |

## 3. Jak interpretować liczby

Przykład kontrolny zakłada 20% bezpośrednio w spółce i 80% w ETF z udziałem tej spółki równym 10%. Z wiadomością wiążą się obie pozycje, czyli 100% kapitału. **Rozpoznany udział spółki wynosi 28%** według wzoru 20% + 80% × 10%. Gdy wymieniono również cały ETF, jego skład nie jest doliczany ponownie. Niepełny skład pozostawia nieznaną część. Brak koniecznej ceny blokuje wagi. HHI = Σwᵢ² opisuje koncentrację obecnych pozycji w USD bez gotówki. Dzisiejszy skład portfela może odbiegać od stanu z dnia publikacji.

Poziom B opisuje uzasadniony jakościowo kanał. C sygnalizuje niedostateczne dowody. Dla wpływu na zwrot utrzymano C. Wskaźnik /100 pozostał pomocniczą heurystyką powiązań. Brak spójnych danych o konsensusie sprzed publikacji i historycznych błędach wyklucza standaryzację zaskoczenia. Oczekiwany zwrot i prawdopodobieństwo pozostają puste.

Model OLS dopasowuje rᵢ = αᵢ + βᵢ r_SPY + εᵢ na 150–252 wspólnych zwrotach sprzed dnia publikacji UTC. Obsługuje różne amerykańskie akcje i ETF w USD z lokalnej historii skorygowanych cen EODHD. Nie pobiera brakującej historii. Stosuje wspólny panel dla zwrotu portfela Rw, bez przeskalowywania niepełnego zestawu. Raportuje błąd standardowy HC1, betę z ostatnich 60 obserwacji i MAE z odłożonych 30 obserwacji względem średniej treningowej. Zrealizowany w tym samym czasie ruch SPY daje przewagę informacyjną w tej diagnostyce. HC1 nie koryguje autokorelacji. Zmienność portfela wynika z wᵀΣw pod pierwiastkiem. Wkłady Eulera opisują ryzyko. Żaden z tych wyników nie identyfikuje skutku wiadomości.

Dodano kontrolę okresów dla konwersji gotówki, marży FCF i nakładów do przychodów. Dodatkowe wskaźniki przemysłowe są wstrzymywane m.in. dla banków i REIT. DCF wymaga jawnych założeń. Dalsze szczegóły zawierają [metody finansowe](../../FINANCIAL_METHODOLOGY.md), [rejestr modeli](../../QUANTITATIVE_MODEL_REGISTRY.md), [architektura News](../../NEWS_INTELLIGENCE_ARCHITECTURE.md) i [kontrakt API](../../API_CONTRACTS.md).

## 4. Wyniki i ograniczenia prób

Linux, Python 3.12.14 z ograniczeniami wersji linux-py312.lock, Node 24.22.3. Kopię bazową uruchomiono oddzielnie. [GitHub Actions dla kodu 033f45e](https://github.com/michelducal-beep/clarity/actions/runs/51371996824) zaliczył również Linux z Node 22 i Windows, w tym kontrolę natywnego programu startowego.

| Pomiar | Baza | Po zmianach | Zakres |
|---|---:|---:|---|
| pytest | 751 / 751 | 806 / 806 | 45,88 s oraz 68,75 s. W obu po dwa ostrzeżenia o przestarzałym użyciu Starlette TestClient. W końcowym XML zero pominiętych |
| TypeScript, build, Node | 30 / 30 | 30 / 30 | check i build poprawne w obu |
| Dobór narzędzi PL/EN | 26 / 34 | 34 / 34 | Tryb, wymagane narzędzia, izolacja portfela, unikalność, do 12 wywołań |
| Czat z atrapami | 150 / 150 | 150 / 150 | 72 odpowiedzi z danymi częściowymi i 78 z niezweryfikowaną interpretacją w obu wersjach |
| Rozpoznanie kategorii | 150 / 150 | 150 / 150 | Syntetyczne nagłówki |
| Wyszukanie karty sektora | 147 / 152 | 152 / 152 | Słownik poprawiony po obejrzeniu błędów w tym zestawie |
| Trafność jawnych powiązań | 20 / 20 | 20 / 20 | 12 trafień, bez fałszywych alarmów i przeoczeń |
| Deduplikacja, F1 | 1,000 / 0,933 | 1,000 / 0,933 | Odpowiednio 24 i 16 par. W trudniejszej próbie 7 trafień, 0 fałszywych alarmów, 1 przeoczenie dotyczące nienazwanej giełdy BTC |
| Nowy zestaw wiadomości | brak kontraktu | 44 / 44 | Syntetyczne przypadki makro, spółek, surowców, handlu, walut, krypto, ETF oraz braku związku |

**Granice benchmarków.** [44 przypadki](../../backend/tests/test_research_corpus.py) sprawdzają rozpoznany kapitał, aktywa, mechanizm, obecność warunku i kontrargumentu oraz wstrzymanie nieuzasadnionych prognoz. Sprzeczność jest w tym zestawie wstrzykiwana. [Osobne testy](../../backend/tests/test_professional.py) obejmują m.in. konflikty, ponowne publikacje, przerwy dostawcy, wspólny panel, zmianę zależności w końcówce próby, skrajne ruchy, waluty i odcięcie czasowe. [34 pytania](../../backend/professional_benchmark.py) oceniają plan, bez oceniania prozy modelu. To własne zestawy rozwojowe. Brak niezależnych ocen merytorycznych, stylistycznych, kosztu i czasu generacji Qwen lub Sonnet.

**Integracja.** PWA zaliczyła 16 kombinacji Chromium i WebKit, szerokości 320, 390, 430 i 1440 px, online i offline. Lokalny serwer i testowe dane. Kontrole obejmują prywatne API i nawigację. Pierwsze próby ujawniły wyczerpanie limitu przez żądania ikony oraz zasłonięty kalendarz. Po poprawkach przeszły m.in. 401 i 403. W równoległej próbie czatu WebKit przy 430 px przekroczył limit czasu. Osobna powtórka przeszła przy ośmiu kombinacjach silnika i szerokości oraz na ścieżkach trzech pytań i kalendarza przy 390 px. WebKit w Linuxie korzystał z lokalnych bibliotek i pominięcia wstępnej kontroli bibliotek hosta. Niezależny przebieg CI zakończył się powodzeniem. Brak prób na fizycznym iPhonie.

**Baza.** W GitHub Actions przeszły budowanie Compose, diagnostyka, health, status, PWA, pg-backup i pg-restore. Dodatkowy lokalny build w Cloud zatrzymał się na certyfikacie proxy, a po udostępnieniu zaufanego CA w kopii roboczej na braku miejsca w sterowniku VFS. Pierwsza izolowana konfiguracja PostgreSQL z tmpfs nie wystartowała. Powtórka z osobnym wolumenem, wczytanym schema.sql i backendem poza kontenerem zwróciła HTTP 200 na /health, /status i POST /live/dashboard-news z profilem demo valued. Odtworzenie pustej bazy PostgreSQL 16 do odrębnej bazy kontrolnej powiodło się. Żadna z lokalnych zmian konfiguracji kontenerów nie trafiła do kodu.

**Bezpieczeństwo.** Ruff w zakresie CI przeszedł. npm audit i pip-audit dla przypiętych wersji nie zgłosiły znanych podatności. Zachowano kontrolę zgody dla Claude, odseparowanie prywatnego profilu od archiwum i domyślnie wyłączone udostępnianie agregatów. Nie wykonano zewnętrznego audytu bezpieczeństwa.

**Rzeczywiste integracje.** Próba News pobrała 20 wpisów Fed i 15 EBC, w tym odpowiednio 4 i 7 w oknie 168 godzin. Dostawcy zwrócili wycinki bez gwarancji kompletności. Parser odczytał 313 terminów BLS bez odrzuconych rekordów oraz 8 orientacyjnych terminów FOMC. We wcześniejszym przebiegu publicznym na `6145505` działała również seria DFF z FRED. Odtworzono 59 materiałów historycznych bez pomiaru zwrotów. Brak skonfigurowanego SEC i Marketaux oraz dostępnego lokalnego modelu. Próba News zwróciła **BLOCKED_EXTERNAL** i **release_ready=false**.

**Ryzyko i szybkość.** Na danych symulowanych VaR 95% dał 13 przekroczeń w 245 obserwacjach, przy oczekiwanych 12,25. Rzadkie przejścia ograniczają wnioskowanie. Oceny ryzyka, optymalizacji brutto, kosztu 20 pb i symulacji mają status evaluated_not_certified. W pięciu pomiarach po rozgrzaniu mediana i maksimum dla 50 aktywów × 2520 obserwacji wyniosły 246,15 i 269,61 ms. Odczyt 20 000 wiadomości zajął 94,73 i 173,69 ms, ostatnich 50 odpowiednio 0,76 i 1,16 ms. Są to lokalne pomiary funkcji.

**Porównanie z prostą średnią.** Odtworzenie syntetycznego przykładu z test_market_panel_and_holdout, 180 obserwacji i ziarno 42. Przy stałej zależności y = 2x błąd bezwzględny MAE na ostatnich 30 obserwacjach był bliski zeru wobec 1,464% dla średniej. Przy zmianie na y = −x w ostatnich 30 obserwacjach wynik pogorszył się do 2,225% wobec 0,762% dla średniej. Model rynku przegrywa w tym przypadku mimo znajomości bieżących zwrotów SPY. To kontrola zachowania algorytmu przy zmianie reżimu.

**Koszt czasowy czatu.** Pierwsze mediany z atrapami wyniosły 47,74 ms w bazie i 68,62 ms po zmianach przy zmiennym obciążeniu. Powtórzenie kolejno dla bazy, gałęzi, gałęzi i bazy dało 37,05 / 40,22 / 41,23 / 35,59 ms. Każda próba zaliczyła 150 przypadków. W powtórkach gałąź była wolniejsza o około 4–5 ms. Potrzeba więcej prób i profilowania. Node zgłaszał też ostrzeżenia o ponownym parsowaniu modułów JavaScript.

**Kontrola pakietu źródłowego.** Pierwsze uruchomienie npm test bez katalogu .git dało 29/30. Test tests/module-names.test.cjs korzystał z git ls-files. W repozytorium zachowano ten mechanizm. Po rozpakowaniu ZIP test sprawdza dostarczone pliki z pominięciem katalogów generowanych i bez podążania za dowiązaniami. Po poprawce uzyskano 30/30 w obu trybach, a próba z kolizją src/App.js i src/app.tsx została prawidłowo odrzucona. To zmiana wyłącznie w teście i dokumentacji po pomiarach kodu aplikacji.

## 5. Ocena przed i po

Skala porządkowa 0–10 dotyczy gotowości technicznej w opisanym zakresie. 0–2 oznacza brak działającej funkcji, 3–4 prototyp z istotną luką, 5 działającą ścieżkę z ograniczonymi kontrolami, 6 integrację z powtarzalnymi testami i brakami walidacji, 7 solidne pokrycie także sytuacji błędnych na ścieżce użytkownika, 8 dodatkową niezależną weryfikację w kilku środowiskach. 9 wymaga szerokiego odbioru na rzeczywistych danych i urządzeniach, 10 spełnienia wszystkich ustalonych kryteriów w zakresie działania. To osąd inżynierski. Brak pomiaru poprawy pozostawia ocenę bez zmiany. Nie sumuję ocen.

| Obszar | Przed | Po | Podstawa i główna luka |
|---|---:|---:|---|
| Pobieranie wiadomości | 6 | 7 | Archiwum i limity, teraz ponawianie po awarii i próba Fed/EBC. Nieznana kompletność |
| Znajomość portfela | 5 | 7 | Profil w API i UI, HHI, odcięcie niepełnej wyceny. Bez geografii przychodów |
| Trafność dla aktywa | 6 | 7 | 20 jawnych przypadków i 44 projekcje z kontrolą udziału. Ograniczony słownik |
| Transmisja ekonomiczna | 4 | 6 | 13 warunkowych kanałów i konflikt kierunków. Brak niezależnej oceny ekonomicznej |
| Ilościowy wpływ zdarzeń | 3 | 4 | Diagnostyka SPY i odcięcie daty. Nadal brak skalibrowanego zwrotu zdarzenia |
| Agregacja portfela | 5 | 6 | Rozdział kapitału, wspólny panel i test ETF. Jeden poziom składu |
| Jakość not | 4 | 6 | Kontrargument, warunek i wskaźnik do obserwacji. Brak recenzji analityka |
| Clarity AI | 5 | 6 | Plany 26 → 34, 150 prób z atrapą. Bez pomiaru jakości generacji |
| Fundamenty | 5 | 6 | Test okresów i filtr sektorowy. Brak nowych modeli dla banków i REIT |
| Makroekonomia | 5 | 6 | Filtr publikacji, scenariusze i próba kalendarzy. Brak konsensusu |
| Wycena | 5 | 5 | Zachowane kontrole DCF, brak nowej weryfikacji na spółkach |
| Analityka portfela | 6 | 6 | Testy quant i dodatkowa beta. Brak niezależnego pomiaru po kosztach |
| Jakość danych | 5 | 6 | Kontrola czasu, składu i okresu. Pozostają korekty i luki historii |
| UX/UI | 6 | 7 | Nowe ścieżki, 16 kombinacji PWA, korekta zasłaniania treści. Brak odbioru urządzeń |
| Bezpieczeństwo | 7 | 7 | 401/403, budżety, zakres publiczny i audyty zależności. Bez zewnętrznego audytu |
| Niezawodność | 6 | 7 | Wznowienie źródeł, CI i odtworzenie PostgreSQL. Brak długiego testu obciążenia |
| Pokrycie testami | 7 | 8 | 55 dodatkowych przypadków pytest, przeglądarki i CI na dwóch systemach. Brak pomiaru pokrycia linii i niezależnej próby modeli |

## 6. Bezpieczne pobranie, uruchomienie i wycofanie

1. Zachowaj poprzedni katalog, historię lokalną, prywatny plik backend/.env, kopię bazy i eksport portfela przeglądarki. Użyj [procedury kopii](../setup.md). Nowy katalog nie izoluje pamięci przeglądarki dla tego samego adresu. Do pierwszej próby wybierz osobny profil przeglądarki i pustą bazę. Sprawdź odziedziczone DATABASE_URL i CLARITY_DB.
2. Pobierz gałąź do nowego katalogu. Porównaj HEAD z [listą commitów PR](https://github.com/michelducal-beep/clarity/pull/2/commits). Poniższe ostatnie polecenie ma zakończyć się kodem 0. Przerwij, jeśli kod aplikacji nie jest przodkiem pobranej wersji. Plik Clarity-PWA.zip wewnątrz repozytorium jest starszym artefaktem.

```sh
git clone --branch upgrade/intelligence-professional --single-branch https://github.com/michelducal-beep/clarity.git clarity-intelligence
cd clarity-intelligence
git log -1 --oneline
git merge-base --is-ancestor 033f45e96511137a6f09c61ea15d71644312e503 HEAD
```

Jeśli korzystasz z dołączonej paczki źródłowej ZIP, rozpakuj ją do nowego katalogu i przejdź do folderu zawierającego live.ps1. Pomiń polecenia Git. Kompilacja z archiwum bez metadanych Git domyślnie oznacza wersję jako lokalną.

3. Na Windows z Pythonem 3.12 i Node 22.13+ uruchom w PowerShell `./live.ps1 -Mode Check`, potem `./live.ps1`. Szczegóły w [instrukcji Windows](../live-setup.md). Dla instalacji z Docker Compose v2 z obsługą --wait i Pythonem 3.12 użyj `sh setup.sh`, następnie `sh doctor.sh`. Wybierz jeden sposób i wolny port 8000. Otwórz http://127.0.0.1:8000/ bez wystawiania API do internetu.
4. Sprawdź widok News z przykładem, następnie z pustym portfelem. Porównaj wagę pozycji z udziałem przez ETF, brak ceny, czas aktualizacji i dane źródłowe. Otwórz szczegół i zadaj pytanie publiczne oraz pytanie o własny portfel. Sprawdź rozdział zakresów i informację o braku modelu. Po zmianie wersji odśwież PWA i sprawdź wersję zasobów.
5. Nie ma nowej migracji schematu ani dodatkowych zależności wykonawczych. Zachowaj własne sekrety lokalnie. Domyślne NEWS_INTERVAL_MINUTES=0 wyłącza harmonogram. Wartość od 15 uruchamia cykliczne odczyty z limitami dostawców. Dla zainstalowanego Qwen ustaw OLLAMA_URL i dokładną nazwę OLLAMA_MODEL, np. qwen3:8b tylko jeśli znajduje się na liście Ollamy. Zachowaj CLARITY_CLOUD_AI_ENABLED=0 oraz CLARITY_SHARE_AGGREGATES=0 do czasu świadomej decyzji. Nie załączaj pliku .env, prywatnych odpowiedzi ani pełnych raportów operatora do PR.
6. Wycofanie wymaga zatrzymania instancji przez Ctrl+C lub `sh stop.sh`, powrotu do poprzedniego obrazu lub oddzielnej kopii `b07e75e` i ponownego zbudowania PWA. Zachowaj wolumen. Przed ewentualnym odtworzeniem danych sprawdź kopię w osobnej bazie.

## 7. Jak powtórzyć weryfikację

W świeżym katalogu bez prywatnej konfiguracji, w aktywnym środowisku testowym Python 3.12, powtórz poniższe polecenia w Bash. Pełny przebieg z przeglądarkami i PostgreSQL opisuje [workflow](../../.github/workflows/checks.yml).

```sh
python -m pip install -r backend/requirements-test.txt -c backend/linux-py312.lock
npm ci && npm run check && npm test && npm run build
ruff check --select E9,F63,F7,F82 backend tests setup_demo.py live_doctor.py
(cd backend && python -m pytest -q)
python backend/professional_benchmark.py
python tests/chat_benchmark.py
python backend/news_v2_acceptance.py --quantitative --historical-corpus
OPENBLAS_NUM_THREADS=1 python backend/benchmarks.py
```

Do powtórki nowego zestawu pytań na bazie uruchom z katalogu gałęzi w Bash poniższe polecenia. Wymagają wolnego katalogu obok repozytorium.

```sh
git worktree add --detach ../clarity-base b07e75e
bench="$PWD/backend/professional_benchmark.py"
(cd ../clarity-base && PYTHONPATH=backend python - < "$bench")
```

**Odbiór właściciela.** W PowerShell po konfiguracji lokalnej uruchom najpierw Preflight. Po sprawdzeniu zakresu danych i kosztu dostawców uruchom kolejne tryby. Zapisuj każdy przebieg do osobnego pliku poza Gitem. Sprawdź status wewnątrz raportu.

```powershell
./clarity_intelligence_acceptance.ps1 -Mode Preflight -ReportPath acceptance_reports/v81-preflight.json
./clarity_intelligence_acceptance.ps1 -Mode Smoke -AllowProviderRequests
./clarity_intelligence_acceptance.ps1 -Mode News -AllowProviderRequests
./clarity_intelligence_acceptance.ps1 -Mode Full -AllowProviderRequests
```

Te tryby nie poświadczają dostępu do Claude. Do odrębnego, odpłatnego testu wyłącznie na publicznym artykule wykorzystaj prywatnie ustawione ANTHROPIC_API_KEY, ANTHROPIC_MODEL z identyfikatorem Sonnet dostępnym na koncie, limit kosztu oraz CLARITY_CLOUD_AI_ENABLED=1. W testowej pustej księdze sprawdź odmowę bez zgody na POST /live/explain, a po udzieleniu zgody zweryfikuj źródła, jednostki, brak danych prywatnych, obciążenie i obsługę błędu dostawcy. Wyłącz dostęp po teście. Niezależny recenzent powinien dla obu modeli ocenić każde twierdzenie wobec danych dostępnych w danym momencie i przeanalizować błędy również przy poprawnym planie narzędzi.

W [rejestrze kontynuacji](../../PROFESSIONAL_REGISTER.md) znajdują się osobne warunki zamknięcia prac zablokowanych, częściowych i niewdrożonych. PR pozostaje otwarty bez scalenia.
