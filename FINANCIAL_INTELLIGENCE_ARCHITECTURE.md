# Architektura wiedzy finansowej

Panel React i klient Windows używają tego samego prywatnego API FastAPI. Jedna instancja Uvicorn prowadzi jedną zatwierdzoną kolejkę. SQLite lub PostgreSQL przechowują archiwum. Warstwa transportu sprawdza host, cache i limity. Python odpowiada za obliczenia. Klient nie zawiera kluczy do źródeł.

1. [Plan i aktualizacja](DATA_PIPELINE.md) wiążą zakres z identyfikatorami. Rejestr pozostaje wspólny dla portfela, analizy i zasilania.
2. [Karty i wersje](KNOWLEDGE_BASE_SCHEMA.md) mają osobne czasy obserwacji i dostępności. Kontekst zdarzenia odczytuje tylko karty znane w odpowiednim czasie.
3. [Badania](EVENT_STUDY_METHODOLOGY.md) oddzielają obserwacje automatyczne od zweryfikowanego Research Lab. Brak automatycznej promocji modeli.
4. Lokalna ekstrakcja Ollama wykorzystuje tekst i ograniczone fragmenty do rozpoznania podmiotów. Claude pozostaje opcjonalny. Pełne karty nie są automatycznie przesyłane do chmury.

Granice wersji obejmują jeden prywatny obszar danych, brak rozproszonej blokady wykonawców i brak wielodostępności. Zwiększenie liczby procesów wymaga dzierżawy zadań i izolacji klientów. Wyłączony komputer zatrzymuje obliczenia.
