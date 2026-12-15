"""Visual fixture only. Intercept every request, including provider-facing routes."""

import datetime as dt
import math
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
folder = root / "docs/design/implementation"
folder.mkdir(parents=True, exist_ok=True)
weights = dict(
    NVDA=0.25, AAPL=0.2, BTC=0.18, CAT=0.14, MCD=0.11, SBUX=0.055, NKE=0.055, MSFT=0.01
)
stamp = "2026-03-31T18:00:00Z"
total = 142860.24
nav = [
    dict(
        at=(dt.date(2026, 1, 1) + dt.timedelta(days=i)).isoformat(),
        value=total
        * (
            1
            + (i - 89) * 0.0012
            + 0.006 * math.sin(i * 0.39)
            + 0.013 * math.sin(i * 0.14)
        ),
    )
    for i in range(90)
]
nav[-1]["value"] = total
book = dict(
    revision="fixture",
    status="success",
    weights=weights,
    as_of=stamp,
    total_usd=total,
    cash_usd=0,
    trades=[],
    quotes={},
    nav=nav,
    twr=0.124,
    holdings=[dict(asset_id=k, value_usd=v * total) for k, v in weights.items()],
)
events = [
    dict(
        id=str(i),
        source="Test UI",
        title=title,
        category="Makro",
        symbols=symbols,
        exposure=sum(weights[k] for k in symbols),
        direct=sum(weights[k] for k in symbols),
        indirect=0,
        importance=sum(weights[k] for k in symbols),
        published=stamp,
        scenarios=[
            "Niższe stopy mogą zmniejszyć koszt finansowania.",
            "Wyższe stopy mogą zwiększyć koszt finansowania.",
        ]
        if not i
        else [],
    )
    for i, (title, symbols) in enumerate(
        [
            ("Decyzja Fed w sprawie stóp procentowych", ["NVDA", "AAPL", "MSFT"]),
            ("Wyniki NVIDIA powyżej oczekiwań", ["NVDA"]),
        ]
    )
]
metrics = dict(
    exposures=dict(sector={"Technologia":.46,"Konsumenckie":.22,"Krypto":.18,"Przemysł":.14}),
    diversification_score=72,
    volatility=0.23,
    drawdown=-0.11,
    capital_hhi=0.17,
    effective_holdings=5.8,
    regime={},
    half_volatility=[],
    factor_risk=[],
    concentration=dict.fromkeys(["sector", "country", "currency", "kind"], {}),
    fear=dict(score=None, components={}),
    correlation=[],
    contributions=None,
)
report = dict(
    status="success",
    observations=89,
    metrics=metrics,
    assets=[],
    sources={},
    charts=dict(index=[], dates=[], stress=[], sentiment=[]),
    individual={},
    as_of=stamp[:10],
)
responses = {
    "/live/alerts": dict(rules=dict(enabled=False,minimum=.15,quiet_from=22,quiet_until=7,daily_limit=5),items=[dict(uid="nv",title=events[1]["title"],importance=.25,read=False)]),
    "/health": dict(api_version=1),
    "/status": dict(storage="fixture", providers=[]),
    "/live/portfolio": book,
    "/live/news": dict(items=events, revision="fixture", history=report),
    "/live/risk": report,
    "/live/explain": dict(
        status="success",
        context=dict(
            historical_data={
                "NVDA": {
                    "5": dict(
                        count=12,
                        median=0.01,
                        benchmark="SPY",
                        path_count=12,
                        excess_path=dict(
                            median=[0, 0.01, 0, -0.01, 0, 0.01],
                            band_10_90=[
                                [0, -0.02, -0.01, -0.03, -0.01, -0.02],
                                [0, 0.03, 0.02, 0.01, 0.03, 0.04],
                            ],
                        ),
                    )
                }
            }
        ),
    ),
    "/live/search": dict(
        items=[
            dict(
                id="NVDA",
                name="NVIDIA",
                ticker="NVDA",
                exchange="NASDAQ",
                currency="USD",
            )
        ]
    ),
    "/live/quote": dict(
        status="success", observed_at=stamp, source="Test UI", price_usd=125
    ),
    "/live/simulate": dict(
        report, amount_usd=10000, funding="additional",
        after=dict(
            metrics=dict(
                metrics,
                exposures=dict(sector={"Technologia":.4953,"Konsumenckie":.2056,"Krypto":.1682,"Przemysł":.1309}),
                volatility=0.24,
                diversification_score=70,
                capital_hhi=0.18,
                drawdown=-0.12,
            )
        ),
        proposed={
            k: (v * total + (10000 if k == "NVDA" else 0)) / (total + 10000)
            for k, v in weights.items()
        },
    ),
}


def serve(route):
    path = urlsplit(route.request.url).path
    if path in responses:
        route.fulfill(json=responses[path])
    elif path in ("/", "/app.js", "/app.css", "/art-A.webp", "/version.json"):
        route.fulfill(path=root / "dist" / (path[1:] or "index.html"))
    else:
        route.fulfill(status=404, json={})


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME"))
    page = browser.new_page(
        viewport={"width": 390, "height": 844},
        service_workers="block",
        reduced_motion="reduce",
        timezone_id="Europe/Warsaw",
    )
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda e: (print(e), errors.append(str(e))))
    page.route("**/*", serve)
    page.goto("http://127.0.0.1:8000/")

    def click(text):
        page.get_by_role("button", name=text, exact=True).first.click()

    measurements = {}

    def shot(name, anchor=None):
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.evaluate("window.scrollTo(0,0)")
        if anchor:
            page.locator(anchor).first.evaluate("(e)=>e.scrollIntoView({block:'start'})")
        measurements[name] = page.evaluate("""() => [...document.querySelectorAll(
            'header, .horizon, .wealth, .snapshot, .tiles, .story, .shortcut, .segments, .curve, .mix, .panorama, .eventFacts, .band, .condition, .impactTop button, article:has(.factorGauge), .rankbars, .sim-input, .compare, .groups, .takeaway, .composer, .cdock'
        )].filter(e=>e.offsetWidth).map(e=>{
            const {x,y,width,height}=e.getBoundingClientRect()
            const style=getComputedStyle(e)
            return [e.className||e.tagName,...[x,y,width,height].map(Math.round),style.fontSize,style.padding,style.gap]
        })""")
        page.screenshot(path=folder / (name + ".png"), animations="disabled")

    page.get_by_label("Kod dostępu").fill("fixture")
    click("Otwórz portfel USD")
    click("Portfel")
    shot("portfolio")
    page.get_by_label("Zakres wykresu").select_option("7")
    page.locator(".detailed svg").click(position={"x": 40, "y": 45})
    assert "2026" in page.locator(".detailed output").inner_text()
    click("Ryzyko")
    click("Pobierz historię i oblicz")
    page.get_by_text("Clarity Diversification Score", exact=True).wait_for()
    shot("analysis")
    click("Start")
    page.locator(".snapshot").wait_for()
    shot("start")
    page.get_by_text(events[0]["title"], exact=True).first.click()
    page.locator(".impactTop .band svg").wait_for()
    shot("impact")
    if page.viewport_size["width"] == 390:
        cta = page.locator(".impactTop button").bounding_box()
        assert cta["y"] + cta["height"] <= page.locator(".cdock").bounding_box()["y"]
    click("Reakcje historyczne")
    page.get_by_text("Przebieg nadwyżki", exact=False).first.click()
    page.get_by_label("Okres od wydarzenia").fill("3")
    assert "D+3 · mediana -1.00 pp." in page.locator(".reaction output").inner_text()
    click("Symulator")
    page.get_by_label("Instrument", exact=True).fill("NVDA")
    click("Znajdź instrument")
    page.locator(".scroll button").first.click()
    page.locator('[name="amount"]').fill("10000")
    click("Porównaj przed i po · bez zapisu")
    page.locator(".paired").first.wait_for()
    shot("simulator")
    assert page.locator(".groups section > div").count() == 4
    click("Future Lab ›")
    shot("future-lab")
    click("Clarity AI")
    shot("chat")
    click("Alerty")
    page.get_by_text("Alerty w aplikacji", exact=True).wait_for()
    shot("notifications", "fieldset article:last-child")
    click("Aktywa")
    page.get_by_label("Instrument", exact=True).fill("NVIDIA")
    click("Znajdź instrument")
    page.locator(".scroll button").first.wait_for()
    shot("search", "fieldset form")
    page.locator(".scroll button").first.click()
    page.locator("fieldset h2").filter(has_text="NVDA").first.wait_for()
    shot("asset", "fieldset h2")
    responses["/live/news"] = dict(items=[], revision="empty")
    responses["/live/portfolio"] = dict(book, revision="empty", weights={}, holdings=[], nav=[], total_usd=0, twr=None)
    page.reload()
    page.get_by_label("Kod dostępu").fill("fixture")
    click("Otwórz portfel USD")
    page.locator(".snapshot").wait_for()
    shot("empty")
    page.reload()
    pending = []
    page.route("**/health", lambda route: pending.append(route))
    page.get_by_label("Kod dostępu").fill("fixture")
    click("Otwórz portfel USD")
    page.get_by_text("Pobieranie danych…").wait_for()
    shot("loading")
    pending[0].fulfill(status=401, json={})
    page.get_by_text("Wymagany serwer Clarity API v1.", exact=False).wait_for()
    shot("error")
    (folder/"measurements.json").write_text(json.dumps(measurements,indent=2)+"\n",encoding="utf-8")
    browser.close()
