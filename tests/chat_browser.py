"""Approved DemoApp through FastAPI, with disconnected providers. Build first."""
import json
import os
from pathlib import Path
import secrets
import socket
import sys
import tempfile
import threading
import time

import uvicorn
from playwright.sync_api import sync_playwright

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


async def quotes(ids):
    return {"quotes": {}}


async def model(model, prompt, payload, schema):
    answer = "Brak danych do pełnej oceny."
    return json.dumps({"corrected_answer": answer}) if schema else answer


providers.fetch = live.regimes.update = live.live_context.headlines = offline
live.dashboard_quotes = quotes
providers.local_completion = model
# Controlled official-calendar fixture using the actual parser and storage;
# source fetch and model inference remain separate acceptance levels.
from datetime import datetime, timedelta, timezone
import economic_calendar
calendar_now=datetime.now(timezone.utc)
calendar_date=(calendar_now+timedelta(days=2)).strftime("%Y%m%dT%H%M%SZ")
calendar_raw=("BEGIN:VCALENDAR\nPRODID:-//Department of Labor//Bureau of Labor Statistics//EN\nBEGIN:VEVENT\nUID:v81-calendar-fixture\nDTSTART:"+calendar_date+"\nSUMMARY:Employment Situation fixture\nEND:VEVENT\nEND:VCALENDAR\n").encode()
calendar_rows,calendar_invalid=economic_calendar.parse_bls(calendar_raw,calendar_now)
economic_calendar._persist(calendar_rows,calendar_invalid,calendar_now)
from store import archive
future_day=calendar_now+timedelta(days=3)
fomc_raw=(f'<p>Each meeting date is tentative until confirmed at the meeting immediately preceding it.</p><div class="panel-heading"><h4><a id="a">{future_day.year} FOMC Meetings</a></h4></div><div class="fomc-meeting__month x"><strong>{future_day.strftime("%B")}</strong></div><div class="fomc-meeting__date x">{future_day.day}</div>').encode()
fomc_rows,_=economic_calendar.parse_fomc(fomc_raw,calendar_now)
archive(economic_calendar.CURRENT,{economic_calendar.FOMC_SOURCE:dict(status="success",last_success=calendar_now.isoformat(),items=fomc_rows)})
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
try:
    with sync_playwright() as pw:
        for name in os.getenv("ENGINES", "chromium,webkit").split(","):
            browser = getattr(pw, name).launch(executable_path=os.getenv("CHROME") if name=="chromium" else None)
            for width in (320,390,430,1440):
                page = browser.new_page(viewport={"width": width, "height": 844}, reduced_motion="reduce")
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.set_default_timeout(10000)
                page.goto(base)
                page.locator('[data-page="home"]').wait_for()
                assert not page.get_by_text("Zaloguj się do Clarity").count()
                for i, route in enumerate(("home","portfolio","impact","sim","ai")):
                    page.locator("nav.cdock button").nth(i).click()
                    page.locator(f'[data-page="{route}"]').wait_for()
                with page.expect_response(lambda r:r.url.endswith("/live/chat")) as response:
                    page.fill("#prompt", REFERENCE)
                    page.press("#prompt", "Enter")
                r = response.value
                assert r.ok, (r.status, r.text()[:120])
                assert "visible_positions" in r.request.post_data_json
                result = r.json()
                assert result["diagnostics"]["intents"] and result["answer"]
                page.locator(".clarityAnswerText").last.wait_for()
                assert not errors, errors
                if width==390:
                    questions=["Omów wiadomość: Christine Lagarde, Boris Vujčić: Monetary policy statement",
                               "czy warto kupic aktualnie nvidie",
                               "ale ogolnie czy teraz jest dobra okazja do zakupu nvidia bo jest tanio"]
                    for q,mode in zip(questions,["EVENT_ANALYSIS","ASSET_INVESTMENT_ANALYSIS","ASSET_INVESTMENT_ANALYSIS"]):
                        with page.expect_response(lambda r:r.url.endswith("/live/chat"),timeout=40000) as response:
                            page.fill("#prompt",q)
                            page.press("#prompt","Enter")
                        r=response.value
                        assert r.ok,(r.status,r.text()[:120])
                        assert r.request.post_data_json["question"]==q
                        assert r.request.post_data_json["visible_positions"]=={}
                        result=r.json()
                        assert result["diagnostics"]["mode"]==mode
                        assert not {t["tool"] for t in result["diagnostics"]["tools"]}&{"investment_simulation","portfolio_risk","benchmark"}
                        page.locator(".clarityAnswerText").last.wait_for()
                        page.get_by_text("Clarity AI analizuje pytanie…",exact=True).wait_for(state="hidden")
                    print(name,width,"V7 three-question UI route PASS",flush=True)
                    page.locator("nav.cdock button").nth(2).click()
                    page.locator('[data-page="impact"]').wait_for()
                    page.get_by_text("FOMC · terminy wstępne",exact=True).wait_for()
                    assert page.get_by_text("niepotwierdzony termin, godzina nieustalona",exact=False).count()==1
                    page.get_by_text("Employment Situation fixture",exact=True).click()
                    page.locator('[data-page="ai"]').wait_for()
                    assert page.locator("#prompt").input_value()=="Omów nadchodzące wydarzenie BLS: Employment Situation fixture"
                    with page.expect_response(lambda r:r.url.endswith("/live/chat"),timeout=40000) as response:
                        page.press("#prompt","Enter")
                    result=response.value.json()
                    assert result["diagnostics"]["mode"]=="FUTURE_EVENT_ANALYSIS"
                    assert "Employment Situation fixture" in result["answer"]
                    print(name,width,"V8.1 calendar UI route PASS",flush=True)
                print(name, width, result["status"], flush=True)
                page.close()
            browser.close()
finally:
    server.should_exit = True
    thread.join(5)
