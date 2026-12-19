# Benchmark ekstrakcji

Uruchomiono backend/news_benchmark.py w trybie reguł CPU. Na 10 kontrolowanych nagłówkach precyzja, czułość, F1 i trafność kategorii wyniosły po 1,0. Próba jest zbyt mała do oceny rynku. Nie uruchomiono modelu lokalnego ani płatnej generacji.

| Wiersze | Unikalne | Mediana 5 prób | Maksimum |
|---|---|---|---|
| 1000 | 1000 | 24,2 ms | 89,4 ms |
| 10000 | 1000 | 48,8 ms | 89,5 ms |
| 10000 | 10000 | 763 ms | 850,2 ms |

Po instalacji wybranego modelu lokalnego uruchom `.\.venv\Scripts\python.exe backend\news_benchmark.py --model` z katalogu projektu. Zachowaj nazwę modelu, wyniki, liczbę błędów i środowisko. Walidator odrzuca m.in. niepotwierdzone liczby, zmiany jednostek, narzucone prognozy i wybrane próby zmiany instrukcji. Bez niezależnej oceny merytorycznej interpretacje pozostają niezweryfikowane.
