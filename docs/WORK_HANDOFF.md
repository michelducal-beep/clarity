# Clarity — przekazanie projektu dla ChatGPT Work / Codex

## Mandat
Użytkownik jest informatykiem i buduje prywatne demo fintech. Realizuj samodzielnie wszystkie możliwe prace programistyczne, nie pytaj o zatwierdzenie rutynowych decyzji. Zostaw konkretne miejsca integracji wymagające kluczy, instalacji, licencji lub dostępu do urządzeń. Nie kupuj usług. Nie uznawaj projektu za ukończony bez testów. Pracuj na develop, main i produkcja pozostają chronione.

## Repozytorium
https://github.com/michelducal-beep/clarity
Branch develop; draft PR https://github.com/michelducal-beep/clarity/pull/1
Produkcja: https://clarityyy.vercel.app/
Dotychczas 38 commitów deweloperskich przed tym przekazaniem. Audytuj aktualny kod i CI, nie zakładaj poprawności na podstawie opisów.

## Cel
Prywatne demo PWA na iPhone (użytkownik nie ma Maca), responsywne również na desktop. Budżet orientacyjny 1500–3000 PLN, bez zakupów na tym etapie. Najważniejsze: profesjonalna dywersyfikacja i wpływ newsów na portfel. Nie rekomenduj transakcji ani nie przedstawiaj niezwalidowanych prognoz jako pewnych.

## Design
Zachowaj zaakceptowany wzorzec z rozmowy: ciemne czarne/granatowe tło, subtelny niebiesko-fioletowy akcent, oszczędna typografia, precyzyjne wykresy, bez dekoracyjnych ilustracji i zbędnych ozdobników. Polski interfejs. Dashboard: Clarity, wyszukiwarka, dzwonek, zakładki Portfel/Wpływ/Analiza/Symulator, wartość i wykres, karty dywersyfikacji i zmienności, ostatnie wydarzenia, dolna nawigacja Start/Portfel/Wpływ/Analiza. Szczegóły wydarzenia: źródło, czas, streszczenie, ekspozycja portfela, aktywa, dwa warunkowe scenariusze i analogie. Symulator: wybór aktywa, udział, porównanie przed/po, struktura portfela. Oryginalny obraz referencyjny jest w poprzedniej rozmowie, nie zakładaj że znajduje się w repo.

## Aktualny stan (niezweryfikowany wykonaniem)
Statyczna PWA HTML/CSS/JS, lokalny portfel sześciu aktywów z fikcyjnymi cenami, koncentracja HHI, dashboard częściowo połączony. FastAPI, NumPy, scipy, sklearn; quant.py: Ledoit-Wolf, Pearson/Spearman, rolling, risk contribution, diversification ratio, symulacja alokacji, block bootstrap. impact.py: proste mapowanie i historyczne statystyki. providers.py: wstępne adaptery EODHD, Marketaux, Ollama. schema.sql, Docker Compose, .env.example, syntetyczne dane i testy, GitHub Actions. Nie potwierdzono wyników CI, działania na iPhone, Docker ani dostawców. Frontend i backend nie są jeszcze połączone. Brak trwałej warstwy DB, pełnego graph, kompletnego news pipeline, kalibracji, auth. React/TS planowany, nie wykonany.

## Kolejność realizacji
1. Audyt repo i CI, uruchom testy i napraw błędy. Zweryfikuj routing, cache PWA, rozróżnienie danych demo i własnych, dostępność.
2. Kompletny frontend React/TypeScript (lub uzasadnij odroczenie), zachowaj design, PWA, responsywność i działające ekrany. Testy przeglądarkowe.
3. Kontrakty API, połącz frontend z backendem; tryb offline/syntetyczny, jawne stany loading/error/no data. Uzupełnij portfel, transakcje, waluty, wyceny i historię. Baza danych, migracje, bezpieczeństwo, auth przed publicznym dostępem.
4. Registry: stabilny ID, ticker, giełda, waluta, ISIN, mapowania providerów. Adaptery EODHD (historia), Twelve Data (katalog/ceny), CoinGecko (crypto), Marketaux (news), oficjalne RSS/FRED/SEC/ECB gdy dostępne. Cache, limity, retry, dedup, timestamp, provenance. Klucze wyłącznie backend. Brak kluczy nie blokuje demo.
5. Quant: skorygowane ceny, wspólna waluta i kalendarz, jawna polityka braków, Pearson/Spearman/rolling/Ledoit-Wolf, risk contributions, koncentracja, downside, czynniki, ETF overlap jeśli dane. Porównuj z baseline i testami referencyjnymi. Nie utożsamiaj HHI z pełną dywersyfikacją. Score eksperymentalny i jawna metodologia.
6. Financial Knowledge Graph: sektor, geografia, waluta, makro, holdings, relacje biznesowe, czynniki, provenance, daty, weryfikacja. Bez wymyślania relacji. Korelacja nie oznacza przyczynowości. Cel demo 50–100 zweryfikowanych profili, szeroki katalog oddzielnie.
7. News: wspólny ingestion, dedup, klasyfikacja, RAG/local Ollama Qwen, walidacja struktury odpowiedzi, traktuj news jako niezaufane dane. Bezpośrednie i pośrednie mapowanie z dowodami, abstencja. Impact Score (znaczenie, nie kierunek), osobno expected reaction i confidence. Dwa warunkowe scenariusze, bez arbitralnych prawdopodobieństw. Event studies, benchmark-adjusted returns, point-in-time, chronological holdout, bez lookahead. Brak analogii => brak estymaty liczbowej. Powiadomienia in-app.
8. Simulator: porównanie ryzyka przed/po przy proporcjonalnej redukcji istniejących wag, jawne założenia. Future Lab: historyczny block bootstrap, kwantyle i ograniczenia, nie obietnica zwrotu.
9. Integracja, testy end-to-end na syntetycznych fixtures, testy błędów, dokumentacja, instrukcja uruchomienia. Nie wdrażaj nieprzetestowanego kodu na main.

## Kryteria przekazania Integration Ready
Wszystkie ekrany i moduły połączone; działający scenariusz end-to-end bez płatnych API; jawnie oznaczone dane syntetyczne; testy uruchomione i wyniki zapisane; brak sekretów; konfiguracja zewnętrzna w .env.example; konkretna lista pozostałych integracji, plików i komend. Rozróżnij kod ukończony od niezweryfikowanego. Nie deklaruj profesjonalnej trafności prognoz bez walidacji na rzeczywistych danych.

## Użytkownik dopiero na końcu
Klucze i licencje dostawców, instalacja Docker/Ollama i modelu, uruchomienie lokalnego backendu lub bezpieczny hosting, test na fizycznym iPhone, dane historycznych wydarzeń i holdings z odpowiednimi prawami, walidacja rynkowa. Nie wymagaj tych kroków wcześniej, jeśli można pracować na fixtures. Nie publikuj niezabezpieczonego API.
