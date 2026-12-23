# Metodologia Clarity 1.0

**AUTOMATED TESTS PASSED** dla przypadków kontrolnych. Status FINANCIALLY VALIDATED nie został nadany. [Walidacja](MODEL_VALIDATION_REPORT.md) i [jakość danych](DATA_QUALITY_REPORT.md) określają zakres wniosków.

## Portfel

Księga USD odtwarza zapisy w kolejności czasu UTC i kolejności zapisu przy identycznej dacie. Decimal przechowuje ekonomię operacji. Zakup zwiększa łączny koszt o liczbę jednostek razy cenę oraz prowizję, po przeliczeniu kursem wykonania. Brakująca gotówka przy kupnie jest wpłatą. Sprzedaż rozlicza proporcjonalną część kosztu średniego i wpływ netto. Dywidenda wymaga otwartej pozycji. Split mnoży liczbę jednostek przez zgłoszony współczynnik i zachowuje łączny koszt. Nie stosuj splitu drugi raz do szeregu skorygowanego. Brak automatycznej obsługi podatków, gotówki zamiast ułamkowych akcji i automatycznego księgowania operacji emitenta.

Wycena to gotówka plus suma bieżących wartości. TWR łączy okresy pomiędzy przepływami zewnętrznymi. Przy brakującej wycenie przed przepływem wynik może być niedostępny. XIRR rozwiązuje równanie wartości bieżącej netto dla przepływów zagregowanych według dni UTC, z rokiem 365 dni i jednym przejściem znaku. NAV pokazuje zapisane wyceny z przepływami. Porównanie z rynkiem mierzy hipotetyczne stałe wagi bieżące, bez gotówki i kosztów. Nie zastępuje wskaźników z dziennika.

## Ryzyko i porównania

- Zwroty proste liczymy po przecięciu dat skorygowanych cen USD. Nie wstawiamy zer w weekend. Co najmniej 60 zwrotów, najdłuższa przerwa 10 dni i mediana przerw do trzech dni. Dla samych kryptowalut skala roczna 365, inaczej 252. Mieszane godziny zamknięć nadal mogą zniekształcać wyniki.
- Kowariancja Ledoit–Wolfa jest skalowana rocznie. Zmienność to pierwiastek z wᵀΣw. Wkład krańcowy to Σw podzielone przez zmienność, a wkład składnika to iloczyn wagi i wkładu krańcowego. Suma wkładów daje zmienność. Koncentracja ryzyka wykorzystuje znormalizowane moduły wkładów.
- Sharpe i Sortino stosują średnią arytmetyczną i próg zerowy. Sharpe dzieli przez próbne odchylenie standardowe, Sortino przez pierwiastek średniej kwadratów ujemnej części zwrotów ze wszystkich sesji. Oba mnożą wynik przez pierwiastek z liczby okresów rocznych. Bliski zeru mianownik daje null. Inny estymator zmienności w głównym wskaźniku jest zamierzony.
- Historyczny VaR 95% to przeciwieństwo k-tego najniższego zwrotu, gdzie k jest zaokrąglonym w górę 5% liczby obserwacji. ES to przeciwieństwo średniej z k najniższych zwrotów. Jednostką jest jeden wspólny okres, czasem dłuższy niż dzień. Nie ograniczamy wyniku od dołu do zera. Mała próba ogona zmniejsza wiarygodność.
- Beta to próbna kowariancja z benchmarkiem podzielona przez jego wariancję. Porównanie SPY, BTC lub ETH liczy oba indeksy od 100 na wspólnych datach. Nadwyżka to różnica skumulowanych zwrotów. Korelacje Pearsona dla stałych zmiennych są niedostępne. Porównanie przed i po stosuje wspólny okres i osobno odtwarza najgorszą sesję pierwotnego portfela. To historyczny test odporności.

## Dywersyfikacja

Dla macierzy korelacji R liczymy 100 × (1 − wᵀ|R|w). Uwzględniamy przekątną i tylko dodatnie wagi. Pełny okres stanowi 70%, a dni spadku portfela 30%, jeśli jest przynajmniej 20 takich sesji z poprawnymi korelacjami. W przeciwnym razie liczy się pełny okres. Brak poprawnej macierzy pełnego okresu daje null. Dwie niezależne, równoważne pozycje z zerową korelacją w obu próbach dają 50, idealnie skorelowane dają 0. Także silna ujemna korelacja obniża wynik, choć może obniżać zmienność. Nie wyznaczono progu bezpiecznej inwestycji.

HHI to suma kwadratów udziałów. Odwrotność HHI kapitału daje efektywną liczbę pozycji. Osobno badamy koncentrację składowych PCA, kraju, sektora, rodzaju i waluty notowań. Przy brakach pokazujemy pokrycie i dolne ograniczenie HHI znanych grup. Ponad połowa części zainwestowanej w jednej grupie uruchamia sugestię porównania innych ekspozycji. Próba koncentracji przesuwa maksymalnie 5 punktów procentowych od lidera po równo na pozostałe pozycje, najwyżej do zrównania wagi lidera ze średnią początkową. Wyniki porównujemy bez kosztów i podatków. Udział kraju siedziby nie mierzy geografii sprzedaży.

## Reżimy, stres i analogie

Reżim porównuje odchylenie ostatnich 20 zwrotów z wcześniejszymi 60–252 oknami. Progi rang 20% i 80% definiują niską i wysoką zmienność. Trend to znak zwrotu z 60 okresów. Stres portfela to ranga pierwiastka średniej kwadratów ujemnej części zwrotów z 21 okresów. Wyższy stres oznacza większą presję. Osobny wskaźnik sentymentu cenowego to średnia równych wag rang momentum, obsunięcia oraz odwróconego stresu. Na tej skali 0 oznacza skrajnie słabe odczyty, 100 skrajnie mocne. Nie są to zaobserwowane emocje. Grupy są równoważonymi próbkami analizowanych aktywów. Nie reprezentują całego rynku. Brak danych nie daje 50. Remis porównywalnych wartości liczymy z połową wagi.

Stres pojedynczego instrumentu w /live/stress to osobna metoda, opisana w [raporcie](FINAL_IMPLEMENTATION_REPORT.md). Wyszukiwanie podobnych zdarzeń w Research Lab wykorzystuje 40% cech liczbowych, 25% tekstu, 20% zgodności reżimu i 15% jakości. Nieobecne cechy ograniczają dopasowanie. Przedziały 10–90 są empirycznymi kwantylami, nie przedziałami ufności prognozy. Obsunięcie ścieżki liczymy od dotychczasowego maksimum, powrót jako pierwszą sesję z wynikiem co najmniej zerowym po spadku poniżej poziomu wejścia. Zero oznacza brak takiego spadku, null brak powrotu do końca próby.

## Wyceny dzienne i analizy dodatkowe

Księga odtwarza wszystkie wcześniejsze wpisy. Pokazuje maksymalnie 366 zakończonych dni UTC. Dla każdej otwartej pozycji wymaga ceny USD. Akcje wykorzystują niekorygowany close z EODHD, kryptowaluty punkt CoinGecko z północy następnego dnia. Zdarzenia i przepływy wchodzą zgodnie z czasem księgowania. Wycena jest przybliżeniem na koniec dnia UTC, także gdy transakcja nastąpiła po zamknięciu giełdy. Brak przenoszenia ostatniej ceny. Wartość obejmuje gotówkę. Zysk kwotowy odejmuje wpłaty netto. TWR od początku wymaga znanych wycen przed przepływami. Zakres zmienia okno prezentacji bez ponownego bazowania TWR. 1D porównuje kolejne daty, 1W obejmuje 7 dni, miesiące 30, 90 lub 180 dni. Wymagana obserwacja na początku. MAX oznacza dostępny wycinek, ALL wymaga daty pierwszej operacji. 1Y wymaga dwóch obserwacji oddalonych o 365 dni.

Kursy FX księgi to historyczne kursy wykonania podane w transakcjach. Akcje z jawnym kodem EODHD poza USA i walutą lokalną wymagają jednocześnie ceny i kursu waluta/USD z tego samego dnia. Brak jednego z nich wyklucza obserwację. Współczynniki splitów i dywidendy wpisuje się po uzgodnieniu. Wcześniejsze dywidendy skorygowane o późniejsze splity nie są kwotą do zaksięgowania.

PCA-risk-1 grupuje równe wartości własne kowariancji próby i normalizuje wkłady λ(vᵀw)² przez ich sumę. To czynniki statystyczne. Zmienność dwóch kolejnych połówek próby wykorzystuje odchylenie próbki i pierwiastek z annualizacji. Stres obejmuje zwroty nie wyższe od dziesiątego percentyla, minimum 20 wierszy. Mediana iloczynu wolumenu i ceny zamknięcia przez 20 sesji opisuje przybliżony obrót w USD. Nie mierzy spreadu ani kosztu zlecenia.

Przesiew wykrywa ekspozycję ponad 50% na kraj, sektor lub rodzaj aktywa. Przesuwa hipotetycznie 5% kapitału proporcjonalnie z pozycji do instrumentu spoza dominującej kategorii. Wymaga porównywalnego panelu zwrotów i tego samego wariantu punktacji spadkowej. Korzysta z 500 ostatnich lokalnych historii, pokazuje do pięciu dodatnich zmian punktacji wraz ze zmianą dziennej zmienności. Dobór zależy od pokrycia historii i nie stanowi rekomendacji.

## Presja spadkowa fear-1

Wynik 0–100 jest średnią czterech składników po 25%. Obejmują rangę odchyleń ujemnych z 21 obserwacji, odwrócone rangi obsunięcia i momentum oraz procent masy portfela, który stracił przez 21 wspólnych obserwacji. Rangi porównują bieżący odczyt z maksymalnie 252 wcześniejszymi, z połową wagi dla remisów. Minimum to 81 zwrotów. To wskaźnik cenowy bez kalibracji behawioralnej.

## Obserwacje automatyczne

Wiadomość ze świeżego źródła i jednoznaczne powiązanie podmiotu przez dostawcę rozpoczynają obserwację. Pierwsza wspólna cena po dniu odczytu UTC jest bazą. Różnicę skumulowanych zwrotów liczymy po 1, 5, 10, 20 i 60 wspólnych obserwacjach. Akcje USD porównujemy ze SPY, krypto z BTC. Nie porównujemy instrumentu z nim samym. Luki powyżej pięciu dni przerywają próbę. Brak rekonstrukcji reakcji bezpośrednio w chwili ogłoszenia.

W analizie nowego zdarzenia uwzględniamy tylko wyniki zapisane przed jego publikacją, z tej samej kategorii i dla tego samego aktywa. Mediana wymaga pięciu różnych dat bazowych. Horyzonty mogą się nakładać. Osobne archiwum nie zasila zweryfikowanych obserwacji Research Lab. Dane są opisowe, bez wnioskowania przyczynowego.

## Wydzielenie i pełna wymiana akcji

Operacja przenosi ułamek aktualnego łącznego kosztu ze źródła na instrument otrzymany. Przy wydzieleniu stan jednostek źródłowych pozostaje bez zmian. Przy pełnej wymianie spada do zera. Ilość otrzymana dodaje się do wcześniejszego stanu. Nie powstaje nowy przepływ zewnętrzny ani wynik zrealizowany. Księga wymaga potwierdzenia wartości z wyciągu. Model dotyczy wyłącznie operacji bezgotówkowych z zachowaniem kosztu. Nie stosować do zbycia z wypłatą, dopłat, umorzeń ułamków ani należności podatkowych.

## Zdarzenia i portfel · economic-impact-v2.1

Punktem odniesienia jest **dzisiejsza zainwestowana część portfela** w USD. Wyłączamy gotówkę. Brak choćby jednej niezbędnej ceny wyłącza wyliczenia wag. Historia wiadomości nie odtwarza dawnego portfela. HHI = Σ wᵢ². Podział według waluty i kraju instrumentu opisuje rejestr. Do ustalenia waluty przepływów i geografii sprzedaży potrzebne byłyby osobne dowody.

* **Powiązane pozycje** obejmują całe wagi instrumentów z przynajmniej jedną ścieżką. Graf knowledge.propagate zachowuje jedną dominującą ścieżkę, odrzuca konflikty w tym samym czasie i ogranicza głębokość do trzech kroków.
* **Rozpoznany udział** to D + L. D sumuje wagi instrumentów z bezpośrednim dopasowaniem. L sumuje dla pozostałych funduszy wᶠ × Σ hᶠᵢ, gdzie hᶠᵢ to udział bezpośrednio wymienionego składnika w funduszu. Liczymy jeden poziom i używamy dostępnego składu, którego data obserwacji i obowiązywania nie przekraczają pierwszej publikacji. Jeżeli wymieniono cały fundusz, nie doliczamy już jego składników. Bez składu liczymy tylko znaną część. 0 oznacza zerowy udział rozpoznany tą metodą. Nie wyklucza faktycznej zależności ekonomicznej.
* **Przykład syntetyczny** wykorzystuje 20% bezpośrednio i 80% przez fundusz zawierający 10% tej samej spółki. Pozycje powiązane to 100%, rozpoznany udział to 20% + 80% × 10% = 28%. Spadek ceny spółki o 1% przy pozostałych cenach stałych dałby w tym uproszczeniu −0,28 punktu procentowego. Ta ilustracja pomija koszty, różnice odwzorowania i zmiany kursów.
* **Skala** jest porządkową regułą nagłówka. Wartość portfolio_level pochodzi z najwyższej oceny dopasowanej pozycji. Nie sumujemy stopni. Starszy wskaźnik powiązań to 100 × (D + ½ Σ wᵢ fᵢ cᵢ) dla pośrednich ścieżek z siłą f i wiarygodnością c. Współczynnik ½ jest konwencją. Żadna z tych miar nie wyznacza prawdopodobieństwa ani oczekiwanego zwrotu.
* **Dowody**. B dotyczy jakościowego kanału przy udokumentowanym dopasowaniu i braku rozpoznanej sprzeczności. Sam tekst nagłówka, brak kanału lub sprzeczne źródła wymagają poziomu C. Poziom C dla zwrotu obowiązuje niezależnie od jakości dopasowania. Brak podstaw do poziomu A dla prognozy. Same słowa o zaskoczeniu nie zastępują konsensusu przed publikacją, zgodnych jednostek i historii błędów prognoz.

### Historyczna wrażliwość względem SPY

Model rᵢ = αᵢ + βᵢ r_SPY + εᵢ stosuje proste zwroty, bez odejmowania stopy wolnej od ryzyka. Opisuje współzmienność. Źródłem są skorygowane kursy zamknięcia EODHD z pamięci podręcznej dla akcji i ETF z USA w USD. Nie łączymy w tym modelu krypto z sesjami akcji. Wykorzystujemy wspólne daty ściśle wcześniejsze niż dzień publikacji UTC i bieżący dzień. Wymagamy od 150 do 252 ostatnich zwrotów, najwyżej 5 dni przerwy i 5 dni od ostatniej ceny do odcięcia. Ruch ponad 30% w oknie lub wariancja rynkowa poniżej 10⁻¹² w dopasowaniu wstrzymuje obliczenia. Są to konserwatywne progi kontroli jakości. Mogą wykluczać rzeczywiste epizody skrajne.

OLS z wyrazem wolnym daje β = Σ (x−x̄)(y−ȳ) / Σ (x−x̄)². Wariancja HC1 dla β wynosi n/(n−2) × Σ[(x−x̄)²ε²] / [Σ(x−x̄)²]². HC1 uwzględnia heteroskedastyczność, pomija autokorelację. Porównanie bety z ostatnich 60 obserwacji z pełnym oknem sygnalizuje możliwą niestabilność. Portfel wykorzystuje y = Rw z niezmiennymi bieżącymi wagami i tą samą macierzą dla wszystkich pozycji. Brak kompletnego panelu wyklucza agregację. Wkład w zmienność metodą Eulera pozostaje osobną miarą.

Ostatnie 30 obserwacji pozostaje poza estymacją równania testowego i średniej porównawczej. Porównujemy średnie bezwzględne błędy z obu metod. Model warunkowy zna zrealizowany w tym samym czasie zwrot SPY. To test opisu warunkowego z przewagą informacyjną względem średniej. Nie służy do wyboru strategii. Pełne dopasowanie i beta 60 służą wyłącznie do opisu. Współczesne korekty cen, skład portfela i dobór instrumentów wykluczają interpretację jako historycznej symulacji decyzji.

### Analiza rachunkowa

Wskaźnik nakładów do przychodów wykorzystuje roczne USD, dodatnie przychody i wspólny początek okresu w zestawie o tej samej dacie końcowej. Dla konwersji gotówki i marży FCF sprawdzamy początek okresu przepływów operacyjnych. Moduł dodatkowych wskaźników wstrzymuje porównania przemysłowe dla m.in. banków, ubezpieczycieli, REIT i przy nieznanym sektorze. Filtr zależy od jakości klasyfikacji. Nie zastępuje analizy wypłacalności ani kapitału regulacyjnego.
