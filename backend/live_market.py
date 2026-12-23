"""Private market adapter. No dependency on demo price fields."""

import asyncio
import math
import re
from datetime import date, datetime, timedelta, timezone

import knowledge
import listings
import providers
import store
from transport import IntegrationUnavailable

TD = "https://api.twelvedata.com/"
CG = "https://api.coingecko.com/api/v3/"
UTC = timezone.utc
EXCHANGES = {"NASDAQ": "XNAS", "NYSE": "XNYS", "NYSE ARCA": "ARCX"}
SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9.\-]{0,29}")
COIN = re.compile(r"[a-z0-9][a-z0-9_-]{0,99}")
MIC = re.compile(r"[A-Z0-9]{4}")
CURRENCY = re.compile("[A-Z]{3}")


def now():
    return datetime.now(UTC)


def registry():
    records = {r["id"]: r for r in store.records("live_registry")}
    for key, row in knowledge.registry().items():
        if row["kind"] not in ("crypto", "equity", "etf", "unknown"):
            continue
        if row["kind"] == "unknown":
            if not key.startswith("SEC:") or not row.get("mic"):
                continue
            row["kind"] = "equity"
            row["currency"] = "USD"
        if row["kind"] == "equity" and row.get("mic") in ("XNAS", "XNYS", "ARCX"):
            row["providers"].setdefault("eod", row["ticker"] + ".US")
        records[key] = row
    return listings.apply(records)


def credentials():
    return {"x-cg-demo-api-key": providers.config("COINGECKO_API_KEY")}


async def discover(query, kind):
    if kind == "sec":
        return await sec_lookup(query)
    items = registry()
    source = "registry"
    if kind == "equity":
        result = await providers.fetch(
            TD + "symbol_search",
            {"symbol": query, "apikey": providers.config("TWELVE_DATA_API_KEY")},
        )
        rows = result["data"]
        source = "Twelve Data"
    elif kind == "crypto":
        result = await providers.fetch(CG + "search", {"query": query}, credentials())
        rows = result["coins"]
        source = "CoinGecko"
    else:

        def score(a):
            words = (
                a["ticker"],
                a["name"],
                a["id"],
                a.get("isin") or "",
                *(e["previous"] for e in a.get("listing_history", [])),
            )
            return min(
                (
                    0 if query.upper() == s.upper() else 1
                    for s in words
                    if query.casefold() in s.casefold()
                ),
                default=2,
            )

        return sorted([a for a in items.values() if score(a) < 2], key=score)[:40]
    if not isinstance(rows, list):
        raise ValueError()
    matches = {}
    saved = {}
    for r in rows[:40]:
        if not isinstance(r, dict):
            continue
        symbol = str(r.get("symbol") or "").upper()
        name = r.get("instrument_name" if kind == "equity" else "name")
        if (
            not SYMBOL.fullmatch(symbol)
            or not isinstance(name, str)
            or not name.strip()
        ):
            continue
        if kind == "equity":
            if r.get("instrument_type") not in (
                "Common Stock",
                "American Depositary Receipt",
                "Stock",
            ):
                continue
            mic = str(r.get("mic_code") or "")
            currency = str(r.get("currency") or "")
            if not MIC.fullmatch(mic) or not CURRENCY.fullmatch(currency):
                continue
            key = "TD:" + mic + ":" + symbol
            exchange = r.get("exchange")
            mapping = {"twelve": symbol}
            if currency == "USD" and mic in ("XNAS", "XNYS", "ARCX"):
                mapping["eod"] = symbol + ".US"
            existing = [
                i
                for i, a in items.items()
                if a.get("mic") == mic
                and a["ticker"] == symbol
                and a.get("currency") == currency
            ]
        else:
            coin = str(r.get("id") or "")
            if not COIN.fullmatch(coin):
                continue
            key = "CG:" + coin
            currency, exchange, mic = "USD", "CoinGecko", None
            mapping = {"coingecko": coin}
            existing = [
                i for i, a in items.items() if a["providers"].get("coingecko") == coin
            ]
        if len(existing) > 1:
            continue
        if len(existing) == 1:
            matches[existing[0]] = items[existing[0]]
            continue
        if key in items:
            continue
        row = dict(
            id=key,
            ticker=symbol,
            kind=kind,
            name=name[:300],
            mic=mic,
            exchange=exchange,
            providers=mapping,
            currency=currency,
            source=source,
            updated=now().isoformat(),
            country=r.get("country"),
            sector=None,
            industry=None,
        )
        saved[key] = matches[key] = row
    if saved:
        store.archive("live_registry", saved)
    return list(matches.values())


def positive(value):
    if isinstance(value, bool):
        raise ValueError()
    n = float(value)
    if not math.isfinite(n) or not 0 < n <= 1e15:
        raise ValueError()
    return n


def timestamp(value):
    t = datetime.fromtimestamp(positive(value), UTC)
    if (t - now()).total_seconds() > 60 or t.year < 2000:
        raise ValueError()
    return t


def venue_matches(expected, actual):
    return expected == actual or expected == "XNAS" and actual in {"XNGS", "XNMS", "XNCM"}


async def twelve(symbol, mic=None):
    params = {"symbol": symbol, "apikey": providers.config("TWELVE_DATA_API_KEY")}
    if mic:
        params["mic_code"] = mic
    try:
        row = await providers.fetch(TD + "quote", params)
    except IntegrationUnavailable:
        # XNAS is the operating MIC; Twelve Data may require a segment MIC.
        # Retry without a venue filter, then enforce the original identity below.
        if mic != "XNAS":
            raise
        params = dict(params)
        params.pop("mic_code")
        row = await providers.fetch(TD + "quote", params)
    if row["symbol"].upper() != symbol:
        raise ValueError()
    venue = str(row.get("mic_code") or EXCHANGES.get(str(row.get("exchange")).upper())).upper()
    # Nasdaq Global Select, Global Market and Capital Market are XNAS segments.
    if mic and not venue_matches(mic, venue):
        raise ValueError()
    return row


async def eod_close(a):
    """Last completed US session close, never represented as a live quote."""
    symbol = a["ticker"].upper()
    if (
        a.get("kind") not in {"equity", "etf"}
        or a.get("currency") != "USD"
        or a.get("mic") not in {"XNAS", "XNYS", "ARCX"}
        or not SYMBOL.fullmatch(symbol)
        or a["providers"].get("eod") != symbol + ".US"
    ):
        raise ValueError("Unsupported EOD fallback")
    today = now().date()
    rows = await providers.fetch(
        "https://eodhd.com/api/eod/" + symbol + ".US",
        {
            "api_token": providers.config("EODHD_API_KEY"),
            "from": (today - timedelta(days=10)).isoformat(),
            "to": (today - timedelta(days=1)).isoformat(),
            "fmt": "json",
        },
    )
    if not isinstance(rows, list):
        raise ValueError("Invalid EOD response")
    valid = {}
    for row in rows:
        try:
            day = date.fromisoformat(row["date"])
            if today - timedelta(days=10) <= day < today and day.weekday() < 5:
                price = positive(row["close"])
                if day in valid and valid[day] != price:
                    raise ValueError("Conflicting EOD prices")
                valid[day] = price
        except (KeyError, TypeError):
            continue
    if not valid:
        raise ValueError("No completed session")
    day = max(valid)
    # Date-only observation: do not invent an exchange timestamp.
    observed = datetime.combine(day, datetime.min.time(), tzinfo=UTC)
    return dict(
        asset_id=a["id"],
        price_usd=valid[day],
        native_price=valid[day],
        currency="USD",
        fx_usd=1.0,
        fx_at=None,
        source="EODHD",
        observed_at=observed.isoformat(),
        session=day.isoformat(),
        retrieved_at=now().isoformat(),
        delay_seconds=None,
        market="unknown",
        method="previous-session-close-v1",
    )


async def request(a):
    symbol = a["ticker"].upper()
    fx = 1.0
    fx_at = None
    if a["kind"] == "crypto":
        coin = a["providers"]["coingecko"]
        if not COIN.fullmatch(coin):
            raise ValueError()
        data = await providers.fetch(
            CG + "simple/price",
            {"ids": coin, "vs_currencies": "usd", "include_last_updated_at": "true"},
            credentials(),
        )
        price = positive(data[coin]["usd"])
        observed = timestamp(data[coin]["last_updated_at"])
        source, market, currency = "CoinGecko", "continuous", "USD"
    else:
        mic = a.get("mic") or ""
        if not MIC.fullmatch(mic) or not SYMBOL.fullmatch(symbol):
            raise ValueError()
        try:
            row = await twelve(symbol, mic)
        except (IntegrationUnavailable, ValueError, TypeError, KeyError, AttributeError):
            return await eod_close(a)
        currency = row["currency"]
        if not CURRENCY.fullmatch(currency) or currency != a.get("currency"):
            raise ValueError()
        observed = timestamp(row.get("last_quote_at") or row["timestamp"])
        price = positive(row["close"])
        opened = row.get("is_market_open")
        market = (
            "open" if opened is True else "closed" if opened is False else "unknown"
        )
        source = "Twelve Data"
        if currency != "USD":
            rate = await twelve(currency + "/USD")
            fx = positive(rate["close"])
            fx_at = timestamp(rate.get("last_quote_at") or rate["timestamp"])
    return dict(
        asset_id=a["id"],
        price_usd=positive(price * fx),
        native_price=price,
        currency=currency,
        fx_usd=fx,
        fx_at=fx_at.isoformat() if fx_at else None,
        source=source,
        observed_at=observed.isoformat(),
        retrieved_at=now().isoformat(),
        delay_seconds=None,
        market=market,
        method="live-quote-v1",
    )


def classify(row, error=None):
    row = dict(row)
    error = error or row.get("failure")
    age = (now() - datetime.fromisoformat(row["observed_at"])).total_seconds()
    limit = {"closed": 96 * 3600, "continuous": 900}.get(row["market"], 1800)
    old_fx = (
        row["fx_at"]
        and (now() - datetime.fromisoformat(row["fx_at"])).total_seconds() > 3600
    )
    return dict(
        row,
        status=(
            "stale"
            if error or age > limit or old_fx or row.get("method") == "previous-session-close-v1"
            else "success"
        ),
        age_seconds=max(0, int(age)),
        error=error,
    )


async def get_quote(a, refresh=True):
    key = a["id"]
    last = store.get_record("live_quote", key)
    if a.get("activity", "active") != "active":
        return (
            classify(last, "inactive")
            if last
            else dict(asset_id=key, status="missing", price_usd=None, error="inactive")
        )
    if last and last.get("listing_revision") != a.get("listing_revision"):
        if not refresh:
            return classify(last, "listing_changed")
        last = dict(last, failure="listing_changed")
    if (
        last
        and not last.get("failure")
        and (
            not refresh
            or (now() - datetime.fromisoformat(last["retrieved_at"])).total_seconds()
            < 300
        )
    ):
        return classify(last)
    if last and not refresh:
        return classify(last)
    reason = "missing"
    if refresh:
        try:
            row = await request(a)
            row["listing_revision"] = a.get("listing_revision")
            if last and row["observed_at"] < last["observed_at"]:
                last = dict(last, failure="out_of_order")
                store.archive("live_quote", {key: last})
                return classify(last)
            store.archive("live_quote", {key: row})
            return classify(row)
        except IntegrationUnavailable as exc:
            reason = (
                "rate_limited"
                if "429" in str(exc) or "Limit" in str(exc)
                else "provider_unavailable"
            )
        except (
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OverflowError,
            OSError,
        ):
            reason = "invalid_response"
    if last:
        last = dict(last, failure=reason)
        store.archive("live_quote", {key: last})
        return classify(last)
    return dict(
        asset_id=key,
        status="missing",
        price_usd=None,
        error=reason,
        source=None,
        observed_at=None,
        retrieved_at=None,
    )


async def batch(ids, assets, refresh=True):
    keys = sorted(set(ids))
    out = {}
    for start in range(0, len(keys), 3):
        part = keys[start : start + 3]
        jobs = [get_quote(assets[k], refresh) for k in part if k in assets]
        out.update({r["asset_id"]: r for r in await asyncio.gather(*jobs)})
    return out


async def sec_lookup(query):
    raw = await providers.fetch(
        "https://www.sec.gov/files/company_tickers_exchange.json",
        {},
        {"User-Agent": providers.config("SEC_USER_AGENT")},
    )
    needle = query.casefold()
    rows = {}
    for values in raw["data"]:
        if not isinstance(values, list) or len(values) != len(raw["fields"]):
            continue
        row = dict(zip(raw["fields"], values))
        ticker, name, cik, exchange = (
            row.get(k) for k in ("ticker", "name", "cik", "exchange")
        )
        if not all(isinstance(s, str) and s.strip() for s in (ticker, name, exchange)):
            continue
        if not (
            SYMBOL.fullmatch(ticker)
            and exchange.upper() in EXCHANGES
            and re.fullmatch(r"[1-9][0-9]{0,9}", str(cik))
            and len(name) <= 300
        ):
            continue
        if (
            needle not in ticker.casefold()
            and needle not in name.casefold()
            and needle != str(cik)
        ):
            continue
        rows[f"{cik}:{exchange}:{ticker}"] = dict(
            ticker=ticker,
            name=name,
            cik=cik,
            exchange=exchange,
            source="SEC",
            retrieved=now().isoformat(),
        )
    selected = sorted(
        rows,
        key=lambda k: (rows[k]["ticker"].casefold() != needle, rows[k]["ticker"], k),
    )[:40]
    if not selected:
        return []
    store.archive("profiles", {k: rows[k] for k in selected})
    indices = {
        (
            str(rows[k]["cik"]),
            rows[k]["ticker"],
            EXCHANGES[rows[k]["exchange"].upper()],
        ): i
        for i, k in enumerate(selected)
    }
    result = [
        a
        for a in registry().values()
        if (a["providers"].get("sec"), a["ticker"], a.get("mic")) in indices
    ]
    return sorted(
        result, key=lambda a: indices[(a["providers"]["sec"], a["ticker"], a["mic"])]
    )
