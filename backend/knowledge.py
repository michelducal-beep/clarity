"""Private, dated registry and evidence graph. All identifiers are data, never URLs."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

import httpx
import providers
import store
from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

router = APIRouter()
ID = Annotated[str, Field(min_length=1, max_length=100)]
Unit = Annotated[float, Field(gt=0, le=1)]
SEC = json.loads(Path(__file__).with_name("sec.json").read_text())
CLASSES = Literal[
    "equity", "etf", "crypto", "index", "bond", "commodity", "fx", "custom", "unknown"
]


def now():
    return datetime.now(UTC)


def stamp(x):
    return datetime.fromisoformat(x) if isinstance(x, str) else x


def digest(*fields):
    return sha256(json.dumps(fields, default=str).encode()).hexdigest()


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class Instrument(Strict):
    id: ID
    ticker: ID
    name: str = Field(min_length=1, max_length=300)
    kind: CLASSES
    exchange: ID | None = None
    mic: str | None = Field(default=None, pattern=r"^[A-Z0-9]{4}$")
    isin: str | None = Field(default=None, pattern=r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
    figi: str | None = Field(default=None, pattern=r"^[A-Z0-9]{12}$")
    lei: str | None = Field(default=None, pattern=r"^[A-Z0-9]{20}$")
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    country: ID | None = None
    sector: ID | None = None
    industry: ID | None = None
    providers: dict[ID, ID] = Field(default_factory=dict, max_length=24)
    source: str = Field(min_length=3, max_length=512)
    updated: AwareDatetime


def directory(extra=(), live=()):
    output = {}
    for s, a in providers.assets.items():
        kind = {"BTC": "crypto", "SPY": "etf", "VWCE": "etf", "GLD": "etf"}.get(
            s, "equity"
        )
        output[s] = Instrument(
            id=s,
            ticker=s,
            name=a["name"],
            kind=kind,
            currency=a["currency"],
            exchange=a["exchange"],
            mic=a["exchange"] if s != "BTC" else None,
            isin=a["isin"],
            providers={k: a[k] for k in ("eod", "coingecko") if k in a},
            source="Clarity · registry.json",
            updated="2026-12-14T00:00:00Z",
        ).model_dump(mode="json")
    for row in SEC["profiles"] + list(live):
        if not all(row.get(k) for k in ("ticker", "cik", "name", "exchange")):
            continue
        ticker = str(row["ticker"]).upper()
        exchange = str(row["exchange"])
        mic = {"NASDAQ": "XNAS", "NYSE": "XNYS", "NYSE ARCA": "ARCX"}.get(
            exchange.upper()
        )
        cik = str(row["cik"])
        if (ticker, cik) in {("NVDA", "1045810"), ("AAPL", "320193")}:
            output[ticker]["providers"]["sec"] = cik
            continue
        key = f"SEC:{cik}:{exchange}:{ticker}"
        output[key] = Instrument(
            id=key,
            ticker=ticker,
            name=row["name"],
            kind="unknown",
            exchange=exchange,
            mic=mic,
            providers={"sec": cik},
            source=SEC["source"],
            updated=row.get("retrieved", SEC["retrieved"] + "T00:00:00Z"),
        ).model_dump(mode="json")
    for x in extra:
        output[x["id"]] = x
    return output


def registry():
    return directory(store.records("instruments"), store.records("profiles"))


def aliases(rows):
    index = defaultdict(set)
    for k, item in rows.items():
        for name in [
            k,
            item["ticker"],
            item.get("isin"),
            item.get("figi"),
            item.get("lei"),
            *item.get("providers", {}).values(),
        ]:
            if name:
                index[name.upper()].add(k)
    return index


def normalized(raw, index):
    symbol = raw.strip().upper()
    if not symbol or symbol[0] in "=+-@" or len(symbol) > 100:
        raise HTTPException(422, "Invalid holding identifier")
    ids = index.get(symbol, set())
    if len(ids) > 1:
        raise HTTPException(
            422, "Ambiguous holding identifier, use a unique listing ID"
        )
    return next(iter(ids), symbol)


@router.post("/knowledge/registry")
def add_instruments(
    items: Annotated[list[Instrument], Field(min_length=1, max_length=5000)],
):
    rows = registry()
    identities = {}

    def keys(a):
        venue = (a.get("mic") or a.get("exchange") or "").upper()
        yield ("ticker", a["ticker"].upper(), venue)
        for key in ["isin", "figi"]:
            if a.get(key):
                yield (key, a[key], venue)

    for k, a in rows.items():
        for ident in keys(a):
            identities[ident] = k
    updates = {}
    for entry in items:
        a = entry.model_dump(mode="json")
        k = a["id"]
        if not k.startswith("USR:") or entry.updated > now():
            raise HTTPException(422, "Use USR: prefix and existing observations")
        if k in rows and (
            rows[k]["ticker"] != a["ticker"]
            or stamp(rows[k]["updated"]) > entry.updated
        ):
            raise HTTPException(409, "Cannot reassign or roll back listing")
        for identity in keys(a):
            if identities.setdefault(identity, k) != k:
                raise HTTPException(409, "Listing already registered")
        updates[k] = rows[k] = a
    store.archive("instruments", updates)
    return {"stored": len(updates)}


@router.get("/knowledge/registry")
def search(q: Annotated[str, Query(max_length=100)] = "", provider: str | None = None):
    rows = registry()
    idx = aliases(rows)
    term = q.strip().upper()
    found = []
    for k, a in rows.items():
        if provider and provider not in a["providers"]:
            continue
        if (
            not term
            or k in idx.get(term, ())
            or term in (k + " " + a["name"] + " " + a["ticker"]).upper()
        ):
            found.append(
                dict(
                    a,
                    analytics=k in providers.assets,
                    collision=len(idx[a["ticker"].upper()]) > 1,
                )
            )
    found.sort(key=lambda r: r["id"] not in idx.get(term, ()))
    return {"total": len(found), "items": found[:100]}


@router.get("/knowledge/enrich/{key}")
async def enrich(key: str, source: Literal["sec", "gleif", "openfigi"]):
    item = registry().get(key)
    if not item:
        raise HTTPException(404)
    try:
        if source == "sec":
            cik = item["providers"].get("sec", "")
            if not re.fullmatch(r"[0-9]{1,10}", cik):
                raise HTTPException(422, "No mapped CIK")
            url = f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json"
            doc = await providers.fetch(
                url, {}, {"User-Agent": providers.config("SEC_USER_AGENT")}
            )
            recent = doc["filings"]["recent"]
            candidates = [
                {
                    "industry": doc.get("sicDescription"),
                    "sic": doc.get("sic"),
                    "domicile": doc.get("stateOfIncorporation"),
                    "filings": [
                        dict(form=f, date=d, accession=a)
                        for f, d, a in list(
                            zip(
                                recent["form"],
                                recent["filingDate"],
                                recent["accessionNumber"],
                            )
                        )[:5]
                    ],
                }
            ]
        elif source == "gleif":
            url = "https://api.gleif.org/api/v1/lei-records"
            doc = await providers.fetch(
                url, {"filter[entity.legalName]": item["name"], "page[size]": 5}
            )
            candidates = [
                {"lei": d["id"], "name": d["attributes"]["entity"]["legalName"]["name"]}
                for d in doc["data"]
            ]
        else:
            if not item.get("isin"):
                raise HTTPException(422, "ISIN required")
            url = "https://api.openfigi.com/v3/mapping"
            candidates = await figi_candidates(item["isin"])
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        httpx.HTTPError,
    ):
        raise providers.IntegrationUnavailable("Invalid reference feed") from None
    data = {
        "id": key,
        "source": url,
        "retrieved": now().isoformat(),
        "verified": False,
        "candidates": candidates,
    }
    store.archive("candidates", {digest(key, source): data})
    return data


class Proof(Strict):
    evidence: str = Field(min_length=5, max_length=1000)
    verified: Literal[True]
    observed_at: AwareDatetime
    effective_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check_time(self):
        if self.observed_at > now():
            raise ValueError("Future observation")
        return self


class Edge(Proof):
    source: ID
    target: ID
    relationship: str = Field(min_length=1, max_length=120)
    dimension: Literal[
        "sector",
        "industry",
        "country",
        "region",
        "currency",
        "geography",
        "revenue",
        "supplier",
        "customer",
        "competitor",
        "ownership",
        "holding",
        "commodity",
        "rates",
        "inflation",
        "macro",
        "fundamental",
        "statistical",
        "geopolitics",
        "other",
    ] = "other"
    weight: Unit = 1
    confidence: Unit = 1
    direction: Literal[-1, 0, 1] = 0
    expires_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def valid(self):
        if (
            self.source == self.target
            or self.expires_at
            and self.expires_at
            <= max(self.observed_at, self.effective_at or self.observed_at)
        ):
            raise ValueError("Invalid relation")
        return self


@router.post("/graph")
def graph(edges: Annotated[list[Edge], Field(min_length=1, max_length=20000)]):
    entries = {}
    for e in edges:
        data = e.model_dump(mode="json")
        entries[
            digest(
                e.source,
                e.target,
                e.relationship,
                e.observed_at.astimezone(UTC),
                e.evidence,
            )
        ] = data
    store.archive("edges", entries)
    return {"stored": len(entries)}


@router.get("/graph")
def links():
    return store.records("edges")


def snapshot(edges, cutoff):
    groups = defaultdict(list)
    for e in edges:
        if e.get("verified") is not True or not e.get("evidence"):
            continue
        seen = stamp(e["observed_at"])
        if seen > cutoff or stamp(e.get("effective_at") or seen) > cutoff:
            continue
        groups[e["source"], e["target"], e["relationship"]].append(e)
    valid = []
    conflicts = []
    expired = 0
    for key, rows in groups.items():
        latest = max(stamp(r["observed_at"]) for r in rows)
        current = [r for r in rows if stamp(r["observed_at"]) == latest]
        if len({(r.get("direction", 0), r.get("weight", 1)) for r in current}) > 1:
            conflicts.append(key)
            continue
        r = min(current, key=lambda x: x.get("confidence", 1))
        if stamp(r.get("expires_at") or latest + timedelta(days=730)) <= cutoff:
            expired += 1
            continue
        valid.append(r)
    return valid, conflicts, expired


def propagate(seeds, edges, published, depth=3):
    """Dominant simple path per target. Never sum correlated duplicate paths."""
    active, _, _ = snapshot(edges, published)
    adj = defaultdict(list)
    for e in active:
        if e.get("dimension") != "statistical":
            adj[e["source"]].append(e)
    best = {
        s: {
            "kind": "direct",
            "path": [s],
            "fraction": 1.0,
            "confidence": 1.0,
            "direction": 0,
            "evidence": "article mention",
        }
        for s in seeds
    }
    layer = list(best)
    for step in range(depth):
        nxt = set()
        for source in sorted(layer):
            node = best[source]
            for e in adj[source]:
                k = e["target"]
                if k in node["path"]:
                    continue
                fraction = node["fraction"] * e.get("weight", 1) * (0.5 if step else 1)
                conf = node["confidence"] * e.get("confidence", 1)
                if (
                    k in best
                    and best[k]["fraction"] * best[k]["confidence"] >= fraction * conf
                ):
                    continue
                best[k] = {
                    "kind": "indirect",
                    "path": node["path"] + [k],
                    "evidence": " → ".join(
                        filter(
                            None, [node.get("evidence") if step else "", e["evidence"]]
                        )
                    ),
                    "relationship": e["relationship"],
                    "dimension": e.get("dimension", "other"),
                    "observed_at": e["observed_at"],
                    "confidence": conf,
                    "fraction": fraction,
                    "direction": (node["direction"] if step else 1)
                    * e.get("direction", 0),
                }
                nxt.add(k)
        layer = nxt
        if not layer:
            break
    return best


@router.get("/knowledge/dna/{key}")
def dna(key: str, as_of: AwareDatetime | None = None):
    cutoff = as_of or now()
    data = store.records("edges")
    valid, conflicts, expired = snapshot(data, cutoff)
    return {
        "asset": registry().get(key),
        "incoming": [r for r in valid if r["target"] == key],
        "paths": propagate([key], valid, cutoff),
        "conflicts": [k for k in conflicts if key in k[:2]],
        "expired_global": expired,
    }


class Composition(Proof):
    fund: ID
    partial: bool = False
    weights: dict[ID, Unit] = Field(min_length=1, max_length=15000)


@router.post("/holdings")
def holdings(data: Composition):
    rows = registry()
    if rows.get(data.fund, {}).get("kind") != "etf":
        raise HTTPException(422, "Register the fund as ETF first")
    index = aliases(rows)
    weights = {}
    for symbol, w in data.weights.items():
        key = normalized(symbol, index)
        if key in weights or key == data.fund:
            raise HTTPException(422, "Duplicate or recursive holding")
        weights[key] = w
    total = sum(weights.values())
    if total > 1.000001 or (not data.partial and total < 0.999999):
        raise HTTPException(422, "Check weight sum")
    row = data.model_dump(mode="json")
    row["weights"] = weights
    store.archive(
        "holdings",
        {data.fund + data.observed_at.astimezone(UTC).isoformat(): row},
    )
    return {
        "stored": len(weights),
        "coverage": total,
        "unmatched": [k for k in weights if k not in rows],
    }


def effective(row):
    return stamp(row.get("effective_at") or row["observed_at"])


def compositions(cutoff):
    rows = [
        r
        for r in store.records("holdings")
        if stamp(r["observed_at"]) <= cutoff and effective(r) <= cutoff
    ]
    return sorted(rows, key=lambda r: (effective(r), stamp(r["observed_at"])))


def common(a, b):
    return sum(min(a[k], b[k]) for k in a.keys() & b.keys())


@router.get("/overlap")
def overlap(as_of: AwareDatetime | None = None):
    by_day = {}
    for row in compositions(as_of or now()):
        day = effective(row).astimezone(UTC).date()
        if row["fund"] in {"SPY", "VWCE"}:
            by_day.setdefault(day, {})[row["fund"]] = row
    for day in sorted(by_day, reverse=True):
        pair = by_day[day]
        if len(pair) == 2:
            a, b = (pair[k]["weights"] for k in ("SPY", "VWCE"))
            return {
                "date": day,
                "overlap": common(a, b),
                "partial": any(r.get("partial") for r in pair.values()),
                "sources": [x["evidence"] for x in pair.values()],
            }
    return {"overlap": None}


def expand(weights, funds, etfs):
    """Expand only known positions. Preserve residuals, cycles and missing data."""
    names = defaultdict(float)
    via = defaultdict(list)
    sleeves = {}
    visited = set()
    gaps = defaultdict(float)
    remaining = 200_000

    def walk(key, fraction, path, sleeve, allocation):
        nonlocal remaining
        if fraction <= 0:
            return
        remaining -= 1
        if remaining < 0:
            raise HTTPException(422, "Split the portfolio into smaller baskets")
        if key not in etfs:
            sleeve[key] += fraction
            return
        if key in path:
            gaps["cycle"] += allocation * fraction
        elif len(path) >= 8:
            gaps["depth"] += allocation * fraction
        elif key not in funds:
            gaps["missing"] += allocation * fraction
        else:
            visited.add(key)
            parts = funds[key]
            gaps["partial"] += allocation * fraction * max(0, 1 - sum(parts.values()))
            for child, share in parts.items():
                walk(child, fraction * share, path + (key,), sleeve, allocation)

    for symbol, weight in weights.items():
        if not weight:
            continue
        sleeve = defaultdict(float)
        walk(symbol, 1, (), sleeve, weight)
        if symbol in funds:
            sleeves[symbol] = sleeve
        for key, fraction in sleeve.items():
            names[key] += weight * fraction
            via[key].append(symbol)
    ids = sorted(sleeves)
    if len(ids) * sum(map(len, sleeves.values())) > 5_000_000:
        raise HTTPException(422, "Reduce the number of funds for comparison")
    return {
        "coverage": min(1, sum(names.values())),
        "unresolved": {k: v for k, v in gaps.items() if v > 1e-10},
        "expanded": sorted(visited),
        "exposures": [
            {"id": s, "weight": v, "via": via[s]}
            for s, v in sorted(names.items(), key=lambda x: -x[1])
        ],
        "funds": ids,
        "matrix": [[common(sleeves[i], sleeves[j]) for j in ids] for i in ids],
    }


class Basket(Strict):
    weights: dict[ID, Unit] = Field(min_length=1, max_length=500)
    as_of: AwareDatetime | None = None


@router.post("/knowledge/lookthrough")
def lookthrough(basket: Basket):
    rows = registry()
    cutoff = basket.as_of or now()
    if (
        abs(sum(basket.weights.values()) - 1) > 1e-6
        or not basket.weights.keys() <= rows.keys()
    ):
        raise HTTPException(422, "Supply listing IDs and normalized weights")
    etfs = {k for k, v in rows.items() if v["kind"] == "etf"}
    history = compositions(cutoff)
    latest = {r["fund"]: r for r in history}
    out = expand(basket.weights, {k: r["weights"] for k, r in latest.items()}, etfs)
    latest = {k: latest[k] for k in out["expanded"]}
    out["dates"] = {k: effective(r).date() for k, r in latest.items()}
    out["partial"] = bool(out["unresolved"]) or any(r.get("partial") for r in latest.values())
    out["history"] = [
        {
            "fund": r["fund"],
            "observed": r["observed_at"],
            "effective": effective(r),
            "count": len(r["weights"]),
            "source": r["evidence"],
        }
        for r in history
        if r["fund"] in latest
    ][-100:]
    return out


class Sheet(Strict):
    format: Literal["csv", "xlsx", "json"]
    encoded: str = Field(max_length=5_600_000)
    percent: bool = False


def table(payload, fmt):
    import csv
    from io import BytesIO, StringIO

    if fmt == "csv":
        data = payload.decode("utf-8-sig")
        delimiter = ";" if ";" in data.partition("\n")[0] else ","
        yield from csv.reader(StringIO(data), delimiter=delimiter, strict=True)
    elif fmt == "json":
        entries = json.loads(payload)
        if isinstance(entries, dict):
            entries = entries.get("weights", entries)
        yield ["id", "weight"]
        if isinstance(entries, list):
            for r in entries:
                yield [r["id"], r["weight"]]
        elif isinstance(entries, dict):
            yield from entries.items()
        else:
            raise ValueError()
    else:
        from zipfile import ZipFile

        from openpyxl import load_workbook

        with ZipFile(BytesIO(payload)) as z:
            if (
                len(z.infolist()) > 120
                or sum(f.file_size for f in z.infolist()) > 16_000_000
                or any(
                    f.filename.lower().endswith(".bin")
                    and not re.fullmatch(
                        r"xl/printerSettings/printerSettings[0-9]+[.]bin", f.filename
                    )
                    for f in z.infolist()
                )
            ):
                raise ValueError()
        book = load_workbook(
            BytesIO(payload), read_only=True, data_only=False, keep_links=False
        )
        try:
            sheet = book.worksheets[0]
            if (sheet.max_column or 0) > 80 or (sheet.max_row or 0) > 15050:
                raise ValueError()
            for row in sheet.iter_rows(max_col=80, max_row=15050):
                if any(c.data_type == "f" for c in row):
                    raise ValueError()
                yield [c.value for c in row]
        finally:
            book.close()


@router.post("/knowledge/preview")
def preview(sheet: Sheet):
    import base64

    rows = registry()
    index = aliases(rows)
    try:
        payload = base64.b64decode(sheet.encoded, validate=True)
        weights = {}
        positions = None
        for n, row in enumerate(table(payload, sheet.format)):
            if n > 15050:
                raise ValueError()
            if not any(x is not None and x != "" for x in row):
                continue
            if positions is None:
                labels = [str(x).strip().lower() for x in row]
                idcol = next(
                    (
                        labels.index(x)
                        for x in ["id", "isin", "ticker", "symbol"]
                        if x in labels
                    ),
                    None,
                )
                valcol = next(
                    (
                        labels.index(x)
                        for x in ["weight", "weight (%)", "weight %", "waga"]
                        if x in labels
                    ),
                    None,
                )
                if idcol is not None and valcol is not None:
                    positions = (idcol, valcol)
                elif n > 30:
                    raise ValueError()
                continue
            key, raw = (row[i] for i in positions)
            if not isinstance(key, str) or isinstance(raw, bool):
                raise ValueError()
            code = normalized(key, index)
            text = str(raw).strip().replace(",", ".")
            val = float(text.removesuffix("%")) / (
                100 if sheet.percent or text.endswith("%") else 1
            )
            if not 0 < val <= 1 or code in weights:
                raise ValueError()
            weights[code] = val
        if not weights or len(weights) > 15000:
            raise ValueError()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "Malformed file or duplicate/invalid weights") from exc
    return {
        "weights": weights,
        "coverage": sum(weights.values()),
        "verified": False,
        "unmatched": [k for k in weights if k not in rows],
    }


def parse_nport(xml):
    from defusedxml.ElementTree import fromstring

    root = fromstring(xml)
    rows = registry()
    index = aliases(rows)
    weights = defaultdict(float)
    skipped = 0
    for security in root.findall(".//{*}invstOrSec"):
        isin = security.find("./{*}identifiers/{*}isin")
        value = float(security.findtext("./{*}pctVal") or "0") / 100
        if isin is None or not isin.get("value") or not 0 < value <= 1:
            skipped += 1
            continue
        key = normalized(isin.get("value"), index)
        weights[key] += value
    if not weights:
        raise ValueError()
    return dict(
        weights=weights,
        coverage=sum(weights.values()),
        skipped=skipped,
        report_date=root.findtext(".//{*}repPdDate"),
        fund=root.findtext(".//{*}seriesName"),
        verified=False,
        unmatched=[k for k in weights if k not in rows],
    )


@router.get("/knowledge/nport")
async def nport(
    cik: Annotated[str, Query(pattern=r"^[0-9]{1,10}$")],
    accession: Annotated[str, Query(pattern=r"^[0-9]{18}$")],
):
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession}/primary_doc.xml"
    payload = await providers.fetch(
        url, {}, headers={"User-Agent": providers.config("SEC_USER_AGENT")}, raw=True
    )
    try:
        return dict(parse_nport(payload), url=url, retrieved=now())
    except (ValueError, TypeError, SyntaxError) as exc:
        raise HTTPException(422, "Unsupported filing") from exc


class Matrix(Basket):
    name: ID
    currency: str = Field(pattern="^[A-Z]{3}$")
    source: str = Field(min_length=3, max_length=512)
    adjusted: Literal[True]
    series: dict[
        ID,
        Annotated[
            dict[str, Annotated[float, Field(gt=0, le=1e15)]],
            Field(min_length=61, max_length=5001),
        ],
    ] = Field(min_length=1, max_length=50)
    benchmark: ID | None = None
    synthetic: bool


@router.post("/knowledge/analyze")
def analyze_matrix(data: Matrix):
    from market_data import aligned_returns
    from quant import diagnostics
    from quant_lab import Sample

    rows = registry()
    index = aliases(rows)

    def resolve(label):
        if label in rows:
            return label
        return normalized(label, index)

    weights = {resolve(k): v for k, v in data.weights.items()}
    series = {resolve(k): v for k, v in data.series.items()}
    if (
        not weights.keys() <= rows.keys()
        or len(weights) != len(data.weights)
        or len(series) != len(data.series)
        or series.keys() != weights.keys()
    ):
        raise HTTPException(422, "Ensure a single series for each registered listing")
    order = list(weights)
    cutoff = min(data.as_of or now(), now())
    try:
        aligned = aligned_returns(
            {k: series[k] for k in order},
            cutoff.astimezone(UTC).date().isoformat(),
        )
        i = order.index(resolve(data.benchmark)) if data.benchmark else 0
        sample = Sample(
            weights=list(weights.values()),
            returns=aligned["returns"],
            benchmark=[r[i] for r in aligned["returns"]],
        )
        result = diagnostics(sample.weights, sample.returns, sample.benchmark)
        json.dumps(result, allow_nan=False)
    except (ValueError, TypeError, ArithmeticError) as exc:
        raise HTTPException(422, "Check dates, common observations and prices") from exc
    output = {
        "name": data.name,
        "weights": weights,
        "synthetic": data.synthetic,
        "currency": data.currency,
        "source": data.source,
        "benchmark": order[i],
        "quality": aligned["quality"],
        "start": aligned["dates"][0],
        "end": aligned["dates"][-1],
        "count": len(aligned["dates"]),
        "result": result,
        "fingerprint": digest(data.model_dump_json()),
    }
    store.archive("research_baskets", {data.name: output})
    return output


@router.get("/knowledge/baskets")
def baskets():
    return store.records("research_baskets", limit=50)


SPY_SOURCE = "https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-spy.xlsx"


def parse_spy(blob):
    """State Street workbook. Weight column expressed in percentage points."""
    import base64

    lines = table(blob, "xlsx")
    try:
        meta = [next(lines) for _ in range(5)]
        if meta[1][1] != "SPY" or meta[4][1] != "Ticker" or meta[4][4] != "Weight":
            raise ValueError()
        date_text = str(meta[2][1]).removeprefix("As of ")
        day, month, year = date_text.split("-")
        date = datetime(
            int(year),
            1
            + "jan feb mar apr may jun jul aug sep oct nov dec".split().index(
                month.lower()
            ),
            int(day),
            tzinfo=UTC,
        )
        weights = []
        for row in lines:
            if row[1] is None and row[4] is None:
                continue
            key = row[1]
            if key == "-" and row[0] == "US DOLLAR":
                key = "CASH:USD"
            if not isinstance(key, str) or not isinstance(row[4], (float, int)):
                raise ValueError()
            weights.append(dict(id=key, weight=row[4]))
        encoded = base64.b64encode(json.dumps(weights).encode()).decode()
        item = preview(Sheet(format="json", percent=True, encoded=encoded))
        return dict(
            item,
            fund="SPY",
            url=SPY_SOURCE,
            report_date=date.date(),
            effective_at=date,
            retrieved=now(),
        )
    except (ValueError, TypeError, IndexError, StopIteration, AttributeError) as exc:
        raise HTTPException(422, "Unrecognized issuer workbook") from exc


@router.get("/knowledge/spy")
async def spy():
    blob = await providers.fetch(SPY_SOURCE, {}, raw=True)
    return parse_spy(blob)

async def figi_candidates(isin):
    from transport import events, record, charge
    key = ("figi", isin)
    name = "OpenFIGI"
    if key in providers.cache:
        events[name]["hits"] = events[name].get("hits", 0) + 1
        return providers.cache[key]
    charge(name)
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.post(
                "https://api.openfigi.com/v3/mapping",
                json=[{"idType": "ID_ISIN", "idValue": isin}],
            )
            events[name]["http"] = response.status_code
            response.raise_for_status()
            payload = response.json()[0]
            rows = payload.get("data", [])
            if "error" in payload or not isinstance(rows, list) or not all(
                isinstance(row, dict) and row.get("figi") for row in rows
            ):
                raise ValueError()
    except (httpx.HTTPError, ValueError, IndexError, KeyError, TypeError, AttributeError):
        record(name, "Niepoprawna odpowiedź OpenFIGI")
        raise providers.IntegrationUnavailable("Invalid mapping") from None
    providers.cache[key] = rows[:20]
    record(name)
    return providers.cache[key]

@router.get("/knowledge/economic-mechanisms")
def economic_mechanisms():
    import economic_intelligence as econ
    rows=econ.seed()
    return dict(version=econ.LIBRARY_VERSION,items=rows,status="qualitative_reference_not_empirically_validated")
