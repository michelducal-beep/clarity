"""Run against the built app with a disposable DB, no provider credentials."""

from playwright.sync_api import sync_playwright, expect
import os, threading, socket, sys, time, uvicorn
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import tempfile, secrets

scratch = tempfile.TemporaryDirectory()
os.environ["CLARITY_DB"] = str(Path(scratch.name) / "test.sqlite3")
os.environ["CLARITY_TOKEN"] = secrets.token_urlsafe(32)
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", "")
from main import app


def check(engine, width):
    browser = engine.launch(
        executable_path=os.getenv("CHROME") if engine.name == "chromium" else None
    )
    ctx = browser.new_context(viewport={"width": width, "height": 844}, has_touch=True, reduced_motion="reduce")
    page = ctx.new_page()
    page.set_default_timeout(15000 if engine.name == "webkit" else 6000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(
        uvicorn.Config(app, log_level="error", timeout_keep_alive=1)
    )
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    assert server.started
    page.goto(f"http://127.0.0.1:{sock.getsockname()[1]}/")
    page.locator('[data-page="home"]').wait_for()
    page.get_by_text("Portfel prywatny ›").click()
    page.get_by_text("Zaloguj się do Clarity").wait_for()
    if width == 320:
        page.get_by_label("Kod dostępu").fill("invalid")
        page.get_by_text("Otwórz portfel USD").click()
        page.get_by_text("Nie udało się potwierdzić dostępu.", exact=False).wait_for()
        assert page.get_by_label("Kod dostępu").input_value() == ""
        page.get_by_label("Kod dostępu").fill(os.environ["CLARITY_TOKEN"])
        page.get_by_text("Otwórz portfel USD").click()
        page.get_by_role("button", name="Ustawienia", exact=True).click()
        page.get_by_text("API v1 ·",exact=False).wait_for()
        page.get_by_text("API v1 ·",exact=False).click()
        page.get_by_text("Centrum wiedzy",exact=True).click()
        page.get_by_text("Odśwież raport",exact=True).click()
        page.get_by_text("Waliduj modele",exact=True).wait_for()
        page.get_by_text("Sprawdź zakres bez pobierania",exact=True).click()
        page.get_by_text("Zatwierdź zakres i uruchom",exact=True).wait_for()
        assert os.environ["CLARITY_TOKEN"] not in page.url
        page.evaluate("window.dispatchEvent(new Event('offline'))")
        page.get_by_text("Offline ·",exact=False).wait_for()
        page.evaluate("window.dispatchEvent(new Event('online'))")
        page.get_by_text("· połączono",exact=False).wait_for()
        page.reload()
        page.get_by_text("Zaloguj się do Clarity").wait_for()
    page.get_by_text("Wróć do demo").click()

    def click(name):
        page.get_by_role("button", name=name, exact=True).first.click()

    def has(text):
        expect(page.locator("body")).to_contain_text(text, timeout=4000)

    has("Dywersyfikacja")
    page.evaluate("navigator.serviceWorker.ready.then(()=>true)")
    if width == 390:
        from quant_ui import check_quant
        from research_ui import check_research
        from extended_ui import ledger

        ledger(page)
        check_quant(page)
        check_research(page)
        has("Dywersyfikacja")
    if width == 430:
        page.locator(".ticker").first.click()
        expect(page.get_by_role("dialog")).to_be_visible()
        click("Zamknij profil")
        click("Szukaj")
        click("Wybierz BTC")
        click("Kwota USD")
        page.locator('[name=qty]').fill("1000")
        page.locator('[name=price]').fill("95000")
        page.locator('[name=fx]').fill("4")
        has("0,010526")
        page.evaluate("location.hash='metrics'")
        click("Mapa udziałów")
        for view in ["Sektory", "Geografia", "Waluty", "Ryzyko", "Korelacje"]:
            page.locator(".at-views").get_by_role("button", name=view).click()
        page.locator("nav").get_by_role("button",name="Start").click()
    page.get_by_text("Historia i okresy",exact=True).click()
    for name in ("1D", "1T", "1M", "1R", "2R"):
        click(name)
    click("Szukaj")
    page.get_by_role("textbox", name="Szukaj").fill("MSFT")
    has("MICROSOFT")
    assert page.get_by_label("Ilość jednostek").count() == 0
    page.get_by_role("textbox", name="Szukaj").fill("NVDA")
    page.get_by_label("Ilość jednostek").fill("2")
    page.get_by_role("button", name="Zapisz transakcję").click()
    has("2 szt.")
    page.evaluate("location.hash='metrics'")
    click("Porównaj z Ledoit–Wolf · API")
    has("Spearman")
    click("Symulator aktywa →")
    click("Zmiana alokacji")
    page.get_by_text("Ryzyko i korelacje",exact=True).click()
    page.get_by_role("slider").first.fill("35")
    has("35,0%")
    has("Zmienność po zmianie ·")
    click("Wpływ")
    page.get_by_text("Decyzja Fed w sprawie stóp").click()
    click("Zbadaj próbę syntetyczną · API")
    has("mediana ponad")
    click("Integracje")
    page.get_by_text("Wersja aplikacji", exact=True).click()
    click("Sprawdź wersję serwera")
    has("Uruchomiona wersja jest zgodna z serwerem.")
    page.get_by_label("Token prywatnego API").fill(os.environ["CLARITY_TOKEN"])
    click("Sprawdź połączenie")
    has("Serwer działa")
    page.get_by_text("Import danych badawczych").click()
    page.get_by_label("Plik danych").set_input_files(
        {
            "name": "test.json",
            "mimeType": "application/json",
            "buffer": b'[{"source":"NVDA","target":"SPY","verified":true,"relationship":"test","observed_at":"2024-01-01T10:00:00Z","evidence":"fixture"}]',
        }
    )
    click("Importuj do bazy")
    has("Zapisano rekord")
    if width == 390:
        from extended_ui import knowledge

        knowledge(page)
    click("Portfel")
    click("Pozycje")
    click("Zapisz kopię na serwerze")
    has("Kopia nr")
    click("Zamknij")
    has("Brak pozycji")
    page.on("dialog", lambda d: d.accept())
    click("Odtwórz ostatnią kopię")
    expect(page.get_by_role("button",name="Zamknij",exact=True)).to_be_visible()
    has("2 szt.")
    for route in [
        "home",
        "portfolio",
        "search",
        "impact",
        "analysis",
        "sim",
        "event0",
        "research",
        "knowledge",
        "notifications",
        "stress",
        "info",
    ]:
        page.evaluate("(r)=>location.hash=r", route)
        page.locator(f'section[data-page="{route}"]').wait_for()
        page.evaluate("window.scrollTo(0,0)")
        if route=="home":has("Dywersyfikacja")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), route
        assert page.locator("select:visible").evaluate_all("""nodes => nodes.every(node => {
            const style = getComputedStyle(node);
            return (node.closest(".scenario") ? parseFloat(style.fontSize)>=12 : style.appearance === "none" && style.backgroundColor === "rgb(16, 24, 38)")
                && style.color !== style.backgroundColor;
        })"""), route
        if width == 390 and route != "info" and os.getenv("CLARITY_SHOTS"):
            folder = Path(os.environ["CLARITY_SHOTS"])
            folder.mkdir(parents=True, exist_ok=True)
            from visual import compare
            png = page.screenshot(
                path=str(folder / f"{engine.name}-{route}.png"), animations="disabled"
            )
            compare(page, png, engine.name, route)
        assert page.evaluate(
            "document.querySelector('nav.cdock').getBoundingClientRect().bottom<=innerHeight+1"
        )
        assert (
            page.evaluate("getComputedStyle(document.body).backgroundColor")
            == "rgb(5, 9, 16)"
        )
    page.wait_for_function("navigator.serviceWorker.controller !== null")
    if width == 390:
        from unittest.mock import patch
        import live_market

        async def quote(asset):
            stamp = live_market.now().isoformat()
            return dict(asset_id=asset["id"], observed_at=stamp, retrieved_at=stamp,
                        price_usd=125, market="open", fx_at=None, source="fixture")

        import live_features
        from datetime import timedelta

        async def bars(source, symbol, start, end):
            day = live_market.now().date()
            return {str(day-timedelta(days=i)): {"price":100+i%7+(i%11 if source=="CoinGecko" else 0)}
                    for i in range(120,0,-1)}

        async def news():
            return dict(data=[dict(title="NVIDIA earnings update", source="fixture",
                         published_at=live_market.now().isoformat(),
                         entities=[dict(symbol="NVDA", exchange="NASDAQ")])])

        with (patch.object(live_market, "request", quote),
              patch.object(live_features, "fetch_history", bars),
              patch.object(live_market.providers, "news", news)):

            click("Portfel prywatny ›")
            has("Twój portfel dziś")
            click("Portfel")
            previous = page.locator(".live .wealth").inner_text()
            click("Aktywa")
            page.get_by_role('textbox',name='Instrument',exact=True).fill("NVDA")
            click("Znajdź instrument")
            page.locator(".live .scroll button").first.click()
            has("fixture")
            click("Porównaj historyczne okresy stresu")
            has("Potrzeba 273 cen")
            page.locator('[name="quantity"]').fill("2")
            page.locator('[name="price"]').fill("100")
            click("Zapisz · NVDA")
            has("Operacja zapisana")
            click("Odśwież ceny z API")
            has("Historia wycen USD")
            previous_value = "$250.00" if previous=="$0.00" else "$500.00"
            has(previous_value)
            page.get_by_text("Operacje ·",exact=False).first.click()
            page.get_by_text("Korekta lub anulowanie").first.click()
            page.locator('.live [name="reason"]').first.fill("Test korekty")
            page.locator('.live [name="price"]').first.fill("101")
            page.get_by_role("button",name="Zatwierdź zmianę").first.click()
            has("Przeliczono księgę.")
            has("101 USD")
            page.get_by_text("Dziennik zmian",exact=True).click()
            click("Pobierz ostatnie wpisy i wersje")
            has("Zastąpiona · NVDA")
            click("Optymalizacja")
            has("Koncentracja portfela")
            click("Ryzyko")
            page.get_by_text("Porównanie z rynkiem", exact=True).click()
            click("Porównaj z SPY")
            has("Beta 1.00")
            page.get_by_text("Warunki makroekonomiczne · FRED", exact=True).click()
            click("Odczytaj zapisane")
            has("pokrycie 0.00%")
            click("Pobierz historię i oblicz")
            has("119 wspólnych zwrotów")
            click("Korelacje")
            has("Do porównania korelacji")
            click("Dywersyfikacja")
            has("Efektywna liczba pozycji")
            click("Ryzyko")
            has("Ryzyko historyczne")
            click("Aktywa")
            page.get_by_role('textbox',name='Instrument',exact=True).fill("BTC")
            click("Znajdź instrument")
            page.locator(".live .scroll button").first.click()
            page.locator('[name="amount"]').fill("125")
            click("Porównaj przed i po · bez zapisu")
            has("119 wspólnych zwrotów")
            has("Ekspozycja po symulacji")
            has("Zmiana po symulacji")
            assert page.locator(".difference").count() >= 3
            click("Symulator")
            has("Zmień aktywo")
            click("Future Lab ›")
            has("Historyczne wyniki")
            page.get_by_label("Zmiana ceny pozycji").fill("-100")
            expect(page.locator(".lab .wealth")).to_have_text("$0.00")
            click("Wyzeruj zmiany")
            expect(page.locator(".lab .wealth")).to_have_text(previous_value)
            assert not page.locator('[name="quantity"]').count()
            click("Wpływ")
            page.get_by_text("Odśwież źródło",exact=True).click()
            click("Pobierz wiadomości")
            has("NVIDIA earnings update")
            has("NVDA · 100.00%")
            click("Reakcje historyczne")
            has("n=0")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            for title in ("Start", "Portfel", "Symulator", "Clarity AI", "Wpływ"):
                page.locator("nav.cdock").get_by_role("button", name=title, exact=True).click()
                if title in ("Start", "Wpływ", "Clarity AI"):
                    has("NVIDIA earnings update")
                if os.getenv("CLARITY_SHOTS"):
                    page.screenshot(path=str(folder / f"{engine.name}-live-{title}.png"))
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            click("Clarity AI")
            import portfolio_chat

            async def answer(model, prompt, payload, schema):
                assert "NVDA" in payload["facts"]["wagi"]
                assert "historia" in payload["facts"]
                return '{"answer":"Test kontekstu NVDA","sources":["wagi","historia"]}'

            with patch.dict(os.environ, {"OLLAMA_MODEL":"fixture"}), patch.object(
                    portfolio_chat.providers,"local_completion",answer):
                page.get_by_label("Zapytaj o portfel").fill("Co dominuje?")
                click("Zapytaj Clarity AI")
                has("Test kontekstu NVDA")
                click("Start")
                click("Clarity AI")
                has("Test kontekstu NVDA")
                click("Wyczyść rozmowę")
                expect(page.locator("body")).not_to_contain_text("Test kontekstu NVDA")
            # Real API and numerical tools, without a model or cloud call.
            with patch.object(portfolio_chat.providers, "local_completion",
                              side_effect=portfolio_chat.providers.IntegrationUnavailable("offline")):
                page.get_by_label("Kontekst",exact=True).select_option("simulate")
                page.get_by_label("Kwota USD",exact=True).fill("125")
                page.get_by_label("Zapytaj o portfel").fill("Co zmienia dodanie BTC?")
                click("Zapytaj Clarity AI")
                page.locator(".answers .groups").wait_for(timeout=15000)
                has("Dostępne są wyłącznie wyniki obliczeń")
                if os.getenv("CLARITY_SHOTS"):
                    page.locator(".answers").evaluate("el=>el.scrollIntoView()")
                    page.screenshot(path=str(folder / f"{engine.name}-tools.png"))
                click("Otwórz symulację ›")
                expect(page.locator('[name="amount"]')).to_have_value("125")
                click("Wpływ")
                page.locator(".story").filter(has_text="NVIDIA earnings update").first.click()
                click("✦ Pełna analiza w Clarity AI")
                click("Zapytaj Clarity AI")
                page.locator(".answers .band").wait_for(timeout=10000)
                if os.getenv("CLARITY_SHOTS"):
                    page.locator(".answers").last.evaluate("el=>el.scrollIntoView()")
                    page.screenshot(path=str(folder / f"{engine.name}-event-tools.png"))
                page.get_by_role("button", name="Nowa rozmowa").first.click()
                page.locator(".threads summary").click()
                click("Co zmienia dodanie BTC?")
                page.locator(".answers .band").wait_for()
            click("Alerty")
            page.get_by_text("Zużycie API i limity", exact=True).click()
            click("Sprawdź liczniki")
            has("odpowiedzi z pomiarem")
            click("Zapisz ustawienia")
            click("Aktywa")
            page.get_by_role('textbox',name='Instrument',exact=True).fill("AAPL")
            click("Znajdź instrument")
            page.locator(".live .scroll button").first.click()
            has("fixture")
            page.get_by_label("Rodzaj operacji").select_option("spinoff")
            page.locator('[name="parent_id"]').select_option("NVDA")
            page.locator('[name="quantity"]').fill("0.5")
            page.locator('[name="cost_percent"]').fill("10")
            page.locator('[name="broker_ref"]').fill("QA-"+engine.name)
            click("Zapisz · AAPL")
            has("Operacja zapisana")
            has("NVDA → AAPL")
            page.get_by_text("Operacje ·",exact=False).first.click()
            page.get_by_text("Korekta lub anulowanie").first.click()
            page.locator('.live [name="action"]').first.select_option("cancel")
            page.locator('.live [name="reason"]').first.fill("Test anulowania")
            page.get_by_role("button",name="Zatwierdź zmianę").first.click()
            has("Przeliczono księgę.")
            expect(page.locator("body")).not_to_contain_text("NVDA → AAPL")
            click("Menu")
            click("Ustawienia")
            click("Wróć do demo")
            has("Dywersyfikacja")
    server.should_exit = True
    thread.join(5)
    assert not thread.is_alive()
    page.reload()
    assert (
        page.evaluate("getComputedStyle(document.body).backgroundColor")
        == "rgb(5, 9, 16)"
    )
    click("Portfel")
    click("Pozycje")
    has("2 szt.")
    page.evaluate("location.hash='metrics'")
    click("Porównaj z Ledoit–Wolf · API")
    has("Brak połączenia")
    assert not errors, errors
    print(engine.name, width, "OK")
    browser.close()


with sync_playwright() as pw:
    for engine in os.getenv("ENGINES", "chromium").split(","):
        for width in (320, 390, 430, 1440):
            check(getattr(pw, engine), width)
