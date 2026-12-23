# Clarity

[Raport zmian w News Intelligence i Clarity AI](docs/intelligence/REPORT_PL.md) · [Rejestr wdrożenia i dalszych prac](PROFESSIONAL_REGISTER.md)

[Centrum wiedzy i start na Windows](INTELLIGENCE_FACTORY_SETUP.md) · [Architektura](FINANCIAL_INTELLIGENCE_ARCHITECTURE.md) · [Odbiór prezentacji](INVESTOR_DEMO_READINESS.md)

**[Clarity 1.0](CLARITY_1_0_READINESS.md)** · [Odbiór Windows i iPhone](OWNER_ACTIONS.md) · [Windows bez Dockera](docs/live-setup.md) · [Kontrakt API](API_CONTRACTS.md) · [Ostatni raport inżynierski](ENGINEERING_COMPLETION_REPORT.md)

Uruchom `.\live.ps1` i otwórz [Clarity](http://127.0.0.1:8000/). Zatwierdzony DemoApp otwiera się bez logowania na komputerze z backendem. Portfele przeglądarki są oddzielone od księgi serwerowej. Początkowe pozycje w nowej przeglądarce są przykładowe. Notowania wymagają danych dostawców, a modele syntetyczne mają własne oznaczenia. Lokalny dostęp nie oznacza publicznego API bez autoryzacji.

[Przebudowa interfejsu i zrzuty przed i po](docs/DESIGN.md)
Prywatna aplikacja PWA do analizy portfela. Gałąź `develop`. Ceny i scenariusze w opcjonalnym demo są syntetyczne. Wyniki opisują założenia modelu i nie stanowią rekomendacji.

## Uruchomienie na komputerze

Wymagane są Python 3.12 i Docker Compose v2 z obsługą `--wait`. Polecenia wykonaj w katalogu repozytorium.

```sh
git clone --branch develop https://github.com/michelducal-beep/clarity.git
cd clarity
python setup_demo.py
docker compose --env-file backend/.env up -d --wait --build
```

Otwórz [Clarity](http://127.0.0.1:8000). Bez kluczy zewnętrznych dostępne są funkcje lokalne i jawne scenariusze syntetyczne. Aplikacja nie wymaga kodu dostępu na 127.0.0.1 przy zwykłym użyciu w przeglądarce. Token prywatnego API pozostaje potrzebny do innych klientów i zdalnego dostępu. Klucze dostawców zostają na serwerze.

Zatrzymaj aplikację poleceniem `docker compose --env-file backend/.env down`. Wolumen bazy pozostaje. Zachowaj lokalny plik konfiguracji. Zmiana hasła w pliku nie zmieni hasła w istniejącym wolumenie. Przy migracji ze starszej wersji Compose wykonaj kopię bazy i skonfiguruj zgodne hasło roli PostgreSQL.

## Wariant bez Dockera

Zainstaluj Node.js 22.13+ i Python 3.12. W aktywnym środowisku wirtualnym wykonaj poniższe polecenia. Ten wariant domyślnie używa lokalnego SQLite.

```sh
python setup_demo.py
npm ci
npm run check
npm run build
python -m pip install -r backend/requirements.txt
python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

## Pierwszy test

1. Utwórz osobny portfel testowy w Portfel → Pozycje → + Nowy. Dodaj transakcję z potwierdzoną ceną wykonania.
2. Sprawdź Status cen, źródło i godzinę. W Analizie użyj porównania Ledoit–Wolf, które rozdziela dane dostawców i model syntetyczny.
3. Wpływ odczytuje archiwum według wyceny widocznych pozycji. Pusty raport nie stanowi dowodu, że na rynku nic się nie dzieje.
4. Zapisz kopię testowego portfela na serwerze i odtwórz po zmianie. Sprawdź Clarity AI na pytaniu o portfel.
5. Zatrzymaj serwer i odśwież kartę. Powłoka PWA i księga przeglądarki działają offline. Dane dostawców i AI wymagają serwera.

## Przekazanie

- [Aktualna macierz funkcjonalności](FUNCTIONALITY_MATRIX.md)
- [Rejestr postępów i kryteria odbioru](IMPLEMENTATION_PROGRESS.md)

- [Stan modułów i punkt wznowienia](TASK_STATUS.md)
- [Instalacja, diagnostyka, kopie i aktualizacja](docs/setup.md)
- [Czynności właściciela](FINAL_INTEGRATION_CHECKLIST.md)
- [Księga i rentowność](docs/portfolio.md) · [Katalog i ETF](docs/knowledge.md)
- [Ryzyko i symulacje](docs/quant.md) · [Research Lab](docs/research.md) · [Wpływ](docs/news.md)

- [Integracje, pola konfiguracji i importy](docs/integrations.md)
- [Metody, ograniczenia i testy](docs/roadmap.md)
- [PWA, iPhone i wersja statyczna](docs/frontend.md)
- [Kontrakt backendu](backend/README.md)
- [Pierwotne założenia](docs/WORK_HANDOFF.md)

Plik `Clarity-PWA.zip` w głównym katalogu zawiera archiwalny prototyp. Aktualny pakiet generuje `npm run build` w `dist/` oraz GitHub Actions w artefakcie Clarity-PWA po udanych testach. Nie publikuj katalogu źródłowego ani API. Konfiguracja Vercel obejmuje tylko interfejs statyczny.

