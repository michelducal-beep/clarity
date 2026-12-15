"""Visual fixture only. Intercept every request, including provider-facing routes."""

import datetime as dt
import math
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
    "/health": dict(api_version=1),
    "/status": dict(storage="fixture", providers=[]),
    "/live/portfolio": book,
    "/live/news": dict(items=events, revision="fixture"),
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
        report,
        after=dict(
            metrics=dict(
                metrics,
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
    elif path in ("/", "/app.js", "/app.css", "/version.json"):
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
    page.set_default_timeout(4000)
    errors = []
    page.on("pageerror", lambda e: (print(e), errors.append(str(e))))
    page.route("**/*", serve)
    page.goto("http://127.0.0.1:8000/")

    def click(text):
        page.get_by_role("button", name=text, exact=True).first.click()

    def shot(name):
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=folder / (name + ".png"), animations="disabled")

    page.get_by_label("Kod dostępu").fill("fixture")
    click("Otwórz portfel USD")
    click("Portfel")
    shot("portfolio")
    click("Ryzyko")
    click("Pobierz historię i oblicz")
    page.get_by_text("Clarity Diversification Score", exact=True).wait_for()
    shot("analysis")
    click("Start")
    page.locator(".snapshot").wait_for()
    shot("start")
    page.get_by_text(events[0]["title"], exact=True).first.click()
    shot("impact")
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
    click("Future Lab ›")
    shot("future-lab")
    click("Clarity AI")
    shot("chat")
    browser.close()
