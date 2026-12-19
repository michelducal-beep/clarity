"""Current-vintage macro panels. Never used as historical point-in-time input."""

import asyncio
import csv
import hashlib
import json
import math
import os
import re
import io
from datetime import datetime, UTC, date, timedelta
import providers
import store

SERIES = {
    "DFF": ("percent", 7),
    "DGS10": ("percent", 10),
    "DGS2": ("percent", 10),
    "DGS3MO": ("percent", 10),
    "DGS5": ("percent", 10),
    "DGS30": ("percent", 10),
    "T10YIE": ("percent", 10),
    "DFII10": ("percent", 10),
    "BAMLH0A0HYM2": ("percent", 10),
    "INDPRO": ("index", 75),
    "ICSA": ("claims", 18),
    "UNRATE": ("percent", 75),
    "CPIAUCSL": ("index", 75),
    "NFCI": ("index", 25),
    "VIXCLS": ("index", 10),
    "DTWEXBGS": ("index", 15),
}


def parse(code, content, today):
    rows = csv.reader(content.decode("utf-8-sig").splitlines())
    header = next(rows, None)
    if (
        not header
        or len(header) != 2
        or header[1] != code
        or header[0].lower() not in ("observation_date", "date")
    ):
        raise ValueError()
    values = {}
    for day, value in rows:
        stamp = date.fromisoformat(day)
        if value in ("", ".") or stamp > today:
            continue
        n = float(value)
        if not math.isfinite(n) or abs(n) > 1e6 or day in values:
            raise ValueError()
        if code in ("CPIAUCSL", "VIXCLS", "DTWEXBGS") and n <= 0:
            raise ValueError()
        values[day] = n
    if not values:
        raise ValueError()
    return dict(sorted(values.items())[-1500:])


def latest(code, row, fallback=False):
    if not row:
        return dict(status="missing", series=code, source="FRED")
    d = max(row["values"])
    age = (datetime.now(UTC).date() - date.fromisoformat(d)).days
    return dict(
        row,
        observed=d,
        value=row["values"][d],
        status="stale"
        if fallback or row.get("failed") or age > SERIES[code][1]
        else "success",
    )


async def fetch_series(code, today):
    """Two documented official FRED access modes. The key is opt-in only,
    never guessed and never forwarded outside the official API origin."""
    if code not in SERIES:
        raise ValueError("Unsupported macro series")
    key=os.getenv("FRED_API_KEY")
    if key:
        if not re.fullmatch(r"[a-z0-9]{32}", key):
            raise providers.IntegrationUnavailable("Invalid FRED API key format")
        payload=await providers.fetch("https://api.stlouisfed.org/fred/series/observations",{
            "api_key":key,"series_id":code,"file_type":"json","sort_order":"desc","limit":1700,
            "observation_end":str(today),"realtime_start":str(today),"realtime_end":str(today)})
        if not isinstance(payload,dict) or not isinstance(payload.get("observations"),list) or not 1<=len(payload["observations"])<=1700:
            raise ValueError("Malformed FRED observations")
        # Validate vintage bounds as well as numeric observation dates.
        buffer=io.StringIO()
        writer=csv.writer(buffer)
        writer.writerow(["observation_date",code])
        for row in payload["observations"]:
            if (not isinstance(row,dict) or not all(k in row for k in ("date","value","realtime_start","realtime_end"))
                or date.fromisoformat(row["realtime_start"])>today or date.fromisoformat(row["realtime_end"])<today):
                raise ValueError("Invalid FRED vintage")
            writer.writerow([row["date"],row["value"]])
        raw=buffer.getvalue().encode()
        return parse(code,raw,today),hashlib.sha256(raw).hexdigest(),"official_json_api"
    raw=await providers.fetch("https://fred.stlouisfed.org/graph/fredgraph.csv",{"id":code},raw=True)
    return parse(code,raw,today),hashlib.sha256(raw).hexdigest(),"public_csv"


async def update(code):
    prior = store.get_record("macro_v1", code)
    now = datetime.now(UTC)
    if (
        prior
        and not prior.get("failed")
        and (now - datetime.fromisoformat(prior["available_at"])).total_seconds() < 3600
    ):
        return
    try:
        values, input_id, transport = await fetch_series(code, now.date())
        if prior and (
            max(values) < max(prior["values"])
            or len(values) < 0.8 * len(prior["values"])
        ):
            raise ValueError()
        row = dict(
            series=code,
            unit=SERIES[code][0],
            values=values,
            source="FRED",
            available_at=datetime.now(UTC).isoformat(),
            input_id=input_id,
            transport=transport,
            method="latest-vintage-v1",
            sample=len(values),
        )
    except (
        providers.IntegrationUnavailable,
        ValueError,
        TypeError,
        AttributeError,
        csv.Error,
        OverflowError,
    ) as exc:
        # Keep a source attempt even when no successful vintage exists.
        detail=str(exc).lower()
        reason="access_denied" if "403" in detail or "401" in detail else "rate_limited" if "429" in detail or "limit" in detail else "provider_unavailable_or_invalid"
        store.archive("macro_source_status_v1",{code:dict(series=code,status=reason,checked=now.isoformat())})
        if not prior:
            return
        row = dict(prior, failed=True)
    else:
        store.archive("macro_source_status_v1",{code:dict(series=code,status="success",checked=now.isoformat())})
    store.archive("macro_v1", {code: row})


def panel(include_history=False):
    rows = {code: latest(code, store.get_record("macro_v1", code)) for code in SERIES}
    curve = yoy = None
    a, b = rows["DGS10"], rows["DGS2"]
    if a["status"] == b["status"] == "success" and a["observed"] == b["observed"]:
        curve = a["value"] - b["value"]
    cpi = rows["CPIAUCSL"]
    if cpi["status"] == "success":
        stamp = date.fromisoformat(cpi["observed"])
        prev = cpi["values"].get(str(date(stamp.year - 1, stamp.month, 1)))
        if prev:
            yoy = cpi["value"] / prev - 1
    if not include_history:
        for item in rows.values():
            item.pop("values", None)
    ok = sum(r["status"] == "success" for r in rows.values())
    return dict(
        status="success"
        if ok == len(rows)
        else "partial"
        if ok
        else "insufficient_evidence",
        series=rows,
        curve_10y_2y_pp=curve,
        cpi_yoy_fraction=yoy,
        vintage="latest_only",
        coverage=ok / len(rows),
        as_of=datetime.now(UTC).isoformat(),
    )


async def refresh():
    for code in SERIES:
        await update(code)
    return panel()


def save_features(report):
    if not report.get("metrics"):
        return
    snapshot = {
        key: report[key]
        for key in (
            "status",
            "as_of",
            "computed_at",
            "observations",
            "sources",
            "quality",
            "assets",
            "weights",
            "individual",
            "methodology",
        )
    }
    snapshot["regime"] = report["metrics"]["regime"]["latest"]
    snapshot["risk"] = {
        k: report["metrics"][k]
        for k in (
            "volatility",
            "capital_hhi",
            "stress_score",
            "sentiment_proxy",
            "diversification_score",
            "exposures",
        )
    }
    key = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
    store.archive("financial_snapshot_v1", {key: dict(snapshot, id=key)})
