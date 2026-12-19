# V4 — pomiary ilościowe 19.12.2026
**Zakres: kontrolowane dane deterministyczne, nie empiryczne ceny aktywów, nie osobisty portfel, nie ocena inwestycyjna.** Dane JSON: QUANTITATIVE_BENCHMARK_EVIDENCE.json. Odtworzenie: news_acceptance_v2.ps1 -Quantitative (Windows); Python backend/news_v2_acceptance.py --quantitative; OPENBLAS_NUM_THREADS=1 w tym pomiarze. Do 50 realnych analiz na kontrolowanych przypadkach: -QuantitativeModel, wyłącznie skonfigurowany lokalny Qwen3 8B. Wymaga ręcznej niezależnej oceny, raport 90/100 nie wylicza się automatycznie.
 
## Przed / po
| Test | Baza V3 | V4 |
|---|---:|---:|
| Backend testy | 430 | patrz końcowy rejestr IMPLEMENTATION_PROGRESS |
| ES95 61 obserwacji | live 8.50%, lab 10.52459% | oba 10.52459%, niezależny dokładny ogon |
| Nieprawidłowy -120% simple return | policzona vol 241.895% | odmowa |
| Opt przed/po | ponowny odczyt panelu | ten sam panel i receipt, 1 history call/instrument |
| Future idle USD | całość inwestowana | 500 USD idle + 500 USD × 1.01^63 |
| DCF brak D&A/tax | default dopuszczony | żądanie jawnych danych |
| Chat replay | 126/126 | 150/150 (model zastępczy, nie Qwen) |

## Ryzyko — 365×3 kontrolowane zwroty, prior 120
245 testów, 13 przekroczeń VaR95 (5.306%, expected 12.25). Kupiec p=.82760; independence p=.22630; conditional p=.46968; n00/01/10/11=218/13/13/0, sparse asymptotics TRUE. Różnica real tail vs forecast ES +0.001728 fraction. QLIKE: sample -8.21085, LW -8.21293, OAS -8.21335, EWMA -8.19015. Nie wybieramy modelu z tej próby; różnice nie są statystycznym dowodem przewagi. 150 dodatkowych przypadków ES z bezpośrednią sumą masy i 12 P0 regressions. Czas rolling 130.26 ms.

## Walk-forward — 11 okien × 21 obserwacji
| Strategia | Return gross | Return po 20 bps na gross trade | Annual vol gross | DD gross | One-way turnover łącznie |
|---|---:|---:|---:|---:|---:|
| minimum variance | -7.69% | -7.93% | 12.30% | -14.76% | 64.03% |
| równe wagi | -7.60% | -7.74% | 16.98% | -14.28% | 38.02% |
| aktualne wagi | -15.40% | -15.47% | 15.54% | -18.96% | 21.24% |
Niska wariancja nie zapewniła najlepszego zwrotu lub drawdownu. Koszty są kontrolowanym założeniem, nie spreadem faktycznego brokera. Gross 10.77 ms, cost 9.81 ms. Wagi dryfują, żadnego look-ahead; brak historical point-in-time universe. Nie ma empirycznej certyfikacji.

## Monte Carlo — 12 okien × 20, 1000 ścieżek
| Metoda | 80% interval coverage | Mean width | CRPS | Pinball P10/P50/P90 |
|---|---:|---:|---:|---|
| moving block 5 | 10/12 = 83.3% | .105221 | .019515 | .005696/.013503/.006838 |
| iid | 11/12 = 91.7% | .106689 | .019678 | .005392/.013539/.007073 |
Czas 13.94 ms. Próbka zbyt mała, kontrolowana i nie event-conditioned. Brak wniosków o przyszłej trafności.
Paired event (8 asset, 20 obs, manual -5% na pierwsze): 1000/5000/10000 paths 4.61/10.28/13.47 ms; split-half max differences .007333/.000662/.000943; peak Python allocation 448763/1600076/3040076 B. Seed i CPU pomiarowe nie są RTX 3070.

## Fundamenty i stres
DCF kontrolowany 100 revenue × 16% EBIT margin × (1−25% tax) = 12 FCF; 10% WACC, zero growth, EV120, equity100 przy net debt20, /10 shares => 10 USD. DDM DPS2/10% =>20 USD. Sensitivity center = base, odmowa nonfinite/niedozwolonych założeń. Reverse stress kontrolowany: w=[.5,.5], exposures [[1,0],[0,2]], bounds [-.2,0]/[-.06,0], target -10%; wynik [-.08,-.06], contributions [-.04,-.06], normalized L1=1.4, target -20% infeasible. Brak realnych kalibracji stóp, cen, kredytu, FX, liquidity oraz historycznych scenariuszy 2008/2020 z rzeczywistym uniwersum.

## Sprzęt i AI
Proces acceptance max RSS 155242496 B, replay 151003136 B, median replay 4.154 ms. Bez inferencji. nvidia-smi niedostępne, OLLAMA_MODEL nieskonfigurowany, http://127.0.0.1:11434/api/tags ConnectError. Faktycznie 0/50, score, VRAM, token/s, fallback i truncation realnych analiz niezmierzone; exit code 2 dla wymaganego modelu. Brak konfiguracji EODHD, CoinGecko, FRED, Marketaux, Twelve Data. Nie wykonywano płatnych zapytań ani nie przekazywano rzeczywistego portfela. V3 real public archive pozostaje odrębny, nie nowy zbiór zwrotów.
