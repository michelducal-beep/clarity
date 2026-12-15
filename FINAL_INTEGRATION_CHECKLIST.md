# Odbiór Clarity

**[Clarity 1.0](CLARITY_1_0_READINESS.md)** · [Odbiór Windows i iPhone](OWNER_ACTIONS.md) · [Windows bez Dockera](docs/live-setup.md) · [Kontrakt API](API_CONTRACTS.md) · [Raport odbioru](FINAL_IMPLEMENTATION_REPORT.md)

Uruchom `.\live.ps1` i otwórz [prywatny portfel USD](http://127.0.0.1:8000/#live). Tryb demonstracyjny na stronie startowej zachowuje dotychczasowe dane. Oba tryby używają osobnych ksiąg.

## Alternatywa z Dockerem · 10–30 min

Potrzebujesz dostępu do repozytorium i uprawnień instalacyjnych na urządzeniu. Zainstaluj Git, Python 3.12 i Docker z Compose v2, uruchom Docker. Sprawdź warunki licencji Docker Desktop dla swojej organizacji. Demo nie wymaga zakupu danych.

```sh
git clone --branch develop https://github.com/michelducal-beep/clarity.git
cd clarity
python setup_demo.py setup
python setup_demo.py doctor
```

Na Windows użyj `py -3` zamiast `python`, na macOS i Linux w razie potrzeby `python3`. Program generuje CLARITY_TOKEN i POSTGRES_PASSWORD w backend/.env. Zachowaj je prywatnie. Otwórz http://127.0.0.1:8000, wpisz CLARITY_TOKEN w ⓘ i sprawdź połączenie. Potwierdź dostępność bazy oraz zapis i odczyt portfela. Odblokowuje prywatne API, analizy serwerowe i kopie.

## Opcjonalne źródła i model

Każdy wiersz wymaga Twojej licencji, tożsamości albo instalacji na urządzeniu. Dla każdej zmiany w **backend/.env** wykonaj z katalogu projektu `python setup_demo.py start` i ponownie otwórz ⓘ. Czasy pomijają oczekiwanie na przyznanie dostępu. Sprawdź limity przed testem.

| Potrzebny dostęp i pole | Test i odblokowana funkcja | Koszt i czas |
|---|---|---|
| Twoje konto EODHD z FX, EODHD_API_KEY | Analiza → Historia EODHD, sprawdź wspólne daty i wartości PLN | wg planu, 5–10 min |
| Twój klucz Twelve Data z zapytaniami zbiorczymi, TWELVE_DATA_API_KEY | Integracje → Pobierz ceny USD, sprawdź AAPL i SPY | wg planu, 5 min |
| Twój klucz CoinGecko Demo, COINGECKO_API_KEY | Pobierz ceny USD, sprawdź BTC i czas odczytu | wg limitu konta, 5 min |
| Twój klucz Marketaux, MARKETAUX_API_KEY | Wpływ → Marketaux, porównaj źródło i godzinę nagłówka | wg planu, 5 min |
| Prawdziwy identyfikator i kontakt zgodny z regułami SEC, SEC_USER_AGENT | Odśwież katalog SEC i sprawdź wyszukiwanie emitenta | bez zakupu klucza, 5 min |
| Lokalna Ollama i akceptacja licencji wybranego modelu. Wykonaj `ollama pull qwen2.5:3b` i `ollama list`. Ustaw OLLAMA_MODEL=qwen2.5:3b i OLLAMA_URL=http://127.0.0.1:11434 poza Compose | Wpływ → analiza „NVDA reports quarterly results.”, porównaj cytat. Jeśli kontener nie widzi hosta, użyj [uruchomienia lokalnego](README.md) | sprzęt, energia i transfer wg własnych kosztów, 10–60 min |
| Twoje uprawnienia do składów ETF, notowań, wyników zdarzeń i źródeł relacji. Bez zmiennych i bez dodatkowego pliku konfiguracji | `python setup_demo.py doctor`, potem [import](docs/knowledge.md) w Analizie i ⓘ. Porównaj datę publikacji, walutę, wagę niepokrytą i liczbę próbek z oryginałem przed zatwierdzeniem | wg licencji, 15–60 min na przygotowany zbiór |

## Prywatny iPhone i odbiór · 15–30 min

Wymaga Twojego telefonu i kontroli dostępu do sieci. Zainstaluj Tailscale na obu urządzeniach, zaloguj je do własnej prywatnej sieci, ogranicz dostęp do urządzeń właściciela. Wykonaj `tailscale status`. W backend/.env podaj CLARITY_PRIVATE_HOST równy pełnej nazwie DNS komputera bez protokołu, portu i końcowej kropki. Wykonaj `python setup_demo.py start`, następnie `tailscale serve --bg http://127.0.0.1:8000` i `tailscale serve status`. Zweryfikuj prywatny adres HTTPS i [scenariusz Safari](docs/frontend.md). Koszt zależy od planu sieci. Umożliwia korzystanie z API na telefonie bez publicznego wdrożenia.

Na własnym urządzeniu zweryfikuj czytelność wykresów, klawiaturę, VoiceOver, uruchomienie offline i odtworzenie przykładowego portfela. Użyj `python setup_demo.py doctor`, bez dodatkowych zmiennych ani opłat. Przeznacz 10 min na decyzję o akceptacji demo.
