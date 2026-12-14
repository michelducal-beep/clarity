import asyncio
import hashlib
import re
from datetime import date, datetime, timedelta, timezone

from impact import map_assets
from market_data import aligned_returns
from providers import IntegrationUnavailable, assets, eod_history, news
from quant import analyze
from store import archive, records


def utc():
    return datetime.now(timezone.utc).isoformat()


async def research(ids, weights, units=None):
    if not ids or len(ids) != len(set(ids)) or not set(ids) <= assets.keys():
        raise ValueError("Invalid assets")
    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=760)
    symbols = list(
        dict.fromkeys(
            [assets[i]["eod"] for i in ids]
            + [assets[i]["currency"] + "PLN.FOREX" for i in ids]
        )
    )
    data = await asyncio.gather(
        *(eod_history(s, str(start), str(end)) for s in symbols)
    )
    prices = {}
    try:
        for s, rows in zip(symbols, data):
            prices[s] = {
                row["date"]: float(
                    row["close"] if s.endswith(".FOREX") else row["adjusted_close"]
                )
                for row in rows
                if start <= date.fromisoformat(row["date"]) <= end
            }
    except (KeyError, ValueError, TypeError):
        raise IntegrationUnavailable("Malformed EODHD data")
    series = {}
    for i in ids:
        base = prices[assets[i]["eod"]]
        fx = prices[assets[i]["currency"] + "PLN.FOREX"]
        series[i] = {d: base[d] * fx[d] for d in base.keys() & fx.keys()}
    aligned = aligned_returns(series)
    valuation = None
    if units is not None:
        if len(units) != len(ids):
            raise ValueError("Check units")
        day = aligned["dates"][-1]
        try:
            values = []
            for asset, n in zip(ids, units):
                rows = data[symbols.index(assets[asset]["eod"])]
                close = float(next(row["close"] for row in rows if row["date"] == day))
                values.append(
                    n * close * prices[assets[asset]["currency"] + "PLN.FOREX"][day]
                )
            if not all(0 < v < 1e25 for v in values):
                raise ValueError()
        except (ValueError, TypeError, KeyError, StopIteration):
            raise IntegrationUnavailable("Missing closing prices")
        valuation = sum(values)
        weights = [v / valuation for v in values]
    result = analyze(weights, aligned["returns"])
    archive(
        "prices",
        {
            i: {"series": s, "currency": "PLN", "source": "EODHD", "retrieved": utc()}
            for i, s in series.items()
        },
    )
    return {
        "start": aligned["dates"][0],
        "end": aligned["dates"][-1],
        "source": "EODHD",
        "currency": "PLN",
        "valuation": valuation,
        "weights": weights,
        "result": result,
    }


def mentions(text):
    return [
        s
        for s, a in assets.items()
        if re.search(r"(?<!\w)" + s + r"(?!\w)", text)
        or a["name"].casefold() in text.casefold()
    ]


def ingest(rows, weights, edges, compositions=()):
    history = sorted(
        compositions, key=lambda row: datetime.fromisoformat(row["observed_at"])
    )
    unique = {}
    for row in rows:
        try:
            title = " ".join(row["title"].split())[:500]
            published = datetime.fromisoformat(row["published_at"])
            if not title or not published.tzinfo:
                continue
            direct = mentions(title)
            factors = {
                e["source"]
                for e in edges
                if e["source"] not in assets
                and re.search(
                    r"(?<!\w)" + re.escape(e["source"]) + r"(?!\w)", title, re.I
                )
            }
            links = map_assets(
                direct + sorted(factors),
                [
                    e
                    for e in edges
                    if datetime.fromisoformat(e["observed_at"]) <= published
                ],
            )
            links = {k: v for k, v in links.items() if k in assets}
            current = {
                r["fund"]: r
                for r in history
                if datetime.fromisoformat(r["observed_at"]) <= published
            }
            for fund, record in current.items():
                names = [s for s in direct if s in record["weights"]]
                if names and fund not in links:
                    links[fund] = {
                        "kind": "indirect",
                        "relationship": "holdings",
                        "evidence": record["evidence"],
                        "observed_at": record["observed_at"],
                        "fraction": sum(record["weights"][s] for s in names),
                    }
            symbols = list(links)
            share = sum(w for w, s in zip(weights, assets) if s in links)
            score = sum(
                w
                * (
                    1
                    if links[s]["kind"] == "direct"
                    else 0.5 * links[s].get("fraction", 1)
                )
                for w, s in zip(weights, assets)
                if s in links
            )
            uid = hashlib.sha256(
                (str(published.date()) + title.casefold()).encode()
            ).hexdigest()
            unique[uid] = dict(
                title=title,
                published=published.isoformat(),
                source=str(row.get("source", "Marketaux"))[:120],
                url=str(row.get("url", ""))[:1024],
                assets=symbols,
                evidence=links,
                share=share,
                score=round(score * 100),
                category="macro"
                if re.search("inflation|rates|fed\\b", title, re.I)
                else "company"
                if links
                else "unknown",
                reaction=None,
                confidence=None,
            )
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    return unique


async def feed(weights, rows=None):
    raw = await news() if rows is None else {"data": rows}
    if not isinstance(raw, dict) or not isinstance(raw.get("data"), list):
        raise IntegrationUnavailable("Invalid news")
    items = ingest(raw["data"], weights, records("edges"), records("holdings"))
    archive(
        "news",
        {
            uid: {k: v for k, v in item.items() if k not in ("share", "score")}
            for uid, item in items.items()
        },
    )
    return sorted(items.values(), key=lambda x: x["published"], reverse=True)
