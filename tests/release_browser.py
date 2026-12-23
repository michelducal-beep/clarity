"""Approved DemoApp through FastAPI, with disconnected providers. Build first."""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time

import uvicorn
from playwright.sync_api import sync_playwright, expect

# Each browser engine is an independent virtual device suite. Run it against
# its own disposable private API, so eight unrelated browser contexts sharing
# one loopback address cannot cumulatively exhaust the production write quota.
# All original per-engine online/offline and boundary assertions still run.
_requested_engines = os.getenv("ENGINES", "chromium,webkit").split(",")
if __name__ == "__main__" and len(_requested_engines) > 1:
    for _engine in _requested_engines:
        subprocess.run([sys.executable, __file__], env=dict(os.environ, ENGINES=_engine), check=True)
    raise SystemExit(0)

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
tmp = tempfile.TemporaryDirectory()
os.environ.update(CLARITY_DB=str(Path(tmp.name)/"test.sqlite3"), DATABASE_URL="",
                  CLARITY_TOKEN=secrets.token_urlsafe(32), PYTHON_DOTENV_DISABLED="1",
                  OLLAMA_MODEL="fixture", LIVE_REFRESH_MINUTES="0", NEWS_INTERVAL_MINUTES="0")
import main
import providers
import live

REFERENCE = """Przeprowadź kompleksową analizę mojego aktualnego portfela. Oceń ryzyko, dywersyfikację, koncentrację, korelacje i fundamenty poszczególnych aktywów. Uwzględnij aktualne wiadomości oraz sytuację makroekonomiczną. Wskaż możliwości optymalizacji portfela. Wykorzystaj dostępne narzędzia analityczne, przedstaw konkretne dane liczbowe, źródła oraz uzasadnienie ekonomiczne swoich wniosków. Jeżeli brakuje danych, wyraźnie to zaznacz."""


async def offline(*args, **kwargs):
    raise providers.IntegrationUnavailable("offline")


async def quote(asset):
    stamp = live.market.now().isoformat()
    value = {"NVDA": 125, "AAPL": 250, "BTC": 90000}.get(asset.get("ticker"), 50)
    return dict(asset_id=asset["id"], observed_at=stamp, retrieved_at=stamp,
                price_usd=value, market="continuous" if asset["kind"]=="crypto" else "open",
                fx_at=None, source="fixture")


async def bars(source, symbol, start, end):
    from datetime import date, timedelta
    day = date.fromisoformat(end)
    return {str(day-timedelta(days=i)): {"price":100+i%7+(i%11 if source=="CoinGecko" else 0),"close":100+i%7+(i%11 if source=="CoinGecko" else 0)}
            for i in range(120,0,-1)}


reply_started = threading.Event()
reply_release = threading.Event()


async def model(model, prompt, payload, schema):
    import asyncio
    if payload.get("question") == "Kontrola izolacji rozmowy.":
        reply_started.set()
        if not await asyncio.to_thread(reply_release.wait, 20):
            raise AssertionError("reply gate was not released")
    await asyncio.sleep(.2)
    if schema and "claims" in schema.get("properties", {}):
        proof=payload["articles"][0]
        return json.dumps({"claims":[{"article_id":proof["article_id"],"quote":proof["title"],"kind":"hypothesis","mechanism":"demand","statement":"Popyt może zmienić marże.","direction":"uncertain"}],"missing_data":[]})
    answer = "Dostępne dane wymagają sprawdzenia."
    return json.dumps({"corrected_answer": answer}) if schema else answer


providers.fetch = live.regimes.update = live.live_context.headlines = offline
live.market.request = quote
live.live_features.fetch_history = bars
providers.local_completion = model

# Real ingestion, persistent cluster and semantic validator; fixture model
# transport and prices only. No paid calls or data from private portfolios.
from datetime import UTC, datetime, timedelta
import asyncio
import news_events
import store
published=datetime.now(UTC)-timedelta(hours=1)
news_uid,=live.live_context.archive_articles([
    dict(title="NVDA earnings update",source="fixture",published_at=published.isoformat(),
         entities=[dict(symbol="NVDA",exchange="NASDAQ")]),
    dict(title="NVIDIA earnings update",source="fixture2",published_at=(published+timedelta(seconds=1)).isoformat(),
         entities=[dict(symbol="NVDA",exchange="NASDAQ")])
])
assert asyncio.run(news_events.process_one("fixture"))
event=store.get_record(news_events.EVENTS,news_uid)
assert event["article_count"]==2
assert store.get_record(news_events.ANALYSES,event["revision"])["claims"]

# Separate synthetic publications for recency and partial-data interactions.
live.live_context.archive_articles([
    dict(title=title, source="Próba kontrolna", published_at=(published-timedelta(hours=h)).isoformat())
    for title,h in [("AAPL · prognozy sprzedaży na kolejny kwartał", 3),
                    ("Bitcoin · płynność na giełdach kryptowalut", 6),
                    ("NVDA · archiwalny komunikat o dostawach", 50)]
])

# A browser session must not need the private server ledger.
async def no_ledger(*args, **kwargs):
    raise AssertionError("Unexpected private ledger read")

live.dashboard = no_ledger
sock = socket.socket()
sock.bind(("127.0.0.1", 0))
base = f"http://127.0.0.1:{sock.getsockname()[1]}"
server = uvicorn.Server(uvicorn.Config(main.app, log_level="error", lifespan="off"))
thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
thread.start()
for _ in range(200):
    if server.started:
        break
    time.sleep(.05)
assert server.started
def route(page, name):
    page.evaluate("(name)=>location.hash=name", name)
    page.locator(f'[data-page="{name}"]').wait_for()
    page.evaluate("window.scrollTo(0,0)")


def click(page,name):
    page.get_by_role("button", name=name, exact=True).first.click()


def has(page,text):
    expect(page.locator("body")).to_contain_text(text, timeout=10000)


def wait_js(page, expression, seconds=15):
    # Evaluate an actual function instead of Playwright's string-eval polling;
    # strict CSP is preserved, including when service-worker takes control.
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if page.evaluate(expression):
            return
        time.sleep(.1)
    raise AssertionError("Browser state did not become ready: "+expression)


def check(page, width, engine):
    # First launch: explicitly demo, with no manufactured holdings in analytics.
    with page.expect_request(lambda r:r.url.endswith("/live/dashboard-news"),timeout=20000) as request:
        page.goto(base+"/#live")
    assert request.value.post_data_json["visible_positions"]=={}
    has(page,"Portfel demonstracyjny")
    wait_js(page,"() => navigator.serviceWorker.controller !== null",30)
    # Controlled owned-book fixture. A different date distinguishes this
    # integration test from historical automatically seeded demo rows.
    page.evaluate("""() => localStorage.setItem('clarity.trades.v2',JSON.stringify([
      {id:'NVDA',kind:'trade',quantity:100,price:130,currency:'USD',fx:4,at:'2026-01-03T12:00:00.000Z'},
      {id:'AAPL',kind:'trade',quantity:40,price:222.5,currency:'USD',fx:4,at:'2026-01-03T12:00:00.000Z'},
      {id:'BTC',kind:'trade',quantity:.1,price:95000,currency:'USD',fx:4,at:'2026-01-03T12:00:00.000Z'}
    ]))""")
    page.reload()
    page.locator('[data-page="home"]').wait_for()
    assert not page.get_by_text("Zaloguj się do Clarity").count()
    wait_js(page,"() => location.hash === '#home'")
    has(page, "$31,500.00")  # 100*125 + 40*250 + .1*90000
    expect(page.locator(".clarityHomeMetrics>button").first).to_contain_text("66") # 100*(1-HHI)
    expect(page.locator(".clarityHomeMetrics>button").first).to_contain_text("HHI · USD")
    if width==390:
        page.get_by_text("Historia i okresy",exact=True).click()
        with page.expect_response(lambda r:r.url.endswith("/live/dashboard-history-marks"),timeout=20000) as response:
            click(page,"Oblicz historię wyceny")
        assert set(response.value.request.post_data_json)=={"ids"}
        assert response.value.json()["basis"]=="raw_historical_marks_not_account_nav"
        has(page,"Pokrycie:")
    route(page,"risk")
    has(page,"Ryzyko · historia USD")
    has(page,"Udział w ryzyku (Euler)")
    route(page,"correlations")
    has(page,"Korelacja Pearsona")
    route(page,"portfolio")
    expect(page.locator(".structure")).to_contain_text("39.7%")
    expect(page.locator(".structure")).to_contain_text("31.7%")
    expect(page.locator(".structure")).to_contain_text("28.6%")
    route(page,"home")
    has(page, "NVDA earnings update")
    assert not page.get_by_text("NVDA · archiwalny komunikat o dostawach").count()
    page.get_by_text("NVDA earnings update", exact=True).first.click()
    page.locator('[data-page="impact"]').wait_for()
    expect(page.get_by_text("NVDA earnings update",exact=True).first).to_be_visible()
    has(page,"39,68%")
    has(page,"Popyt może zmienić marże.")
    expect(page.locator(".researchNote")).to_contain_text("Jakość wyniku")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    if width in (390,1440) and os.getenv("CLARITY_SHOTS"):
        folder=Path(os.environ["CLARITY_SHOTS"])
        folder.mkdir(parents=True,exist_ok=True)
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=str(folder/f"{engine}-note-{width}.png"),animations="disabled")
    click(page,"Sprawdź wrażliwość względem SPY")
    has(page,"Brak odpowiedniego zestawu wspólnych notowań")
    page.get_by_text("Jak wyliczono wpływ?",exact=True).click()
    has(page,"2 artykuł(y)")
    click(page,"Sprawdź zweryfikowane analogie")
    has(page,"Brak zweryfikowanych analogii")
    if width==390:
        click(page,"Omów wydarzenie w Clarity AI")
        page.locator('[data-page="ai"]').wait_for()
        with page.expect_response(lambda r:r.url.endswith("/live/chat"),timeout=40000) as response:
            page.press("#prompt","Enter")
        assert response.value.ok
        assert response.value.request.post_data_json["event_id"]==news_uid
        assert response.value.json()["tools"]["event"]["semantic"]["claims"]
    click(page,"Start")
    page.locator('[data-page="home"]').wait_for()
    has(page,"NVDA earnings update")
    wait_js(page,"() => navigator.serviceWorker.controller !== null")
    page.locator(".ticker").first.scroll_into_view_if_needed()
    page.locator(".ticker").first.click()
    expect(page.locator("dialog[open]")).to_be_visible(timeout=12000)
    click(page,"Zamknij profil")
    for route_name in ("home","portfolio","positions","search","impact","analysis","sim",
                       "event0","research","knowledge","notifications","stress","metrics",
                       "breakdown","risk","correlations","info","ai"):
        route(page,route_name)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), route_name
        assert page.evaluate("document.querySelector('nav.cdock').getBoundingClientRect().bottom<=innerHeight+1"),route_name
        assert page.evaluate("getComputedStyle(document.body).backgroundColor")=="rgb(5, 9, 16)"
        if route_name=="impact":
            expect(page.locator(".researchStory")).to_have_count(3)
            if width in (390,1440) and os.getenv("CLARITY_SHOTS"):
                page.screenshot(path=str(folder/f"{engine}-feed-{width}.png"),animations="disabled")
            page.get_by_role("button",name="Archiwum 1",exact=True).press("Enter")
            expect(page.locator(".researchStory")).to_have_count(1)
            expect(page.locator(".researchStory")).to_contain_text("archiwalny komunikat")
            click(page,"Z analizą AI 1")
            expect(page.locator(".researchStory")).to_have_count(1)
            click(page,"24 godz. 3")
        if width==390 and os.getenv("CLARITY_SHOTS"):
            folder=Path(os.environ["CLARITY_SHOTS"])
            folder.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=str(folder/f"{engine}-{route_name}.png"),animations="disabled")
    for i, name in enumerate(("home","portfolio","impact","sim","ai")):
        page.locator("nav.cdock button").nth(i).click()
        page.locator(f'[data-page="{name}"]').wait_for()
    with page.expect_response(lambda r:r.url.endswith("/live/chat"),timeout=40000) as response:
        page.fill("#prompt", REFERENCE)
        page.press("#prompt", "Enter")
    r=response.value
    assert r.ok,(r.status,r.text()[:120])
    body=r.request.post_data_json
    assert body["visible_positions"]=={"NVDA":100,"AAPL":40,"BTC":.1}
    assert body["revision"]=="browser"
    result=r.json()
    assert result["diagnostics"]["intents"] and result["answer"]
    assert result["sources"]["portfel_interfejsu"]["total_usd"]==31500
    page.locator(".clarityAnswerText").last.wait_for()
    # Persistence while navigating and scope isolation after switching books.
    click(page,"Start")
    click(page,"Clarity AI")
    has(page,REFERENCE)
    if width==390:
        route(page,"sim")
        page.get_by_text("Ryzyko i korelacje",exact=True).click()
        with page.expect_response(lambda r:r.url.endswith("/live/dashboard-optimization"),timeout=20000) as response:
            click(page,"Minimalna wariancja · dane dostawców")
        result=response.value.json()
        assert result["status"]=="success", result
        assert abs(sum(result["target"].values())-1)<1e-8
        has(page,"Wariant minimalnej wariancji")
        page.get_by_text("Ograniczenia i koszt transakcji",exact=True).click()
        page.get_by_label("Maksymalna waga (%)",exact=True).fill("80")
        page.get_by_label("Maksymalny obrót netto (%)",exact=True).fill("10")
        page.get_by_label("Koszt od obrotu brutto (pb)",exact=True).fill("20")
        with page.expect_response(lambda r:r.url.endswith("/live/dashboard-optimization"),timeout=20000) as response:
            click(page,"Minimalna wariancja · dane dostawców")
        result=response.value.json()
        assert result["status"]=="success" and result["solver"]["constraints"]["max_weight"]==.8
        assert result["solver"]["turnover"]<=.1000001 and result["cost_bps"]==20
        has(page,"Szacowany koszt jednorazowy")
        page.get_by_text("Zaawansowane ustawienia Future Lab",exact=True).click()
        with page.expect_response(lambda r:r.url.endswith("/live/dashboard-future"),timeout=20000) as response:
            click(page,"Future Lab · dane dostawców")
        result=response.value.json()
        assert result["status"]=="success", result
        assert result["initial_usd"]==31500 and result["paths"]==500
        assert result["extended_quantiles"]==["p05","p10","p50","p90","p95"]
        has(page,"P05 / P10 / mediana / P90 / P95")
        has(page,"Porównanie historycznych ścieżek")
        route(page,"stress")
        with page.expect_response(lambda r:r.url.endswith("/live/dashboard-risk"),timeout=20000) as response:
            click(page,"Sprawdź stres na danych dostawców")
        result=response.value.json()
        assert result["status"]=="success" and 0<=result["metrics"]["stress_score"]<=100
        has(page,"Stres cenowy na danych dostawców")
        route(page,"ai")
    def switch_to_empty_book():
        route(page,"positions")
        click(page,"+ Nowy")
        page.get_by_label("Nazwa portfela").fill("QA")
        click(page,"Utwórz portfel")
        has(page,"Brak pozycji")
        route(page,"ai")
        expect(page.locator(".bubble")).to_have_count(0)

    if width==390:
        reply_started.clear()
        reply_release.clear()
        with page.expect_response(lambda r:r.url.endswith("/live/chat"),timeout=40000) as delayed:
            page.fill("#prompt","Kontrola izolacji rozmowy.")
            page.press("#prompt","Enter")
            try:
                assert reply_started.wait(10)
                switch_to_empty_book()
            finally:
                reply_release.set()
        assert delayed.value.ok
        delayed.value.json()
        # Browser processes the completed async request.
        page.wait_for_timeout(200)
        expect(page.locator(".bubble")).to_have_count(0)
    else:
        switch_to_empty_book()
    # Test private API over actual HTTP, no forged browser credentials.
    api=page.context.request
    unauthenticated=api.get(base+"/status")
    assert unauthenticated.status==401, unauthenticated.status
    assert api.get(base+"/status",headers={"Authorization":"Bearer "+os.environ["CLARITY_TOKEN"]}).ok
    assert api.post(base+"/live/dashboard-news",data={"visible_positions":{}}).status==401
    assert api.get(base+"/status",headers={"Origin":"https://unrelated.example","Authorization":"Bearer "+os.environ["CLARITY_TOKEN"]}).status==403
    if width==390:
        # Use the actual ledger form and the server-backed copy endpoint.
        route(page,"search")
        page.get_by_role("textbox",name="Szukaj").fill("NVDA")
        page.locator('[name=qty]').fill("2")
        page.locator('[name=price]').fill("100")
        page.get_by_role("button",name="Zapisz transakcję · NVDA",exact=True).click()
        page.locator('[data-page="positions"]').wait_for()
        has(page,"$250.00")
        assert page.locator(".holdingCard").count()==1
        page.get_by_text("Kopie zapasowe portfela",exact=True).click()
        click(page,"Zapisz kopię na serwerze")
        has(page,"Kopia nr")
        page.on("dialog",lambda d:d.accept())
        click(page,"Cofnij ostatnią transakcję")
        has(page,"Brak pozycji")
        click(page,"Odtwórz ostatnią kopię")
        has(page,"$250.00")
        route(page,"metrics")
        page.get_by_text("Modele demonstracyjne · dane syntetyczne",exact=True).click()
        click(page,"Porównaj z Ledoit–Wolf · API")
        has(page,"Spearman")
        has(page,"Ryzyko na danych dostawców")
        has(page,"model syntetyczny demo")
        from research_ui import check_research
        check_research(page)
        route(page,"sim")
        click(page,"Zmiana alokacji")
        page.get_by_role("slider").first.fill("35")
        page.locator(".scenario .assetSelect").first.click()
        page.get_by_role("dialog",name="Wyszukaj aktywo").get_by_role("button",name="Apple",exact=False).first.click()
        page.get_by_label("Źródło kapitału").select_option("0")
        page.get_by_label("Kwota inwestycji").fill("100")
        page.get_by_text("Ryzyko i korelacje",exact=True).click()
        with page.expect_response(lambda r:r.url.endswith("/live/dashboard-simulation"),timeout=20000) as response:
            click(page,"Sprawdź na danych dostawców")
        result=response.value.json()
        assert result["status"]=="success", result
        assert abs(result["proposed"]["AAPL"]-100/350)<1e-8
        has(page,"Symulacja na danych dostawców")
        has(page,"Wycena przed zmianą: $250.00")
        assert page.get_by_text("Koncentracja HHI ·",exact=False).count()==1
        page.locator(".scenario .insight").click()
        page.locator('[data-page="ai"]').wait_for()
        assert page.get_by_label("Kontekst").input_value()=="trial"
        with page.expect_response(lambda r:r.url.endswith("/live/chat"),timeout=40000) as response:
            page.press("#prompt","Enter")
        assert response.value.ok
        assert response.value.request.post_data_json["simulation"]=={"asset_id":"AAPL","amount_usd":100,"funding":"additional"}
        assert response.value.json()["tools"]["simulation"]["status"]=="success"
        has(page,"Warunkowa symulacja inwestycji")
        route(page,"positions")
        has(page,"$250.00")
        assert page.locator(".holdingCard").count()==1
        route(page,"info")
        page.get_by_text("Wersja aplikacji",exact=True).click()
        click(page,"Sprawdź wersję serwera")
        has(page,"Uruchomiona wersja jest zgodna z serwerem.")
        click(page,"Sprawdź połączenie")
        has(page,"Serwer działa")
        page.get_by_text("Import danych badawczych",exact=True).click()
        page.get_by_label("Plik danych").set_input_files({
            "name":"test.json","mimeType":"application/json",
            "buffer":b'[{"source":"NVDA","target":"SPY","verified":true,"relationship":"test","observed_at":"2024-01-01T10:00:00Z","evidence":"fixture"}]'})
        click(page,"Importuj do bazy")
        has(page,"Zapisano rekord")
        route(page,"knowledge")
        page.get_by_label("Ticker, ISIN lub nazwa").fill("NVDA")
        click(page,"Przeszukaj rejestr")
        has(page,"NVIDIA")
    route(page,"positions")


def offline_shell(page,width):
    # Shut down the actual HTTP service before reloading. This exercises the
    # service worker's cache path in both browser engines.
    page.reload()
    page.locator('[data-page="positions"]').wait_for()
    assert not page.get_by_text("Zaloguj się do Clarity").count()
    if width==390:
        assert page.locator(".holdingCard").count()==1


try:
    with sync_playwright() as pw:
        browsers=[]
        cases=[]
        for name in os.getenv("ENGINES", "chromium,webkit").split(","):
            browser=getattr(pw,name).launch(executable_path=os.getenv("CHROME") if name=="chromium" else None)
            browsers.append(browser)
            for width in (320,390,430,1440):
                page=browser.new_page(viewport={"width":width,"height":844},reduced_motion="reduce")
                errors=[]
                page.on("pageerror",lambda e,errors=errors:errors.append(str(e)))
                page.set_default_timeout(12000)
                check(page,width,name)
                cases.append((name,width,page,errors))
                print(name,width,"online PASS",flush=True)
        server.should_exit=True
        thread.join(10)
        assert not thread.is_alive()
        for name,width,page,errors in cases:
            offline_shell(page,width)
            assert not errors,errors
            print(name,width,"offline PASS",flush=True)
            page.close()
        for browser in browsers:
            browser.close()
finally:
    server.should_exit=True
    thread.join(10)
