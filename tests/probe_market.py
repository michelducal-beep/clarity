"""Explicit network opt-in. Run in a new interpreter, never against a user ledger."""

import asyncio
import json
import os
import secrets
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


async def check(client):
    results = {}
    for symbol in ("NVDA", "BTC"):
        quote = (await client.get("/live/quote", params={"asset_id": symbol})).json()
        results[symbol] = quote.get("status", "failed")
        if results[symbol] != "success":
            continue
        if not (
            quote.get("price_usd", 0) > 0
            and quote["observed_at"]
            and quote["source"] == ("CoinGecko" if symbol == "BTC" else "Twelve Data")
        ):
            results[symbol] = "invalid_response"
            continue
        trade = dict(
            uid="probe-" + symbol,
            asset_id=symbol,
            kind="buy",
            at=datetime.now(timezone.utc).isoformat(),
            quantity="1",
            price=f"{quote['price_usd']:.8f}",
        )
        saved = await client.post("/live/trades", json=trade)
        saved.raise_for_status()
    book = (await client.get("/live/portfolio")).json()
    expected = {k for k, v in results.items() if v == "success"}
    if (
        not expected
        or expected != set(book.get("weights", {}))
        or book.get("status") != "success"
    ):
        results["valuation"] = "unverified"
        return results
    results["valuation"] = "success" if len(expected) == 2 else "partial"
    risk = (await client.post("/live/risk")).json()
    results["risk"] = risk.get("status", "failed")
    if results["risk"] == "success" and not (
        risk.get("observations", 0) >= 60
        and risk["metrics"]["volatility"] >= 0
        and set(risk["assets"]) == expected
    ):
        results["risk"] = "invalid_response"
    return results


async def main():
    with tempfile.TemporaryDirectory() as temp:
        token = secrets.token_urlsafe(32)
        os.environ.update(
            CLARITY_TOKEN=token,
            CLARITY_DB=str(Path(temp) / "probe.db"),
            DATABASE_URL="",
            LIVE_REFRESH_MINUTES="0",
            NEWS_INTERVAL_MINUTES="0",
        )
        from main import app

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://127.0.0.1",
            headers={"Authorization": "Bearer " + token},
        ) as client:
            return await check(client)


if __name__ == "__main__":
    if sys.argv[1:] != ["--probe"]:
        raise SystemExit("Pass --probe to consume market API quota.")
    try:
        report = asyncio.run(main())
    except Exception:
        raise SystemExit("Local market verification failed.") from None
    print(json.dumps(report))
    raise SystemExit(0 if all(value == "success" for value in report.values()) else 1)
