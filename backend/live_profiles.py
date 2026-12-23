"""Reviewed-universe issuer facts and coin profiles; no imputed fundamentals."""

import asyncio
import math
import re
from datetime import datetime, date, timedelta, timezone

import httpx

import providers
import store

UTC = timezone.utc
ANNUAL = {
    "revenue": (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ),
    "net_income": ("NetIncomeLoss",),
    "gross_profit": ("GrossProfit",),
    "operating_income": ("OperatingIncomeLoss",),
    "operating_cash_flow": ("NetCashProvidedByUsedInOperatingActivities",),
    "capex": ("PaymentsToAcquirePropertyPlantAndEquipment",),
    "productive_asset_purchases": ("PaymentsToAcquireProductiveAssets",),
    "depreciation_amortization": ("DepreciationDepletionAndAmortization",),
    "interest_expense": ("InterestExpense",),
    "eps_diluted": ("EarningsPerShareDiluted",),
    "weighted_average_diluted_shares": ("WeightedAverageNumberOfDilutedSharesOutstanding",),
    "dividend_per_share": ("CommonStockDividendsPerShareDeclared",),
}
BALANCE = {
    "assets": ("Assets",),
    "liabilities": ("Liabilities",),
    "equity": ("StockholdersEquity",),
    "long_term_debt": ("LongTermDebtNoncurrent",),
    "current_assets": ("AssetsCurrent",),
    "current_liabilities": ("LiabilitiesCurrent",),
    "current_debt": ("LongTermDebtCurrent",),
    "shares_outstanding": ("CommonStockSharesOutstanding",),
    "cash": ("CashAndCashEquivalentsAtCarryingValue",),
}
UNITS = {"eps_diluted":"USD/shares","dividend_per_share":"USD/shares","weighted_average_diluted_shares":"shares","shares_outstanding":"shares"}
COIN = {
    "price": "current_price",
    "market_cap": "market_cap",
    "volume_24h": "total_volume",
    "fully_diluted_valuation": "fully_diluted_valuation",
}
SUPPLIES = ("circulating_supply", "max_supply", "total_supply")


def number(x):
    return type(x) in (float, int) and abs(x) <= 1e30 and math.isfinite(x)


def metric(value, unit, quality, **details):
    return dict(value=value, unit=unit, quality=quality, **details)


def ratio(metrics, key, a, b):
    if b > 0 and math.isfinite(a / b):
        metrics[key] = metric(a / b, "fraction", "derived")


def sec_history(doc, cik, as_of):
    """Use only dated USD annual disclosures already available by the cutoff.

    Treat filing dates as available at the start of the *following* UTC day.
    Restatements replace earlier disclosures only after their own filing dates.
    """
    if str(doc["cik"]).zfill(10) != cik:
        raise ValueError("Issuer mismatch")
    gaap = doc["facts"]["us-gaap"]
    by_period = {}
    for key, tags in (ANNUAL | BALANCE).items():
        for priority, tag in enumerate(tags):
            for row in gaap.get(tag, {}).get("units", {}).get(UNITS.get(key,"USD"), []):
                if row.get("form") not in ("10-K", "10-K/A") or row.get("fp") != "FY":
                    continue
                try:
                    end = date.fromisoformat(row["end"])
                    filed = date.fromisoformat(row["filed"])
                    if not end <= filed < as_of.astimezone(UTC).date():
                        continue
                    if key in ANNUAL:
                        start = date.fromisoformat(row["start"])
                        if not 350 <= (end - start).days <= 378:
                            continue
                    elif row.get("start"):
                        continue
                except (KeyError, ValueError, TypeError):
                    continue
                value = row.get("val")
                if not number(value) or (key in {"capex","productive_asset_purchases","depreciation_amortization","interest_expense","dividend_per_share","weighted_average_diluted_shares","shares_outstanding","current_assets","current_liabilities","current_debt","long_term_debt","cash"} and value < 0):
                    continue
                rank = (filed, -priority)
                bucket = by_period.setdefault(end, {})
                if key in bucket and bucket[key][0] > rank:
                    continue
                item = metric(
                    value,
                    UNITS.get(key,"USD"),
                    "reported",
                    tag=tag,
                    filed=str(filed),
                    accession=row.get("accn"),
                    start=row.get("start"),
                )
                if key in bucket and bucket[key][0] == rank:
                    prior = bucket[key][1]
                    if (
                        not prior
                        or prior["value"] != value
                        or prior["start"] != item["start"]
                    ):
                        item = None  # unresolved conflict within reporting date
                bucket[key] = rank, item
    history = []
    for end, bucket in sorted(by_period.items()):
        m = {key: pair[1] for key, pair in bucket.items() if pair[1]}
        if not m:
            continue
        available = max(date.fromisoformat(i["filed"]) for i in m.values()) + timedelta(
            days=1
        )
        if "revenue" in m:
            rev = m["revenue"]
            for field, name in (
                ("net_income", "net_margin"),
                ("gross_profit", "gross_margin"),
                ("operating_income", "operating_margin"),
            ):
                if field in m and m[field]["start"] == rev["start"]:
                    ratio(m, name, m[field]["value"], rev["value"])
            if (
                history
                and 350 <= (end - date.fromisoformat(history[-1]["end"])).days <= 378
            ):
                old = history[-1]["metrics"].get("revenue")
                if old and old["tag"] == rev["tag"] and old["value"] > 0:
                    ratio(m, "revenue_yoy", rev["value"] - old["value"], old["value"])
                    available = max(
                        available, date.fromisoformat(old["filed"]) + timedelta(days=1)
                    )
        if "current_assets" in m and "current_liabilities" in m and m["current_liabilities"]["value"]>0:
            m["current_ratio"]=metric(m["current_assets"]["value"]/m["current_liabilities"]["value"],"ratio","derived",
                                      basis="reported current assets / reported current liabilities at fiscal year end")
        if "current_debt" in m and "long_term_debt" in m:
            m["reported_long_term_debt_total"]=metric(m["current_debt"]["value"]+m["long_term_debt"]["value"],"USD","derived",
                                                     basis="current and noncurrent portions of reported long-term debt; excludes other debt")
        if (
            "operating_cash_flow" in m
            and "capex" in m
            and m["operating_cash_flow"]["start"] == m["capex"]["start"]
        ):
            m["free_cash_flow"] = metric(
                m["operating_cash_flow"]["value"] - m["capex"]["value"],
                "USD",
                "derived",
            )
        operating = m.get("operating_cash_flow")
        purchases = m.get("productive_asset_purchases")
        if operating and purchases and operating["start"] == purchases["start"] and operating["accession"] and operating["accession"] == purchases["accession"]:
            m["cash_flow_after_productive_assets"] = metric(
                operating["value"] - purchases["value"], "USD", "derived",
                basis="Operating cash flow less reported purchases of productive assets, same annual period and filing",
                filed=operating["filed"], accession=operating["accession"], start=operating["start"],
            )
        if "operating_income" in m and "depreciation_amortization" in m:
            op,da=m["operating_income"],m["depreciation_amortization"]
            if op["start"]==da["start"]:
                m["ebitda_proxy"]=metric(op["value"]+da["value"],"USD","derived",
                    basis="operating income plus reported D&A, not adjusted or separately reported EBITDA")
        if "operating_income" in m and "interest_expense" in m:
            op,interest=m["operating_income"],m["interest_expense"]
            if op["start"]==interest["start"] and interest["value"]>0:
                m["interest_coverage"]=metric(op["value"]/interest["value"],"ratio","derived",
                    basis="operating income / reported interest expense, same annual period")
        if ("net_income" in m and history and 350 <= (end-date.fromisoformat(history[-1]["end"])).days<=378
                and 0 < (date.fromisoformat(m["net_income"]["start"])-date.fromisoformat(history[-1]["end"])).days<=7):
            prior=history[-1]["metrics"]
            for field,key in (("assets","roa"),("equity","roe")):
                if field in m and field in prior and min(m[field]["value"],prior[field]["value"])>0:
                    mean=(m[field]["value"]+prior[field]["value"])/2
                    m[key]=metric(m["net_income"]["value"]/mean,"fraction","derived",
                        basis="annual net income / mean beginning and ending reported balance")
                    available=max(available,date.fromisoformat(prior[field]["filed"])+timedelta(days=1))
        history.append(
            dict(end=str(end), available_at=f"{available}T00:00:00+00:00", metrics=m)
        )
    return history[-10:]



# Additive flows only. Diluted EPS and shares are intentionally excluded: a
# quarterly sum cannot establish a consistent split-adjusted denominator.
_TTM_FIELDS=("revenue","net_income","gross_profit","operating_income","operating_cash_flow","capex")


def _discrete_candidates(doc,cik,as_of):
    """Common directly reported quarterly rows, validated before aggregation."""
    if str(doc["cik"]).zfill(10)!=cik:
        raise ValueError("Issuer mismatch")
    gaap=doc["facts"]["us-gaap"]
    cutoff=as_of.astimezone(UTC).date()
    candidates={}
    latest=None
    for field in _TTM_FIELDS:
        options=[]
        for tag in ANNUAL[field]:
            periods={}
            for row in gaap.get(tag,{}).get("units",{}).get("USD",[]):
                if row.get("form") not in {"10-Q","10-Q/A","10-K","10-K/A"}:
                    continue
                try:
                    start,end,filed=(date.fromisoformat(row[k]) for k in ("start","end","filed"))
                    if not end<=filed<cutoff or not 70<=(end-start).days<=105:
                        continue
                    value=row["val"];accn=row["accn"]
                    if not number(value) or field=="capex" and value<0 or not re.fullmatch(r"\d{10}-\d{2}-\d{6}",accn): continue
                except (KeyError,ValueError,TypeError): continue
                latest=max(latest,end) if latest else end
                key=(start,end); item=dict(start=str(start),end=str(end),filed=str(filed),accession=accn,tag=tag,unit="USD",value=value)
                prior=periods.get(key)
                if prior is None or filed>prior[0]: periods[key]=(filed,item)
                elif filed==prior[0] and (prior[1] is None or prior[1]["value"]!=value): periods[key]=(filed,None)
            if periods:
                options.append((tag,periods))
        candidates[field]=options
    return candidates,latest


def sec_quarterly(doc,cik,as_of):
    candidates,_=_discrete_candidates(doc,cik,as_of)
    periods={}
    for field,options in candidates.items():
        seen=set()
        for tag,rows in options:
            for (start,end),(_,item) in rows.items():
                if item is None or (start,end) in seen:continue
                seen.add((start,end))
                periods.setdefault((start,end),{})[field]=dict(item,quality="reported")
    result=[]
    for (start,end),metrics in sorted(periods.items(),key=lambda x:x[0][1]):
        available=max(date.fromisoformat(v["filed"]) for v in metrics.values())+timedelta(days=1)
        result.append(dict(start=str(start),end=str(end),available_at=available.isoformat(),metrics=metrics,period_type="quarter"))
    return result[-8:]


def sec_discrete_ttm(doc,cik,as_of):
    """Four contiguous directly reported quarters; no overlapping/YTD or EPS."""
    candidates,latest=_discrete_candidates(doc,cik,as_of)
    metrics={}
    if latest:
        for field,options in candidates.items():
            for tag,periods in options:
                end=latest;quarters=[]
                for _ in range(4):
                    ending=[(key,item) for key,(_,item) in periods.items() if key[1]==end]
                    if len(ending)!=1 or ending[0][1] is None: break
                    key,item=ending[0];quarters.append(item);end=key[0]-timedelta(days=1)
                if len(quarters)!=4: continue
                quarters.reverse()
                first=date.fromisoformat(quarters[0]["start"])
                if not 350<=(latest-first).days<=378: continue
                value=sum(q["value"] for q in quarters)
                if not number(value): continue
                metrics[field]=dict(value=value,unit="USD",quality="derived",tag=tag,start=str(first),end=str(latest),
                                    available_at=(max(date.fromisoformat(q["filed"]) for q in quarters)+timedelta(days=1)).isoformat(),quarters=quarters)
                break
    return dict(status="partial" if metrics else "insufficient_evidence",method="four_contiguous_discrete_quarters_v1",observed_at=str(latest) if latest else None,
                metrics=metrics,missing=sorted(set(_TTM_FIELDS)-set(metrics)),
                limitations=["Direct discrete USD quarters only; no inferred Q4, EPS, split continuity or TTM P/E.","Quarter-specific filing revisions are selected by availability; accounting comparability beyond identical tags/units is not independently verified."])

def coin_metrics(doc, key, ticker, now):
    if doc["id"] != key or doc["symbol"].upper() != ticker.upper():
        raise ValueError("Asset mismatch")
    market = doc["market_data"]
    when = datetime.fromisoformat(market.get("last_updated") or doc["last_updated"])
    if when.tzinfo is None or when > now:
        raise ValueError("Invalid source timestamp")
    m = {}
    for name, field in COIN.items():
        value = (market.get(field) or {}).get("usd")
        if number(value) and (value > 0 or name == "volume_24h" and value == 0):
            m[name] = metric(
                value, "USD", "provider_estimate" if name != "price" else "reported"
            )
    for field in SUPPLIES:
        value = market.get(field)
        if number(value) and value > 0:
            m[field] = metric(value, ticker, "provider_estimate")
    supplies = [
        m[name]["value"]
        for name in ("circulating_supply", "total_supply", "max_supply")
        if name in m
    ]
    if supplies != sorted(supplies):
        raise ValueError("Inconsistent supply")
    if "volume_24h" in m and "market_cap" in m:
        ratio(m, "turnover_24h", m["volume_24h"]["value"], m["market_cap"]["value"])
    if "circulating_supply" in m and "max_supply" in m:
        ratio(
            m,
            "circulating_fraction",
            m["circulating_supply"]["value"],
            m["max_supply"]["value"],
        )
    return m, when.astimezone(UTC)


async def profile(asset: dict):
    identifier = asset["id"]
    mapping = asset.get("providers") or {}
    crypto = asset.get("kind") == "crypto"
    key = str(mapping.get("coingecko" if crypto else "sec") or "")
    source = "CoinGecko" if crypto else "SEC companyfacts"
    method = "coin_market_v1" if crypto else "us_gaap_annual_usd_v2"
    base = dict(
        asset_id=identifier,
        source=source,
        method=method,
        provider_id=key,
        metrics={},
        history=[],
        observed_at=None,
        available_at=None,
        retrieved_at=None,
        registry={
            k: asset.get(k)
            for k in (
                "ticker",
                "name",
                "exchange",
                "kind",
                "sector",
                "industry",
                "country",
                "source",
                "updated",
            )
        },
    )
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,99}" if crypto else r"[0-9]{1,10}", key):
        return dict(base, status="insufficient_evidence", missing=["provider_id"])
    if not crypto and asset.get("kind") not in ("equity", "unknown"):
        return dict(base, status="insufficient_evidence", missing=["unsupported_class"])

    previous = await asyncio.to_thread(store.get_record, "live_profiles", identifier)
    if previous and (
        previous.get("provider_id") != key
        or previous.get("method") != method
        or previous["registry"]["ticker"] != asset["ticker"]
    ):
        previous = None
    try:
        if crypto:
            url = "https://api.coingecko.com/api/v3/coins/" + key
            params = {
                name: "false"
                for name in (
                    "localization",
                    "tickers",
                    "community_data",
                    "developer_data",
                    "sparkline",
                )
            }
            headers = {"x-cg-demo-api-key": providers.config("COINGECKO_API_KEY")}
        else:
            url = (
                "https://data.sec.gov/api/xbrl/companyfacts/CIK"
                + key.zfill(10)
                + ".json"
            )
            params = {}
            headers = {"User-Agent": providers.config("SEC_USER_AGENT")}
        doc = await providers.fetch(url, params, headers)
        now = datetime.now(UTC)
        if crypto:
            ttm=None
            quarterly=[]
            metrics, observed = coin_metrics(doc, key, asset["ticker"], now)
            history = []
            available = now.isoformat()
            stale = now - observed > timedelta(hours=1)
            expected = set(COIN) | set(SUPPLIES)
            end = observed.isoformat()
        else:
            history = await asyncio.to_thread(sec_history, doc, key.zfill(10), now)
            ttm = await asyncio.to_thread(sec_discrete_ttm, doc, key.zfill(10), now)
            quarterly = await asyncio.to_thread(sec_quarterly, doc, key.zfill(10), now)
            if not history:
                raise ValueError("Missing supported annual filings")
            latest = history[-1]
            metrics = latest["metrics"]
            available, end = latest["available_at"], latest["end"]
            stale = (now.date() - date.fromisoformat(end)).days > 550
            expected = set(ANNUAL) | (set(BALANCE)-{"current_assets","current_liabilities","current_debt","shares_outstanding"})
        if not metrics:
            raise ValueError("Missing measurements")
    except (
        providers.IntegrationUnavailable,
        httpx.HTTPError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OverflowError,
    ) as exc:
        status = "insufficient_evidence"
        if isinstance(exc, (providers.IntegrationUnavailable, httpx.HTTPError)):
            status = (
                "rate_limited"
                if "429" in str(exc) or "Local provider limit" in str(exc)
                else "provider_unavailable"
            )
        if previous:
            return dict(previous, status="stale", refresh_status=status)
        return dict(base, status=status, missing=["validated_response"])
    missing = sorted(expected - set(metrics))
    result = dict(
        base,
        status="stale" if stale else "partial" if missing else "success",
        observed_at=end,
        available_at=available,
        retrieved_at=now.isoformat(),
        metrics=metrics,
        history=history,
        ttm=ttm,
        quarterly=quarterly,
        missing=missing,
    )
    if previous:
        if previous["observed_at"] > end:
            return dict(previous, status="stale", refresh_status="out_of_order")
        # Cache hits must not advance first availability or churn DB revisions.
        if all(
            previous.get(field) == result[field]
            for field in ("observed_at", "metrics", "history", "registry", "status", "ttm", "quarterly")
        ):
            return previous
        if crypto and previous["observed_at"] == end and previous["metrics"] == metrics:
            result["available_at"] = previous["available_at"]
    await asyncio.to_thread(store.archive, "live_profiles", {identifier: result})
    return result


def price_to_reported_earnings(profile, quote):
    """Indicative price / latest annual reported diluted EPS.
    Not a TTM/forward multiple; share-basis continuity cannot be established
    without a verified corporate-action series. Never impute earnings.
    """
    eps=(profile.get("metrics") or {}).get("eps_diluted") or {}
    price=quote.get("price_usd")
    value=eps.get("value")
    if (profile.get("method")!="us_gaap_annual_usd_v2" or profile.get("status") not in ("success","partial")
        or quote.get("status")!="success" or not number(price) or price<=0
        or not number(value) or value<=0 or eps.get("unit")!="USD/shares" or eps.get("quality")!="reported"):
        return {"status":"insufficient_evidence","reason":"positive_reported_annual_eps_and_verified_quote_required"}
    try:
        observed=datetime.fromisoformat(quote["observed_at"])
        period=date.fromisoformat(profile["observed_at"])
        filed=date.fromisoformat(eps["filed"])
        if not observed.tzinfo or not period<=filed<=observed.date() or not (0<=(observed.date()-period).days<=550):
            raise ValueError()
    except (ValueError,TypeError,KeyError):
        return {"status":"insufficient_evidence","reason":"unmatched_reporting_or_quote_date"}
    return dict(status="conditional",metric="price_to_reported_annual_diluted_eps",value=price/value,unit="ratio",
                quote_price_usd=price,quote_date=observed.isoformat(),quote_source=quote.get("source"),
                annual_eps_usd=value,annual_period=period.isoformat(),filing_date=filed.isoformat(),
                filing_source=profile.get("source"),limitations="Indicative only; assumes unchanged per-share basis since filing; split continuity not verified; not TTM or forward P/E. No independent peer, historical valuation or consensus.")
