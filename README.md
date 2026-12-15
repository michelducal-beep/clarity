# Clarity

[Centrum wiedzy i start na Windows](INTELLIGENCE_FACTORY_SETUP.md) · [Architektura](FINANCIAL_INTELLIGENCE_ARCHITECTURE.md) · [Odbiór prezentacji](INVESTOR_DEMO_READINESS.md)

**[Clarity 1.0](CLARITY_1_0_READINESS.md)** · [Odbiór Windows i iPhone](OWNER_ACTIONS.md) · [Windows bez Dockera](docs/live-setup.md) · [Kontrakt API](API_CONTRACTS.md) · [Ostatni raport inżynierski](ENGINEERING_COMPLETION_REPORT.md)

Uruchom `.\live.ps1` i otwórz [prywatny portfel USD](http://127.0.0.1:8000/#live). Strona startowa otwiera Live USD. Przycisk „Wróć do demo” prowadzi do odrębnych przykładów pod `#home`. Oba tryby używają osobnych ksiąg.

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

Otwórz [Clarity](http://127.0.0.1:8000). Bez kluczy zewnętrznych działają wszystkie widoki demonstracyjne. Do kopii portfela, importów i integracji otwórz **ⓘ → Integracje**, wklej tylko wartość `CLARITY_TOKEN` z lokalnego `backend/.env` i wybierz **Sprawdź połączenie**. Token wygasa w interfejsie po przeładowaniu. Klucze dostawców zostają na serwerze.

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

1. Na starcie sprawdź portfel przykładowy i zmień zakres wykresu. W lupie wybierz NVDA i dodaj dwie jednostki. W portfelu wartość demo wyniesie 1040 PLN.
2. W analizie sprawdź wagi, korelację i porównanie Ledoit–Wolf. W symulatorze zmień udział GLD i horyzont. Symulacja nie zapisuje transakcji.
3. We Wpływie otwórz decyzję Fed. Uruchom próbę syntetyczną. Sprawdź też przykład BTC z niewystarczającą próbą.
4. Po podaniu tokenu zapisz kopię portfela, zamknij pozycję i odtwórz kopię. Wypróbuj kanał ECB w zakładce Wpływ.
5. Po pierwszym załadowaniu zatrzymaj serwer i odśwież kartę. Widoki lokalne pozostają dostępne. Dostęp do serwera wraca po jego uruchomieniu.

## Przekazanie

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
