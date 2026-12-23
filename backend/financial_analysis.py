"""Conservative period-matched analytical packets for the AI tool layer."""
from datetime import date, datetime, timezone
from statistics import median
import math

UTC=timezone.utc

def finite(value):
    return type(value) in (float,int) and math.isfinite(value)

def valid_metric(metrics,key,unit,positive=False):
    row=metrics.get(key) or {}
    val=row.get("value")
    if row.get("unit")!=unit or row.get("quality") not in {"reported","derived"} or not finite(val) or positive and val<=0:
        return None
    return val


async def sec_industry(asset):
    """SEC classification for an already resolved issuer, used only in peer comparisons."""
    import re

    import providers

    cik = str((asset.get("providers") or {}).get("sec") or "")
    if not re.fullmatch(r"\d{1,10}", cik):
        return {}
    try:
        data = await providers.fetch(f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json", {},
                                     {"User-Agent": providers.config("SEC_USER_AGENT")})
        sic = str(data["sic"])
        description = data["sicDescription"]
        if int(data["cik"]) != int(cik) or asset["ticker"] not in data["tickers"] or not re.fullmatch(r"\d{4}", sic):
            return {}
        if not isinstance(description, str) or not description.strip():
            return {}
        return dict(sector=f"SEC SIC {sic}", industry=description.strip(), industry_source="SEC submissions")
    except (providers.IntegrationUnavailable, KeyError, TypeError, ValueError):
        return {}


def industrial_metrics_supported(registry):
    sector = (registry.get("sector") or "").strip().casefold()
    industry = (registry.get("industry") or "").strip().casefold()
    return (registry.get("kind") == "equity" and sector not in {"", "unknown", "other", "n/a"} and
            not any(x in (sector+" "+industry) for x in
                    ("financial", "bank", "insuran", "finans", "ubezpiec", "reit", "real estate investment trust")))


def valuation(profile,quote):
    """Only explicit current equity quote and reported period. No split-safe share
    basis = no current market cap, EV or multiples from filed share counts."""
    missing=[]
    metrics=profile.get("metrics") or {}
    if profile.get("method")!="us_gaap_annual_usd_v2" or profile.get("status") not in {"partial","success"}:
        return dict(status="insufficient_evidence",missing=["verified_equity_financials"])
    if quote.get("status")!="success" or not finite(quote.get("price_usd")) or quote["price_usd"]<=0:
        missing.append("current_quote")
    try:
        if quote.get("status")=="success":
            qdate=datetime.fromisoformat(quote["observed_at"])
            if qdate.tzinfo is None or not date.fromisoformat(profile["available_at"][:10])<=qdate.date():missing.append("aligned_quote_and_filing")
    except (ValueError,TypeError,KeyError):missing.append("aligned_quote_and_filing")
    # Ratios from same annual period only, no market capitalisation estimate.
    ratios={}
    def derived(key,a,b,unit_a="USD",unit_b="USD",unit="ratio"):
        n=valid_metric(metrics,a,unit_a);d=valid_metric(metrics,b,unit_b,positive=True)
        if key in {"cash_conversion", "fcf_margin", "capex_to_revenue"}:
            start = (metrics.get("capex" if key=="capex_to_revenue" else "operating_cash_flow") or {}).get("start")
            if not start or start != (metrics.get(b) or {}).get("start"):
                missing.append(key)
                return
        if n is not None and d is not None and finite(n/d):
            ratios[key]=dict(value=n/d,unit=unit,quality="derived",numerator=a,denominator=b,period_end=profile.get("observed_at"))
        else:missing.append(key)
    if not industrial_metrics_supported(profile.get("registry") or {}):
        return dict(status="insufficient_evidence", ratios={}, missing=["eligible_nonfinancial_industry"],
                    reason="sector_specific_analysis_required")
    derived("cash_conversion","operating_cash_flow","net_income")
    derived("fcf_margin","free_cash_flow","revenue",unit="fraction")
    derived("capex_to_revenue","capex","revenue",unit="fraction")
    derived("long_term_debt_to_equity","reported_long_term_debt_total","equity")
    derived("long_term_debt_to_ebitda_proxy","reported_long_term_debt_total","ebitda_proxy")
    missing.extend(["verified_current_shares_and_split_basis","split_safe_pe","current_market_cap","enterprise_value","forward_consensus","historical_point_in_time_multiples"])
    return dict(status="partial",method="annual_accounting_ratios_v1",asset_id=profile.get("asset_id"),source=profile.get("source"),
                period_end=profile.get("observed_at"),available_at=profile.get("available_at"),ratios=ratios,missing=sorted(set(missing)),
                limitations=["Long-term debt proxy excludes other liabilities; not EV or net debt.","No current market capitalization or valuation multiples without verified current share basis."])


def compare(profiles, *, peer_basis="user_selected"):
    """Compare a bounded set of peers supplied by the caller.
    Only same industry, compatible latest annual USD metrics and nearby period ends."""
    if len(profiles)<2:
        return dict(status="insufficient_evidence",reason="at_least_two_requested_equities_required")
    rows=[];missing={}
    names=list(profiles)
    anchor=profiles[names[0]]
    registry=anchor.get("registry") or {}
    industry=registry.get("industry")
    sector=registry.get("sector")
    if not industry or not sector or industry.lower() in {"unknown","other","n/a"}:
        return dict(status="insufficient_evidence",reason="verified_industry_required",assets=names)
    try:period=date.fromisoformat(anchor["observed_at"])
    except (ValueError,TypeError,KeyError):return dict(status="insufficient_evidence",reason="anchor_period_missing",assets=names)
    # Financial sector metrics need special regulatory data; do not compare
    # debt-to-EBITDA or generic EBIT across banks and insurers.
    financial = not industrial_metrics_supported(registry)
    keys={"roe":"fraction","roa":"fraction","net_margin":"fraction","revenue_yoy":"fraction"}
    if not financial:keys.update(operating_margin="fraction",gross_margin="fraction",free_cash_flow="USD")
    for asset,p in profiles.items():
        reg=p.get("registry") or {}
        try:
            end=date.fromisoformat(p["observed_at"])
            available=date.fromisoformat(p["available_at"][:10])
            if not end<available or abs((end-period).days)>45:raise ValueError()
        except (ValueError,TypeError,KeyError):
            missing[asset]="unmatched_reporting_period";continue
        if p.get("asset_id")!=asset or p.get("method")!="us_gaap_annual_usd_v2" or p.get("status") not in {"success","partial"} or reg.get("kind")!="equity" or reg.get("industry")!=industry or reg.get("sector")!=sector:
            missing[asset]="unmatched_identity_industry_or_source";continue
        metrics={k:valid_metric(p.get("metrics") or {},k,u) for k,u in keys.items()}
        rows.append(dict(asset_id=asset,period_end=end.isoformat(),available_at=p["available_at"],source=p.get("source"),
                         metrics={k:dict(value=v,unit=keys[k]) for k,v in metrics.items() if v is not None}))
    common=set.intersection(*(set(r["metrics"]) for r in rows)) if len(rows)>=2 else set()
    # Do NOT summarize comparable USD amounts as valuation rankings.
    medians={k:dict(value=median(r["metrics"][k]["value"] for r in rows),unit=keys[k]) for k in sorted(common) if keys[k]=="fraction"}
    return dict(status="partial" if len(rows)>=2 and common else "insufficient_evidence",method="explicit_peer_annual_usd_v1",
                peer_basis=peer_basis,
                requested_assets=names,matched_industry=industry,matched_sector=sector,rows=rows,common_metrics=sorted(common),median_ratios=medians,
                missing=missing,limitations=["Comparison limited to the supplied companies; no market-wide peer screen or fair-value recommendation.",
                 "Fiscal year ends within 45 days, reported period data; business mix/accounting differences remain.",
                 "No valuation peer multiples without compatible market cap/EV and share-basis evidence."])


async def earnings_calendar(assets,now=None, *, days=90):
    """Authorized EODHD vendor schedule (not issuer confirmation).
    Only user-resolved equities; no guesses about earnings or local time."""
    import providers
    import live_features
    from datetime import timedelta
    now=now or datetime.now(UTC)
    start=now.date();end=start+timedelta(days=days)
    base=dict(source="EODHD earnings calendar",window_start=start.isoformat(),window_end=end.isoformat(),
              items=[],confirmed=False,scope="requested_equities_only")
    mapped={}
    for aid,asset in list(assets.items())[:5]:
        if asset.get("kind")!="equity":continue
        try:
            source,symbol=live_features.mapping(asset,local_price=True)
            if source=="EODHD":mapped[symbol]=aid
        except (ValueError,TypeError,KeyError):continue
    if not mapped:return dict(base,status="insufficient_evidence",reason="no_authorized_equity_mapping")
    try:
        doc=await providers.fetch("https://eodhd.com/api/calendar/earnings",{
            "symbols":",".join(sorted(mapped)),"from":start.isoformat(),"to":end.isoformat(),
            "api_token":providers.config("EODHD_API_KEY"),"fmt":"json"})
        rows=doc["earnings"]
        if not isinstance(rows,list):raise ValueError()
    except providers.IntegrationUnavailable as exc:
        message=str(exc)
        code=int(message[5:]) if message.startswith("HTTP ") and message[5:].isdigit() else None
        reason="access_denied" if code in {401,403} else "rate_limited" if code==429 else "authorized_provider_unavailable"
        return dict(base,status="provider_unavailable",reason=reason,http_status=code)
    except (ValueError,KeyError,TypeError):return dict(base,status="insufficient_evidence",reason="invalid_provider_response")
    unique={}
    for row in rows:
        try:
            symbol=row["code"];day=date.fromisoformat(row["report_date"])
            if symbol not in mapped or not start<=day<=end:continue
            item=dict(asset_id=mapped[symbol],scheduled_date=day.isoformat(),title="Raport wyników "+mapped[symbol],
                      status="vendor_schedule_unconfirmed",source=base["source"])
            unique[(symbol,day)]=item
        except (ValueError,KeyError,TypeError):continue
    return dict(base,status="success",items=[unique[k] for k in sorted(unique)],retrieved_at=now.isoformat(),
                missing_assets=sorted(set(assets)-set(mapped.values())),limitations=["Provider calendar date, not issuer confirmation; no release time inferred."])


def market_cap_records(doc,start,end):
    """EODHD weekly USD market cap keyed by sequential strings (or list).
    Reject conflicting duplicates and dated observations outside requested range."""
    if isinstance(doc,dict):
        if not all(str(k).isdigit() for k in doc):raise ValueError("Invalid market cap document")
        doc=list(doc.values())
    if not isinstance(doc,list) or len(doc)>400:raise ValueError("Invalid market cap document")
    found={}
    for row in doc:
        d=date.fromisoformat(row["date"]);value=row["value"]
        if not start<=d<=end or not finite(value) or not 0<value<=1e16:raise ValueError("Invalid market cap row")
        if d in found and value!=found[d]:raise ValueError("Conflicting dated market cap")
        found[d]=value
    return [{"date":d.isoformat(),"market_cap_usd":found[d],"source":"EODHD historical market capitalization"} for d in sorted(found)]


def historical_valuation(records,history):
    """Available-by-date reported annual ratios, conditional on issuer-wide cap.
    Latest restatements are not applied before their own availability. This is
    not a complete reconstruction of historical filing vintages."""
    output=[]
    for quote in records:
        day=quote["date"]
        eligible=[r for r in history if r.get("end") and r.get("available_at") and r["end"]<r["available_at"][:10]<=day and (date.fromisoformat(day)-date.fromisoformat(r["end"])).days<=550]
        if not eligible:continue
        row=max(eligible,key=lambda x:x["end"])
        metrics=row.get("metrics") or {};value=quote["market_cap_usd"]
        ratios={}
        for name,field in (("cap_to_reported_annual_net_income","net_income"),("cap_to_reported_annual_revenue","revenue")):
            denominator=valid_metric(metrics,field,"USD",positive=True)
            if denominator is not None:ratios[name]=value/denominator
        if ratios:output.append(dict(date=day,annual_period=row["end"],annual_available_at=row["available_at"],ratios=ratios))
    return output


async def market_cap_context(asset,profile,now=None):
    """Opt-in only: documented EODHD endpoint costs 10 API units/request.
    No share-count synthesis, current intraday cap, or automatic cost increase."""
    import os
    import providers
    import live_features
    from datetime import timedelta
    base=dict(status="insufficient_evidence",source="EODHD historical market capitalization",method="weekly_usd_vendor_cap_annual_ratios",
              limitations=["Weekly vendor observations, not live cap; issuer-wide all-class scope not independently verified.",
                           "Annual ratios conditional on issuer-wide identity; current-vintage history with dated availability, not reconstructed historical filing vintages.",
                           "No TTM or forward valuation; negative/zero denominators excluded."])
    if os.getenv("CLARITY_AI_MARKET_CAP")!="1":
        return dict(base,reason="owner_opt_in_required_for_10_unit_endpoint")
    if asset.get("kind")!="equity" or asset.get("mic") not in {"XNYS","XNAS"}:
        return dict(base,reason="unsupported_exchange")
    now=now or datetime.now(UTC);end=now.date();start=end-timedelta(days=365*3)
    try:
        source,symbol=live_features.mapping(asset)
        if source!="EODHD" or not symbol.endswith(".US"):raise ValueError("Wrong venue")
        # Must have explicit daily/monthly caps to avoid silent use of paid quota.
        import usage
        if any(v is None for v in usage.limits("EODHD").values()):return dict(base,reason="explicit_daily_monthly_budget_required")
        data=await providers.fetch("https://eodhd.com/api/historical-market-cap/"+symbol,{
            "api_token":providers.config("EODHD_API_KEY"),"from":start.isoformat(),"to":end.isoformat(),"fmt":"json"},cost_units=10)
        rows=market_cap_records(data,start,end)
    except providers.IntegrationUnavailable:return dict(base,status="provider_unavailable",reason="provider_or_budget_unavailable")
    except (ValueError,TypeError,KeyError,AttributeError):return dict(base,reason="invalid_or_unmapped_response")
    except usage.BudgetExceeded:return dict(base,reason="invalid_provider_budget")
    if not rows:return dict(base,reason="no_vendor_observations")
    series=historical_valuation(rows,profile.get("history") or [])
    latest=rows[-1]
    return dict(base,status="conditional",latest_observed_market_cap=latest,observations=len(rows),
                latest_valuation=series[-1] if series and series[-1]["date"]==latest["date"] else None,
                historical_valuation=series[-12:],historical_matched_count=len(series),
                stale=(end-date.fromisoformat(latest["date"])).days>14)
