# Jakość danych · 15 grudnia 2026

**AUTOMATED TESTS PASSED** dotyczy adapterów i przypadków kontrolnych. **BLOCKED** dotyczy potwierdzenia aktualnych uprawnień, pokrycia i opóźnień na urządzeniu właściciela. Nie przypisujemy LIVE DATA VERIFIED na podstawie obecności klucza lub udanego testu na atrapach.

| Źródło | Kontrola i użycie | Ograniczenia |
|---|---|---|
| Twelve Data | Symbol, MIC, waluta, dodatnia cena i czas, sesja oraz FX | Brak identyfikacji giełdy lub niezgodność oznacza odrzucenie. Opóźnienie może być nieznane. |
| CoinGecko | Trwały identyfikator monety, ostatnia aktualizacja, dobowe ceny UTC, metryki podaży | Odrzucany jest niepełny punkt śróddzienny. Naprawiono przejście między dniami, które obcinało historię do ostatnich 14 dni. Brak danych on-chain i pełnej struktury posiadaczy. |
| EODHD | Skorygowane zamknięcia w USD, spójność OHLCV, rewizje na styku 14 dni, poprzednie zamknięcie FX | Brak pełnego kalendarza poszczególnych giełd i automatycznego rejestru splitów oraz dywidend. Historia wyceny w walucie obcej wymaga odrębnej metody. |
| SEC | Wyszukiwanie w pełnej odpowiedzi katalogu. Zapis do 40 dopasowań. Roczne sprawozdania US-GAAP, CIK i daty dostępności | CIK identyfikuje emitenta, niekoniecznie jedną klasę instrumentu. Szczególnej uwagi wymagają klasy akcji, podatki i zmiany standardów. |
| FRED | Osiem identyfikatorów, kontrola nagłówka i duplikatów, eliminacja przyszłych dat, skrót pliku, do 1500 obserwacji | Bieżące rewizje. Czas available_at oznacza pobranie przez Clarity. Bez historycznych wersji publikacji nie używać jako danych znanych w przeszłości. |
| Marketaux i źródła oficjalne | Data ze strefą, źródło, deduplikacja, bezpośrednie i pośrednie powiązania, ocena sentymentu dostawcy jeśli dostępna | Nagłówek nie wystarcza do potwierdzenia przyczyny. Brak gwarancji kompletności wiadomości o GPW, Orlenie czy emitentach spoza USA. |
| Research Lab | Identyfikator, waluta, benchmark, jakość, kolejność udostępnienia, wejścia i wyniku | Import jest deklaracją źródła. Biblioteka nie dowodzi autentyczności pliku. |

## Zasady świeżości

Cache HTTP obejmuje do pięciu minut. Oznaczenie stale obowiązuje po 15 minutach dla aktywów całodobowych, 30 minutach dla otwartej lub nieznanej sesji i 96 godzinach dla zamkniętej. FX powyżej godziny obniża aktualność. To heurystyki, bez gwarancji umownego opóźnienia. Nieudana próba zachowuje ostatnią wartość i ostrzeżenie. Brak ceny blokuje pełną sumę. Nieaktualna wycena nie uruchamia nowych obliczeń ryzyka i symulacji w portfelu.

Historia starsza niż dwa dni dla kryptowalut lub pięć dla akcji jest oznaczana jako archiwalna. Kontrole wykrywają m.in. skoki powyżej 30%, liczbę odrzuconych dat i maksymalną przerwę. Nie korygują automatycznie nietypowych ruchów. FRED stosuje okna 7–75 dni zależnie od częstotliwości. Krzywa wymaga tego samego dnia dla obu stóp. CPI wymaga odpowiedniego miesiąca rok wcześniej.

## Dane do dalszego odbioru

Wymagane są próbki z rzeczywistej sesji oraz weekendu, niejednoznaczne tickery, giełda spoza USA, niezależne potwierdzenie splitu i kursu rozliczenia. Oznaczenia i statusy instrumentów aktualizuje się źródłowo przez /live/listing-events. Nie utożsamiamy obecności w katalogu z aktywnym obrotem. Przetworzone szeregi i rewizje są przechowywane w bazie. Nie archiwizujemy kompletnych surowych odpowiedzi wszystkich usług. Przed takim rozszerzeniem należy potwierdzić zasady licencji i retencji.

## Kalendarz i księga USD

Źródłami zdarzeń są [EODHD, dywidendy i splity](https://eodhd.com/financial-apis/api-splits-dividends) oraz [kalendarz wyników](https://eodhd.com/financial-apis/calendar-upcoming-earnings-ipos-and-splits). Kompletna odpowiedź trafia do pamięci na sześć godzin. Gdy jedno źródło zawodzi, poprzednie rekordy zachowują czas obserwacji. Rekordy grupowane są według stabilnego instrumentu, symbolu dostawcy, rodzaju i daty. Konflikt w tej samej odpowiedzi wymaga uzgodnienia u źródła. Nie sumujemy sprzecznych kwot. Dane testowe sprawdzają duplikaty, daty, reverse split, nieprawidłowy symbol i powrót po błędzie.

Brakuje certyfikacji pełnego pokrycia praw do dywidendy, płatności, zmian warunków emisji i reorganizacji. Kursy transakcji pochodzą z księgi. Nie używamy ceny wykonania do zastępowania brakującego dziennego notowania. Brak odświeżenia jest jawny w polach missing i unavailable.

## Aktualizacja bazy wiedzy

Rozróżniamy katalog, zbudowane karty, karty kompletne, liczbę cen, zweryfikowane obserwacje, automatyczne reakcje i wyniki badań. Liczność rekordów nie stanowi oceny jakości. Wyniki testów na próbie kontrolnej opisano w [benchmarku](AI_BENCHMARK_REPORT.md). Kontrakt źródeł i limity historii zestawiono w [tabeli dostawców](DATA_PROVIDER_CAPABILITIES.md).
