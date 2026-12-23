# Słownik archiwum

Tabela archive ma klucz (kind, uid), payload JSON i updated. Trigger zapisuje poprzednie wersje w archive_history. Wersja schematu pozostaje 2. Inicjalizacja istniejącej bazy nie wymaga ręcznego SQL.

| kind | Znaczenie |
|---|---|
| factory_run_v1 | main, zakres, skrót, lista zadań, kursor, stan, próby i ostatnie 30 błędów |
| asset_card_v1 | Najnowsza karta według stabilnego identyfikatora |
| asset_card_history_v1 | Skrót treści i moment zapisu wersji. Brak nowej wersji przy identycznej treści |
| factory_models_v1 | Wersja sąsiadów i skrót zbioru. Wynik badania, błąd i sygnał przeglądu |
| pressure_v2:* | Pomiary w obrębie księgi i dnia UTC |
| observed_pending_v1 i observed_closed_v1 | Obserwacje automatyczne i wyniki dla horyzontów |
| lab_events_v1 i experiments_v1 | Zweryfikowane wejścia i badania retrospektywne |

Zapytanie o stan na moment wymaga czasu ze strefą. Wyszukiwanie tekstowe kart i odczyt historyczny skanują archiwum. To ograniczenie przy dużej liczbie rewizji. Karta powstała po publikacji nie jest dowodem wiedzy w chwili publikacji, nawet jeżeli zawiera starsze ceny.

## Zapis wyników

research_findings_v1 przechowuje rewizje, finding_heads bieżący stan grupy. Grupę wyznaczają instrument, kategoria, benchmark, waluta, horyzont i reżim. Walidacja wybiera chronologicznie niepokrywające się obserwacje zweryfikowane o dodatniej jakości. Od dziesięciu zapisuje liczebność, pochodzenie, identyfikatory dowodów, średnią, medianę, odchylenie i ograniczenia. Gdy grupa traci pokrycie, kolejna walidacja zapisuje wycofanie. Wcześniejsza wersja pozostaje dostępna przez historyczne odcięcie.

GET /live/factory/findings przyjmuje asset, category, regime, q, quality i at. Zwraca do 20 grup. Wyniki sprzed ponad roku oznaczane są jako archiwalne. Kontekst zdarzenia uwzględnia do trzech aktualnych rekordów znanych w chwili publikacji. Ekstrakcja lokalna otrzymuje najwyżej dwa zestawy metadanych do rozpoznania podmiotów, bez pełnych historii. Średnia ocen jakości źródeł nie oznacza prawdopodobieństwa poprawnej prognozy.
