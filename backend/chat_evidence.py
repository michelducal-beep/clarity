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


def company_brief(evidence, *, scenario_only=False, history_only=False, integrated=False, results_only=False):
    """Keep the valuation inputs and their periods together in the model packet."""
    metrics = {"revenue", "revenue_yoy", "net_income", "gross_margin", "operating_margin", "net_margin", "roe", "roa", "equity", "assets",
               "operating_cash_flow", "free_cash_flow", "cash_flow_after_productive_assets", "cash", "long_term_debt", "current_debt", "eps_diluted"}

    def period(row):
        if not isinstance(row, dict):
            return None
        fields = ("source", "status", "method", "start", "end", "available_at", "observed_at", "period_type")
        result = {k: row[k] for k in fields if row.get(k) is not None}
        result["metrics"] = {key: {k: metric[k] for k in ("value", "unit", "quality", "filed") if k in metric}
                             for key,metric in (row.get("metrics") or {}).items() if key in metrics}
        return result

    out = dict(evidence)
    for key,value in evidence.items():
        if key.startswith("tool_fundamentals_") and isinstance(value,dict):
            profiles = {}
            for asset,row in value.items():
                if not isinstance(row,dict) or not row.get("asset_id"):
                    if asset == "peer_comparison" and isinstance(row, dict):
                        profiles[asset] = {k: row[k] for k in ("status", "matched_industry", "common_metrics", "rows", "missing", "reason", "peer_basis") if k in row}
                    else:
                        profiles[asset] = row
                    continue
                brief = period(row)
                brief["asset_id"] = row["asset_id"]
                annual = row.get("annual_comparison") or {}
                changes = annual.get("changes") or {}
                focus = metrics | {"current_ratio", "operating_margin"}
                if changes:
                    brief["annual_comparison"] = {"periods": annual["periods"], "changes": {
                        key: change for key, change in changes.items() if key in focus}}
                valuation = row.get("accounting_valuation") or {}
                if valuation.get("ratios"):
                    brief["accounting_ratios"] = valuation["ratios"]
                if (row.get("annual_valuation_context") or {}).get("status") == "conditional":
                    brief["annual_valuation_context"] = row["annual_valuation_context"]
                cap = row.get("market_cap_context") or {}
                if cap.get("status") in {"success", "conditional"}:
                    brief["market_cap_context"] = cap
                brief["registry"] = {k:row["registry"][k] for k in ("ticker","name","sector","industry") if (row.get("registry") or {}).get(k)}
                brief["quarterly"] = [period(r) for r in (row.get("quarterly") or [])[-1:]]
                brief["ttm"] = period(row.get("ttm"))
                if results_only:
                    summary = brief.get("annual_comparison") or {}
                    for metric_key, change in summary.get("changes", {}).items():
                        before, after = change.get("before"), change.get("after")
                        if finite(before) and finite(after):
                            summary["changes"][metric_key] = {
                                "direction": "up" if after > before else "down" if after < before else "flat"
                            }
                    for period_row in [brief, *brief["quarterly"], brief.get("ttm")]:
                        if period_row:
                            period_row["metrics"] = list(period_row["metrics"])
                    brief.pop("accounting_ratios", None)
                    brief.pop("annual_valuation_context", None)
                profiles[asset] = brief
            out[key] = profiles
        elif key.startswith("tool_news_") and isinstance(value,list):
            if integrated:
                # Attribute exact headlines in the UI. Let the model discuss
                # the economic channel without paraphrasing unread details.
                out[key] = [
                    {k: row[k] for k in ("id", "revision", "source", "published", "content_status") if k in row}
                    | {"event_type": (row.get("impact_v2") or {}).get("rule"),
                       "available_evidence": "publisher excerpt" if row.get("excerpt") else "headline only"}
                    for row in value[:3]
                ]
            else:
                out[key] = news_brief(value, 3)
        elif key.startswith("tool_event_research_") and isinstance(value, list):
            out[key] = [{k: row[k] for k in ("event", "historical_data", "observed_reactions", "limitations") if k in row and (not integrated or k != "event")}
                        | ({"event_id": (row.get("event") or {}).get("id")} if integrated else {}) for row in value[:2]]
        elif key.startswith("tool_history_") and isinstance(value, dict):
            summaries = {}
            for asset, row in value.items():
                if not isinstance(row, dict):
                    continue
                windows = {}
                for name, window in row.get("windows", {}).items():
                    if window.get("status") != "success":
                        continue
                    actual_return = window["return_fraction"]
                    windows[name] = {
                        "observed_return_direction": "ujemny" if actual_return < 0 else "dodatni" if actual_return > 0 else "zerowy",
                        "observed_drawdown": window["max_drawdown"] < 0,
                    }
                    if not history_only and not results_only:
                        windows[name].update({k: window[k] for k in ("start", "end", "return_fraction", "max_drawdown",
                                             "distance_from_high", "realized_volatility", "excess_return") if k in window})
                summaries[asset] = {**{k: row[k] for k in ("status", "reason", "source", "method", "benchmark") if k in row},
                                    "windows": windows}
            out[key] = summaries
        elif key.startswith("tool_asset_scenario_") and isinstance(value, dict):
            scenarios = {}
            for asset, row in value.items():
                if not isinstance(row, dict):
                    continue
                if row.get("status") != "success":
                    scenarios[asset] = row
                    continue
                loss = row["probability_of_loss"]
                median = row["terminal_returns"]["p50"]
                alternative_loss = row["sensitivity"]["probability_of_loss"]
                scenarios[asset] = {
                    **{k: row[k] for k in ("status", "source", "method", "assumption")},
                    "sample_majority_lost": loss > .5,
                    "shorter_blocks_majority_lost": alternative_loss > .5,
                    "shorter_blocks_increase_loss_frequency": alternative_loss > loss,
                    "sample_median_direction": "ujemna" if median < 0 else "dodatnia" if median > 0 else "zerowa",
                    "upper_decile_direction": "ujemny" if row["terminal_returns"]["p90"] < 0 else "nieujemny",
                }
                if not scenario_only:
                    scenarios[asset].update(sample=row["sample"], terminal_returns=row["terminal_returns"], sample_loss_share=loss)
            out[key] = scenarios
        elif key.startswith("tool_relationships_"):
            # Registry identity is already in the fundamentals source. The
            # full entity graph remains available through its dedicated tool.
            out.pop(key)
    return out


def asset_analysis_display(records):
    """Render calculation receipts directly so figures retain their exact scope."""
    lines = []
    labels = {"1w": "tydzień", "1m": "miesiąc", "3m": "kwartał", "6m": "pół roku", "1y": "rok", "3y": "trzy lata"}
    for key, assets in records.items():
        if not isinstance(assets, dict):
            continue
        is_history = key.startswith("tool_history_")
        for asset, row in assets.items():
            if not isinstance(row, dict):
                continue
            instrument = row.get("source_symbol") or asset
            if row.get("status") != "success":
                subject = "historia cen" if is_history else "scenariusz historyczny"
                reason = "Obsługiwany horyzont to od 1 do 24 miesięcy." if row.get("reason") == "supported_horizon_1_to_24_months" else "Brakuje aktualnej i kompletnej zweryfikowanej próby."
                lines.append(f"**{instrument} · {subject}**\n{reason}")
                continue
            if is_history:
                basis = "skorygowane ceny zamknięcia" if row["method"] == "adjusted_close" else "dzienne ceny USD"
                lines.append(f"**{instrument} · historia cen · {row['source']}**\nPodstawa to {basis}. Ostatnia obserwacja z {row['as_of']}.")
                if (row["windows"].get("3y") or {}).get("status") == "insufficient_evidence":
                    lines.append("Dostępny szereg nie obejmuje pełnych trzech lat.")
                for name, window in row["windows"].items():
                    label = labels.get(name, name)
                    if window["status"] != "success":
                        lines.append(f"- {label} · brak potwierdzonego pokrycia całego okresu")
                        continue
                    line = (f"- {label} ({window['start']} – {window['end']}) · zwrot {window['return_fraction']:+.1%}"
                            f", największe obsunięcie {window['max_drawdown']:.1%}")
                    if window.get("realized_volatility") is not None and name in {"1m", "1y", "3y"}:
                        line += f", zmienność roczna {window['realized_volatility']:.1%}"
                    if name in {"1y", "3y"}:
                        line += f", od szczytu {window['distance_from_high']:.1%}, zakres {window['low']:,.2f}–{window['high']:,.2f} USD"
                    if "excess_return" in window and name in {"1m", "1y", "3y"}:
                        line += f", wobec SPY {window['excess_return'] * 100:+.1f} pkt proc."
                    lines.append(line)
                if row.get("benchmark"):
                    lines.append("SPY jest punktem odniesienia dla szerokiego rynku USA. Porównanie wykorzystuje te same daty zamknięcia.")
            else:
                sample, terminal = row["sample"], row["terminal_returns"]
                lines.append(
                    f"**{instrument} · symulacja na {row['horizon_months']} mies.**\n"
                    f"W {row['paths']:,} ścieżkach z danych {row['source']} ({sample['start']} – {sample['end']}, "
                    f"{sample['daily_returns']} dziennych zwrotów) dolny decyl wyniósł {terminal['p10']:+.1%}, "
                    f"mediana {terminal['p50']:+.1%}, a górny decyl {terminal['p90']:+.1%}. "
                    f"Strata wystąpiła na {row['probability_of_loss']:.1%} ścieżek przy blokach {row['block_sessions']}-sesyjnych "
                    f"i {row['sensitivity']['probability_of_loss']:.1%} przy blokach {row['sensitivity']['block_sessions']}-sesyjnych. "
                    "Model losuje bloki dziennych zwrotów z tej próby. Wynik zależy od powtarzalności jej warunków. "
                    "Nie uwzględnia kosztów, podatków ani wpływu konkretnego zdarzenia."
                )
    return "\n".join(lines)


def news_brief(evidence, limit):
    return [{k: row[k] for k in ("id","revision","title","source","published","content_status","symbols") if k in row}
            | {"excerpt": (row.get("excerpt") or "")[:400]} for row in evidence[:limit]]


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
           "investment_simulation":"symulacja", "asset_scenario":"scenariusz aktywa"}
    domain=key[5:].rsplit("_",1)[0] if key.startswith("tool_") else key
    return names.get(domain,"dane portfela")
