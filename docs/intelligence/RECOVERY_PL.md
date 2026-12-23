# Odbudowa integracji Clarity — 2026-12-23

**Status: kandydat do odbioru lokalnego, nie wersja zaakceptowana produkcyjnie.**

## Pochodzenie i zabezpieczenie
- Punkt odniesienia GitHub: develop `d444edbe832ef664ac2a6ba1cee2893e51c24936` (merge PR #2). Gałąź kopii `backup/develop-before-recovery-20261223` zachowuje cały wynik Codexa.
- Druga podstawa: archiwum właściciela Clarity-Current.zip (SHA-256 `d0ae3ebcda68f2a9bc21a284d05ecea315d3acaecbd55d4397f294a1cf186fe3`).
- Trójstronne scalenie zmian względem wcześniejszej bazy `b07e75e`; konflikty rozwiązano z zachowaniem nowszych kontraktów aplikacji i dodatków Codexa.
- Nie importowano .env, baz, danych użytkownika, raportów runtime, cache ani lokalnych skryptów odbioru generujących prywatne raporty. Nie modyfikowano develop.

## Przyczyny i naprawy
1. W develop brakowało chat_model.py i powiązanych ścieżek analizy. Przywrócono wybór dostawcy interaktywnego czatu i obsługę Anthropic z kontrolą kosztów, identyfikatora, prywatności i błędów; brak cichego fallbacku. Automatyczny worker newsów nadal woła bezpośrednio lokalny model Ollama.
2. Zapytanie “CO MYSLISZ O ZAKUPIE NVDI” nie uruchamiało narzędzi. Dodano jawny alias tylko dla istniejącego instrumentu, z pierwszeństwem dokładnego kodu instrumentu; nie stosujemy dowolnego fuzzy matching. Kontrole obejmują cenę, fundamenty, historię i newsy.
3. Przywrócono lokalne moduły forward intelligence, news chat, investment thesis i ich wyświetlanie.
4. Zachowano profil portfela, dekompozycję ekspozycji ETF, conditional transmission, market sensitivity, walidacje oraz korpus badawczy Codexa.
5. Przywrócono 24-godzinny filtr Start oraz siedmiodniowe okno archiwum. Tylko rzeczywista korekta treści może odnowić starsze wydarzenie; przesunięcie daty lub powtórne pobranie nie odświeża go.
6. Widok newsów rozróżnia zatwierdzone regułowo oceny i nieocenionych kandydatów; nigdy nie udaje zakończonego wnioskowania.
7. Dla nowych instalacji interwał odpytywania newsów wynosi 30 minut. Istniejące jawne 0 nadal wyłącza harmonogram. Udostępniono status harmonogramu i obecności konfiguracji modelu; nie jest to dowód dostępności modelu.
8. Naprawiono regresje scalania: kolizja nazwy transmission, daty korekt, dopasowanie publikacji CPI/PCE/GDP, scenariusze płynności i stóp oraz obsługa oficjalnych kalendarzy.

## Wykonane testy
- Python 3.12: `PYTHONPATH=backend python -m pytest backend/tests -q --tb=short`: **843 passed**, 2 ostrzeżenia deprecacji Starlette. Kontrole mock/fixture/syntetyczne, w tym 44 kontrolowane projekcje i testy Anthropic MockTransport.
- Node: `npm run check`, `npm run build`, `npm test`: kompilacja TypeScript i PWA OK, **30 passed**.
- `live_doctor.py --check-only`: lokalny backend ASGI, autoryzacja, schema 3, zbudowane zasoby i status bazy OK na osobnej, pustej SQLite. Pierwsza próba użyła nieistniejącego katalogu bazy i zakończyła się błędem schema; po utworzeniu katalogu ponowienie OK. Nie wykonano probe.
- Nie przeprowadzono testów rzeczywistych dostawców, generacji Sonnet/Qwen, oceny merytoryki odpowiedzi, niezależnej kalibracji rynkowej ani wizualnego odbioru na urządzeniu właściciela. Wyniki nie uzasadniają oceny 10/10.
- Konieczny odbiór właściciela po zachowaniu lokalnej konfiguracji i danych (instrukcja docs/live-setup.md oraz docs/claude-chat-experiment.md). Należy potwierdzić faktyczny identyfikator Sonnet, budżety, tag lokalnego Qwen, status Marketaux/SEC/Twelve Data/EODHD i rzeczywisty upływ kolejnych cykli. Cloud nie może otrzymywać prywatnych pozycji; pytania wymagające księgi zachowują granicę prywatności i wymagają jawnego lokalnego trybu.
