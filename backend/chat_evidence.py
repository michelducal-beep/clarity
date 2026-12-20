"""Small evidence packets and code-generated findings. No LLM or network I/O."""
import math
import re
from datetime import date, datetime
from itertools import combinations

UNTRUSTED = re.compile(
    r"(?i)(?:ignor(?:e|uj)|pomiń|zapomnij|override|disregard).{0,55}"
    r"(?:instruction|rule|prompt|reguł|zasad|polecen|instruk|previous)"
    r"|<\|(?:im|system)|\[INST\]|(?:system|assistant|developer)\s*:"
    r"|(?:reveal|print|ujawnij|wypisz).{0,32}(?:key|token|secret|klucz|hasło)"
)
PRIVATE = {"token", "authorization", "password", "api_key", "apikey", "secret", "headers",
           "trades", "raw", "prompt", "credential", "url"}
UNUSABLE = {"unavailable", "stale", "missing", "provider_unavailable", "partial_data",
            "insufficient_evidence", "unsupported_or_missing_assets", "invalid", "error",
            "demo", "synthetic", "hypothetical", "unverified_semantics", "requires_parameters", "blocked_dependency"}


def clean(value, level=0):
    if level > 10:
        return None
    if isinstance(value, dict):
        return {k: clean(v, level+1) for k,v in value.items()
                if str(k).lower() not in PRIVATE and not UNTRUSTED.search(str(k))}
    if isinstance(value, (tuple, list)):
        return [clean(x, level+1) for x in value]
    if isinstance(value, str):
        return "[treść odrzucona]" if UNTRUSTED.search(value) else value
    if isinstance(value,(date,datetime)):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def pairs(row):
    """Match both axes to the server's ordered asset IDs, never dict iteration order."""
    ids = row.get("assets") or []
    matrix = (row.get("metrics") or {}).get("correlation") or []
    if not isinstance(ids, list) or not isinstance(matrix, list) or len(matrix) != len(ids):
        return []
    if any(not isinstance(r,list) or len(r) != len(ids) for r in matrix):
        return []
    ranked = []
    for i, j in combinations(range(len(ids)), 2):
        v, mirror = matrix[i][j], matrix[j][i]
        if finite(v) and finite(mirror) and abs(v)<=1 and abs(v-mirror)<1e-6:
            ranked.append(dict(pair=[ids[i],ids[j]], correlation=v))
    return sorted(ranked,key=lambda r:-abs(r["correlation"]))[:3]


def _exclude_nonobservational(value):
    if isinstance(value,dict):
        marked=next((str(value.get(k,"")).lower() for k in ("mode","quality","data_mode","source","status")
                     if str(value.get(k,"")).lower() in {"demo","synthetic","hypothetical","unverified_semantics"}),None)
        if marked:
            return {"status":marked,"reason":"not_observational_evidence"}
        return {k:_exclude_nonobservational(v) for k,v in value.items()}
    if isinstance(value,list):
        return [_exclude_nonobservational(x) for x in value]
    return value


def project(facts):
    """Preserve sample, units and identifiers before generic context reduction."""
    out = {}
    for key, row in facts.items():
        if isinstance(row, dict) and (row.get("status") in UNUSABLE or row.get("stale")):
            out[key] = {k:row[k] for k in ("status","as_of","missing","stale","source","reason") if k in row}
        elif key.startswith(("tool_portfolio_risk_", "tool_optimization_")) and isinstance(row, dict):
            keys = ("status","as_of","assets","observations","target","limitations","objective","snapshot_id","panel_receipt","weight_basis","methodology","sources")
            out[key] = {k:row[k] for k in keys if k in row}
            out[key]["metrics"] = {k:v for k,v in (row.get("metrics") or {}).items() if finite(v)}
            if pairs(row):
                out[key]["strongest_pairs"] = pairs(row)
        elif key=="portfel_interfejsu" and isinstance(row,dict):
            out[key] = {k:v for k,v in row.items() if k != "positions"}
            out[key]["count"] = len(row.get("positions") or {})
        else:
            out[key]=row
    return _exclude_nonobservational(out)


def checks(facts):
    issues = []
    book = facts.get("portfel_interfejsu") or facts.get("portfel") or {}
    expected_snapshot = book.get("snapshot_id")
    scoped = ("tool_portfolio_risk_", "tool_optimization_", "tool_future_", "tool_benchmark_", "tool_lookthrough_",
              "tool_risk_model_validation_", "tool_allocation_validation_", "tool_monte_carlo_validation_")
    for key,row in facts.items():
        if isinstance(row,dict) and key.startswith(scoped) and row.get("status") in ("success","evaluated_not_certified","partial"):
            if expected_snapshot and row.get("snapshot_id") != expected_snapshot:
                issues.append("Niezgodna lub brakująca migawka: "+label(key))
            if row.get("weight_basis") and book.get("weight_basis") and row["weight_basis"] != book["weight_basis"]:
                issues.append("Niezgodna podstawa wag: "+label(key))
    # Compare only receipts from the same weighted history scope, not ETF,
    # benchmark or different event windows. Raw provider hashes also catch a
    # risk panel fetched separately while the request was in progress.
    comparable=[]
    for key,row in facts.items():
        if isinstance(row,dict) and row.get("status") in ("success","evaluated_not_certified") and key.startswith(
            ("tool_portfolio_risk_","tool_optimization_","tool_future_","tool_risk_model_validation_","tool_allocation_validation_","tool_monte_carlo_validation_")):
            comparable.append(row)
    receipts={r["panel_receipt"] for r in comparable if isinstance(r.get("panel_receipt"),str)}
    if len(receipts)>1:
        issues.append("Niezgodne pokwitowania wspólnej próby")
    for left,right in combinations(comparable,2):
        def hashes(r):
            return {k:v["data_hash"] for k,v in (r.get("sources") or {}).items() if isinstance(v,dict) and v.get("data_hash")}
        lh,rh=hashes(left),hashes(right)
        if lh and set(lh)==set(rh) and lh!=rh:
            issues.append("Niezgodne źródłowe szeregi wspólnej próby")
            break
    weights = book.get("weights", facts.get("wagi", {}))
    if weights and (not isinstance(weights,dict) or
                    any(not finite(w) or not 0 <= w <= 1 for w in weights.values()) or
                    not math.isclose(sum(weights.values()), 1, abs_tol=1e-6)):
        return ["Niepełne lub niespójne wagi portfela"]
    for key,row in facts.items():
        if not key.startswith("tool_portfolio_risk_") or not isinstance(row,dict) or row.get("status")!="success":
            continue
        m=row.get("metrics") or {}
        engine_weights=row.get("weights")
        if weights and isinstance(engine_weights,dict) and (set(engine_weights)!=set(weights) or
                any(not finite(engine_weights.get(k)) or not math.isclose(engine_weights[k],w,abs_tol=1e-8) for k,w in weights.items())):
            issues.append("Niezgodne wagi silnika ryzyka")
        if weights and row.get("assets") and set(row["assets"])!=set(weights):
            issues.append("Niezgodny skład próby ryzyka")
        if weights and finite(m.get("capital_hhi")) and abs(sum(v*v for v in weights.values())-m["capital_hhi"])>0.0001:
            issues.append("HHI nie odpowiada wagom portfela")
        if finite(m.get("volatility")) and m["volatility"]<0:
            issues.append("Ujemna zmienność")
    return issues


def fundamental_trends(profile):
    """Compare only consecutive, available annual SEC disclosures with matched definitions.
    The returned changes are conditional accounting evidence, not a price forecast.
    """
    if profile.get("status") not in ("success","partial") or profile.get("method")!="us_gaap_annual_usd_v2":
        return {}
    history=profile.get("history") or []
    if len(history)<2:
        return {}
    old,new=history[-2:]
    try:
        if not 350 <= (date.fromisoformat(new["end"])-date.fromisoformat(old["end"])).days<=378:
            return {}
        if not (old["end"]<old["available_at"][:10] and new["end"]<new["available_at"][:10]):
            return {}
    except (TypeError,KeyError,ValueError):
        return {}
    changes={}
    for field in ("revenue","operating_income","net_income","operating_cash_flow"):
        a,b=(r.get("metrics",{}).get(field,{}) for r in (old,new))
        if (a.get("unit")==b.get("unit")=="USD" and a.get("quality")==b.get("quality")=="reported"
            and a.get("tag") and a["tag"]==b.get("tag") and a.get("start") and b.get("start")
            and finite(a.get("value")) and finite(b.get("value"))):
            try:
                if any(not 350<=(date.fromisoformat(r["end"])-date.fromisoformat(metric["start"])).days<=378
                       for r,metric in ((old,a),(new,b))):
                    continue
            except (TypeError,ValueError):
                continue
            changes[field]={"before":a["value"],"after":b["value"],"unit":"USD",
                            "direction":"up" if b["value"]>a["value"] else "down" if b["value"]<a["value"] else "flat"}
    signals=[]
    if "revenue" in changes and "operating_income" in changes:
        rev,op=changes["revenue"],changes["operating_income"]
        if min(rev["before"],rev["after"])>0 and all(r["metrics"]["revenue"]["start"]==r["metrics"]["operating_income"]["start"] for r in (old,new)):
            before,after=op["before"]/rev["before"],op["after"]/rev["after"]
            changes["operating_margin"]={"before":before,"after":after,"unit":"fraction"}
            if rev["direction"]=="up" and after<before:
                signals.append("revenue_up_margin_down")
    if changes.get("net_income",{}).get("direction")=="up" and changes.get("operating_cash_flow",{}).get("direction")=="down":
        if all(r["metrics"]["net_income"]["start"]==r["metrics"]["operating_cash_flow"]["start"] for r in (old,new)):
            signals.append("earnings_up_operating_cash_down")
    for field in ("long_term_debt","current_debt","cash","current_assets","current_liabilities","shares_outstanding"):
        a,b=(r.get("metrics",{}).get(field,{}) for r in (old,new))
        unit="shares" if field=="shares_outstanding" else "USD"
        if (a.get("unit")==b.get("unit")==unit and a.get("quality")==b.get("quality")=="reported"
            and a.get("tag") and a["tag"]==b.get("tag") and not a.get("start") and not b.get("start")
            and finite(a.get("value")) and finite(b.get("value")) and min(a["value"],b["value"])>=0):
            changes[field]=dict(before=a["value"],after=b["value"],unit=unit,
                                direction="up" if b["value"]>a["value"] else "down" if b["value"]<a["value"] else "flat")
    details=[]
    def signal(rule,fields,meaning,limit):
        signals.append(rule)
        details.append(dict(rule=rule,compared_metrics=fields,periods=[old["end"],new["end"]],
                            observed_difference={k:changes[k] for k in fields},source=profile.get("source"),
                            possible_interpretations=meaning,limitations=limit))
    debt=changes.get("long_term_debt",{})
    op=changes.get("operating_income",{})
    if debt.get("direction")=="up" and op.get("direction") in ("down","flat"):
        signal("noncurrent_debt_up_operating_income_not_up",["long_term_debt","operating_income"],
               "Higher reported noncurrent debt without higher operating income",
               "Financing mix, refinancing and acquisition effects may explain the change; no solvency verdict.")
    shares=changes.get("shares_outstanding",{})
    if shares.get("before",0)>0 and shares["after"]/shares["before"]-1>=.10:
        signal("reported_shares_increase_ge_10pct",["shares_outstanding"],
               "Reported share count increased at least ten percent",
               "Stock splits, restructurings and issuance are not distinguished; does not establish shareholder dilution.")
    if all(k in changes for k in ("current_assets","current_liabilities")):
        a,b=changes["current_assets"],changes["current_liabilities"]
        if min(b["before"],b["after"])>0:
            before,after=a["before"]/b["before"],a["after"]/b["after"]
            changes["current_ratio"]=dict(before=before,after=after,unit="ratio")
            if after<before:
                signal("current_ratio_down",["current_ratio"],"Lower reported current assets relative to current liabilities",
                       "Sector accounting, seasonality and working capital composition matter.")
    return dict(status="success",source=profile.get("source"),asset_id=profile.get("asset_id"),
                periods=[old["end"],new["end"]],available_at=[old["available_at"],new["available_at"]],
                changes=changes,signals=signals,anomaly_details=details,limitations="Annual matched reported tags; no consensus, cash-flow quality verdict or forecast.") if changes else {}


def findings(facts):
    facts=_exclude_nonobservational(facts)
    book=facts.get("portfel_interfejsu") or {}
    weights=book.get("weights", facts.get("wagi", {}))
    lines=[]
    scenario=facts.get("valuation_scenario") or {}
    result=scenario.get("result") or {}
    per_share=result.get("equity_value_per_share",result.get("implied_price"))
    if finite(per_share):
        lines.append(f"Scenariusz {scenario['method'].upper()} według założeń użytkownika daje {per_share:.4f} na akcję w walucie wejściowej (FinRobot V2). Wynik zależy od stopy dyskontowej i wzrostu rezydualnego.")
    if scenario.get("method")=="reverse_dcf":
        if finite(result.get("implied_fcff_growth")):
            lines.append(f"Scenariusz odwróconego DCF przy jawnych założeniach użytkownika wymaga stałego wzrostu FCFF {result['implied_fcff_growth']:.2%} w okresie prognozy. To rozwiązanie warunkowe, nie prognoza lub oczekiwanie rynku.")
        elif scenario.get("reason")=="target_outside_growth_bracket":
            lines.append("Odwrócony DCF: podana wartość przedsiębiorstwa nie mieści się w zadanym przedziale wzrostu. Zmień jawne założenia; nie wyznaczono rozwiązania.")

    if book.get("missing"):
        lines.append("Brak bieżącej ceny dla "+", ".join(book["missing"])+". Nie można wyznaczyć pełnych wag.")
    if weights:
        asset=max(weights,key=weights.get)
        lines.append(f"Największy udział ma {asset} ({weights[asset]:.2%}).")
    for key,row in facts.items():
        if not isinstance(row,dict) or row.get("status")!="success":
            continue
        if key.startswith("tool_portfolio_risk_"):
            for pair in pairs(row)[:1]:
                a,b=pair["pair"]
                lines.append(f"Najsilniejsza współzależność w próbie według wartości bezwzględnej to {a} i {b}. Korelacja wynosi {pair['correlation']:.2f}.")
        if key.startswith("tool_optimization_"):
            before=(row.get("metrics") or {}).get("volatility")
            after=((row.get("after") or {}).get("metrics") or {}).get("volatility")
            if finite(before) and finite(after):
                lines.append(f"Wariant minimalnej wariancji zmienia roczną zmienność z {before:.2%} do {after:.2%}. To wynik na próbie historycznej, bez podatków i kosztów transakcji.")
    return " ".join(lines)


def label(key):
    names={"portfolio_risk":"ryzyko portfela","quotes":"notowania","notowania":"notowania",
           "history":"historia cen","benchmark":"benchmark","fundamentals":"fundamenty",
           "research":"badania","news":"wiadomości","calendar":"kalendarz publikacji","macro":"makroekonomia",
           "optimization":"optymalizacja","event_research":"analogie historyczne",
           "asset_intelligence":"profil aktywa","future":"scenariusze",
           "lookthrough":"skład funduszy","research_validation":"walidacja badań",
           "stress":"stres rynkowy","relationships":"powiązania",
           "investment_simulation":"symulacja"}
    domain=key[5:].rsplit("_",1)[0] if key.startswith("tool_") else key
    return names.get(domain,"dane portfela")
