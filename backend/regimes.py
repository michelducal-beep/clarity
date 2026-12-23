"""Current-vintage macro panels. Never used as historical point-in-time input."""

import asyncio
import csv
import hashlib
import json
import math
import os
import re
import io
import unicodedata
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
    "PAYEMS": ("thousands_persons", 75),
    "CES0500000003": ("USD_per_hour", 75),
    "CPIAUCSL": ("index", 75),
    "CPILFESL": ("index", 75),
    "PCEPI": ("index", 75),
    "GDP": ("billions_current_USD", 130),
    "GDPC1": ("billions_chained_USD", 130),
    "PCE": ("billions_current_USD", 75),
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
        if code in ("CPIAUCSL", "CPILFESL", "PCEPI", "GDP", "GDPC1", "PCE", "PAYEMS",
                    "CES0500000003", "VIXCLS", "DTWEXBGS") and n <= 0:
            raise ValueError()
        values[day] = n
    if not values:
        raise ValueError()
    return dict(sorted(values.items())[-1500:])


def requested_series(question):
    """Choose a small evidence panel matching the economic question.

    The returned observations remain provider facts; a hypothetical premise is
    never copied into this set or treated as a measured release.
    """
    text=unicodedata.normalize("NFKD",str(question).lower()).encode("ascii","ignore").decode()
    codes={"DFF","DGS10","DGS2","UNRATE","CPIAUCSL"}
    if re.search(r"inflac|inflation|pce|cpi|cen\w*|price",text):
        codes.update({"CPILFESL","PCEPI","T10YIE"})
    if re.search(r"bezrob|unemploy|zatrudn|employment|payroll|prace|rynek pracy|wage|plac\w*|wynagrodzen",text):
        codes.update({"PAYEMS","CES0500000003","ICSA"})
    if re.search(r"treasury|rentownosc|yield|obligacj|krzyw\w* dochodow|real rate|real yield",text):
        codes.update({"DGS3MO","DGS30","T10YIE","DFII10"})
    if re.search(r"gdp|pkb|wzrost gospod|growth|consum|konsumpcj|activity|aktywnosc|produkc",text):
        codes.update({"GDP","GDPC1","PCE","INDPRO"})
    if re.search(r"credit|kredyt|spread|financial condition|warunk\w* finans|volatil|zmiennos",text):
        codes.update({"BAMLH0A0HYM2","NFCI","VIXCLS"})
    return sorted(codes & set(SERIES))


def changes(code, values):
    """Compact, dated changes over comparable windows; no interpolation."""
    if not values:
        return {}
    try:
        end=date.fromisoformat(max(values))
        latest_value=values[str(end)]
    except (ValueError,TypeError,KeyError):
        return {}
    result={}
    for label,days,tolerance in (("3m",90,45),("1y",365,120)):
        target=end-timedelta(days=days)
        candidates=[(date.fromisoformat(day),value) for day,value in values.items()
                    if target-timedelta(days=tolerance)<=date.fromisoformat(day)<=target]
        if not candidates:
            continue
        prior_day,prior_value=max(candidates)
        result[label]=dict(previous_date=prior_day.isoformat(),observed=end.isoformat(),
                           previous_value=prior_value,value=latest_value,
                           change=latest_value-prior_value,unit=SERIES[code][0],
                           relative_change=latest_value/prior_value-1 if prior_value else None)
    return result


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


def regime_diagnostics(rows):
    """Transparent current-vintage indicator rules, not a recession forecast.

    The rules are descriptive thresholds and require multiple relevant series.
    Do not substitute stale observations, interpolate months, or infer consensus.
    """
    def change(code, days, tolerance, relative=False):
        row=rows.get(code,{})
        if row.get("status")!="success":
            return None
        try:
            last=date.fromisoformat(row["observed"])
            target=last-timedelta(days=days)
            candidates=[(date.fromisoformat(d),v) for d,v in row["values"].items()
                        if target-timedelta(days=tolerance)<=date.fromisoformat(d)<=target]
            if not candidates:
                return None
            previous,value=max(candidates)
            current=row["value"]
            if not (math.isfinite(current) and math.isfinite(value)) or relative and value<=0:
                return None
            return dict(series=code,from_date=str(previous),to_date=str(last),value=current/value-1 if relative else current-value,
                        unit="fraction" if relative else "percentage_points",source="FRED")
        except (ValueError,TypeError,KeyError):
            return None
    signals={}
    conflicts=[]
    inputs={}
    def paired(name, a,b, thresholds, directions, alternatives):
        inputs[name]=[x for x in (a,b) if x]
        if a is None or b is None:
            signals[name]="insufficient_evidence"
            return
        av,bv=a["value"]*directions[0],b["value"]*directions[1]
        left,right=thresholds
        if av>=left and bv>=right:
            signals[name]=alternatives[0]
        elif av<=-left and bv<=-right:
            signals[name]=alternatives[1]
        else:
            signals[name]="mixed_conditions"
            if av*bv<0:
                conflicts.append(name)
    paired("rates",change("DFF",90,7),change("DGS2",90,7),(.25,.25),(1,1),
           ("rising_rate_environment","falling_rate_environment"))
    # Higher industrial output and lower unemployment are mutually supporting
    # growth signals. One alone does not classify an economy-wide regime.
    paired("activity",change("INDPRO",180,35,True),change("UNRATE",180,35),(.01,.2),(1,-1),
           ("economic_acceleration","economic_slowdown"))
    cpi=rows.get("CPIAUCSL",{})
    inflation=None
    if cpi.get("status")=="success":
        try:
            last=date.fromisoformat(cpi["observed"])
            def month_back(n):
                y,m=divmod(last.year*12+last.month-1-n,12)
                return str(date(y,m+1,1))
            values=cpi["values"]
            if all(values.get(month_back(n),0)>0 for n in (0,6,12,18)):
                now=values[month_back(0)]/values[month_back(12)]-1
                before=values[month_back(6)]/values[month_back(18)]-1
                inflation=dict(series="CPIAUCSL",from_date=month_back(6),to_date=month_back(0),
                               value=(now-before)*100,unit="percentage_points",source="FRED",
                               basis="change in 12-month CPI inflation over six months")
        except (ValueError,TypeError,KeyError):
            pass
    paired("inflation",inflation,change("T10YIE",180,7),(.3,.15),(1,1),
           ("accelerating_inflation","disinflation"))
    return dict(method="current_vintage_multisignal_v1",states=signals,indicators=inputs,
                contradictory=conflicts,thresholds={"rates_pp":[.25,.25],"activity":[.01,.2],"inflation_pp":[.3,.15]},
                limitations=["descriptive rules; thresholds not independently calibrated", "breakeven inflation is an expectations proxy",
                             "latest revised vintage, not historical point-in-time", "no recession probability or market direction inferred"])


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
    diagnostic = regime_diagnostics(rows)
    changes_by_series={code:changes(code,row.get("values")) for code,row in rows.items()}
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
        changes=changes_by_series,
        regime=diagnostic,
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
