"""Small evidence packets and code-generated findings. No LLM or network I/O."""
import math
import re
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
            "insufficient_evidence", "unsupported_or_missing_assets", "invalid", "error"}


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


def project(facts):
    """Preserve sample, units and identifiers before generic context reduction."""
    out = {}
    for key, row in facts.items():
        if isinstance(row, dict) and (row.get("status") in UNUSABLE or row.get("stale")):
            out[key] = {k:row[k] for k in ("status","as_of","missing","stale","source","reason") if k in row}
        elif key.startswith(("tool_portfolio_risk_", "tool_optimization_")) and isinstance(row, dict):
            keys = ("status","as_of","assets","observations","target","limitations","objective")
            out[key] = {k:row[k] for k in keys if k in row}
            out[key]["metrics"] = {k:v for k,v in (row.get("metrics") or {}).items() if finite(v)}
            if pairs(row):
                out[key]["strongest_pairs"] = pairs(row)
        elif key=="portfel_interfejsu" and isinstance(row,dict):
            out[key] = {k:v for k,v in row.items() if k != "positions"}
            out[key]["count"] = len(row.get("positions") or {})
        else:
            out[key]=row
    return out


def checks(facts):
    issues = []
    book = facts.get("portfel_interfejsu") or {}
    weights = book.get("weights", facts.get("wagi", {}))
    if weights and (not isinstance(weights,dict) or
                    any(not finite(w) or not 0 <= w <= 1 for w in weights.values()) or
                    not math.isclose(sum(weights.values()), 1, abs_tol=1e-6)):
        return ["Niepełne lub niespójne wagi portfela"]
    for key,row in facts.items():
        if not key.startswith("tool_portfolio_risk_") or not isinstance(row,dict) or row.get("status")!="success":
            continue
        m=row.get("metrics") or {}
        if weights and row.get("assets") and set(row["assets"])!=set(weights):
            issues.append("Niezgodny skład próby ryzyka")
        if weights and finite(m.get("capital_hhi")) and abs(sum(v*v for v in weights.values())-m["capital_hhi"])>0.0001:
            issues.append("HHI nie odpowiada wagom portfela")
        if finite(m.get("volatility")) and m["volatility"]<0:
            issues.append("Ujemna zmienność")
    return issues


def findings(facts):
    book=facts.get("portfel_interfejsu") or {}
    weights=book.get("weights", facts.get("wagi", {}))
    lines=[]
    scenario=facts.get("valuation_scenario") or {}
    result=scenario.get("result") or {}
    per_share=result.get("equity_value_per_share",result.get("implied_price"))
    if finite(per_share):
        lines.append(f"Scenariusz {scenario['method'].upper()} według założeń użytkownika daje {per_share:.4f} na akcję w walucie wejściowej (FinRobot V2). Wynik zależy od stopy dyskontowej i wzrostu rezydualnego.")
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
           "research":"badania","news":"wiadomości","macro":"makroekonomia",
           "optimization":"optymalizacja","event_research":"analogie historyczne",
           "asset_intelligence":"profil aktywa","future":"scenariusze",
           "lookthrough":"skład funduszy","research_validation":"walidacja badań",
           "stress":"stres rynkowy","relationships":"powiązania",
           "investment_simulation":"symulacja"}
    domain=key[5:].rsplit("_",1)[0] if key.startswith("tool_") else key
    return names.get(domain,"dane portfela")
