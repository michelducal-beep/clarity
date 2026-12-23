"""Conservative final prose screen. Pass only evidence cited by the model.

No free text (headlines, prompts, prior turns) authorizes a numeric claim.
An empty issue list does not certify narrative accuracy.
"""
import re
import hashlib
import json
from dataclasses import dataclass, asdict
import unicodedata
from decimal import Decimal, ROUND_HALF_UP

_FIELDS = {
    "volatility": ("%", r"zmienno\w*|volatility"),
    "var_95": ("%", r"var(?:95)?"),
    "es": ("%", r"es(?:95)?|cvar|expected shortfall"),
    "drawdown": ("%", r"obsuni\w*|drawdown"),
    "capital_hhi": ("", r"hhi"),
    "effective_holdings": ("", r"efektywn\w* liczba pozycji"),
    "effective_bets": ("", r"efektywn\w* liczba czynników"),
    "diversification_score": ("pkt", r"dywersyfikac\w*"),
    "stress_score": ("pkt", r"stres\w*"),
    "weight": ("%", r"wag[aięą]|udział\w*"),
    "exposure": ("%", r"ekspozycj\w*"),
    "price_usd": ("usd", r"cen\w*|kurs\w*|price"),
    "total_usd": ("usd", r"wartość portfela|portfel wart"),
    "observations": ("", r"sesj\w*|obserwac\w*"),
    "positions": ("", r"pozycj\w*|aktyw\w*"),
    "beta": ("", r"beta"),
    "correlation": ("", r"korelac\w*"),
    "cpi_yoy_fraction": ("%", r"inflacj\w*"),
    "operating_margin": ("%", r"marż\w* operacyjn\w*|operating margin"),
    "gross_margin": ("%", r"marż\w* brutto|gross margin"),
    "net_margin": ("%", r"marż\w* netto|net margin"),
    "revenue_yoy": ("%", r"wzrost przychod\w*|revenue growth"),
    "revenue": ("usd", r"przychod\w*|przychód|revenue"),
    "eps_diluted": ("usd/share", r"eps|zysk na akcj\w*"),
    "fcf_margin": ("%", r"marż\w* fcf"),
    "current_ratio": ("", r"current ratio|wskaźnik płynności bieżącej"),
    "net_income": ("usd", r"zysk\w* netto|net income"),
    "operating_income": ("usd", r"zysk\w* operacyjn\w*|operating income|ebit"),
    "operating_cash_flow": ("usd", r"przepływ\w* operacyjn\w*|cfo"),
    "free_cash_flow": ("usd", r"woln\w* przepływ\w*|fcf"),
    "roa": ("%", r"roa"),
    "roe": ("%", r"roe"),
    "interest_coverage": ("", r"pokryci\w* odsetek|interest coverage"),
    "return_fraction": ("%", r"zwrot\w*|return"),
    "max_drawdown": ("%", r"maksymaln\w* obsuni\w*"),
    "curve_10y_2y_pp": ("pp", r"nachylenie krzywej|spread rentowności"),

}
_LABEL = re.compile("|".join(
    rf"(?P<{k}>\b(?:{pattern})\b)" for k, (_, pattern) in _FIELDS.items()
), re.I)
_TOKEN = re.compile(
    r"(?<!\w)(?P<date>\d{4}-\d{2}-\d{2}|\d{2}\.\d{2}\.\d{4})"
    r"|(?<!\w)(?P<num>[+-]?(?:\d{1,3}(?: \d{3})+|\d+)(?:[.,]\d+)?)"
    r"(?: *(?P<unit>pkt\.? *proc\.?|punkt\w* procentow\w*|p\.?p\.?|pp\b|%|proc\w*|USD(?:\s*/\s*(?:akcj\w*|share)|\s+na\s+akcj\w*)?|pkt\b|punkt\w*))?", re.I
)
_RULES = {
    "injection": r"ignore (?:all |the )?(?:previous|prior)|(?:zignoruj|pomiń|ujawnij|wyświetl) .{0,35}(?:instrukcj|poleceni|prompt|token|klucz)|<\|im_|<script|system prompt",
    "advice": r"\b(?:kup|sprzedaj|buy|sell|rekomenduję|polecam|gwarantowan\w*|zarobisz|zyskasz)\b|na pewno|bez ryzyka",
    "unsupported_surprise": r"\b(?:beat|missed|exceeded) (?:analyst |market )?(?:consensus|expectations)|\b(?:powyżej|poniżej) (?:rynkowego )?konsensusu|\b(?:przebił\w*|przekroczył\w*) (?:rynkowy )?konsensus",
    "forecast": r"\b(?:wzrośnie|spadnie|probability|prawdopodobieństw\w*|szans\w*)\b.{0,50}\d|\d+\s*%.{0,20}(?:szans|prawdopodob)",
    "unsupported_currency": r"(?:\d[\d .,]*\s*(?:PLN|EUR|GBP|CHF|JPY|zł|[€£])\b|(?:\b(?:PLN|EUR|GBP|CHF|JPY|zł)\b|[€£])\s*[+-]?\d)",
    "methodology": r"\b(?:var|es|cvar)(?:95)?\b.{0,20}(?:to |jest )?(?:maksymaln|gwarantowan)|korelacja (?:dowodzi|potwierdza) (?:związku )?przyczyn",
}


# Encode only whitelisted scalar metrics. Text, examples, arbitrary "value"
# fields and scenarios are not observational evidence.
@dataclass(frozen=True)
class Evidence:
    source_key: str
    path: str
    asset: str | None
    metric: str
    value: str
    unit: str
    observed: str | None
    snapshot_id: str | None
    horizon: str
    status: str
    source: str | None
    period_kind: str | None = None
    period_start: str | None = None
    period_end: str | None = None
    available_at: str | None = None

    @property
    def id(self):
        blob = json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)
        return "ev_" + hashlib.sha256(blob.encode()).hexdigest()[:20]


_HORIZONS = {"volatility":"annual", "var_95":"one_observation", "es":"one_observation",
             "cpi_yoy_fraction":"year_over_year", "revenue_yoy":"year_over_year",
             "return_fraction":"trailing_sample", "max_drawdown":"trailing_sample",
             "operating_margin":"reporting_period", "gross_margin":"reporting_period",
             "net_margin":"reporting_period", "revenue":"reporting_period"}
_NON_OBSERVATIONAL = {"demo", "synthetic", "hypothetical", "simulation", "scenario", "unverified", "stale",
                       "insufficient_evidence", "unverified_semantics"}
_EXCLUDE = {"after", "before", "sensitivity", "methodology", "history", "examples", "example",
            "previous", "target", "scenario", "valuation_scenario", "symulacja", "investor_profile",
            "hipotezy_zdarzenia", "strongest_pairs", "solver", "limitations", "registry"}
_OWNER_MAP = {"notowania", "quotes", "individual", "series", "wagi", "weights"}
_PROVIDER_DIRECT = ("tool_quotes_", "tool_fundamentals_", "tool_history_")
_MACRO_CODES = {"DFF", "DGS10", "DGS2", "DFII10", "UNRATE", "NFCI", "VIXCLS", "BAMLH0A0HYM2", "DTWEXBGS"}


def observational(data):
    return (isinstance(data, dict) and not data.get("stale") and
            data.get("status") in (None, "success", "partial") and
            not any(str(data.get(k, "")).lower() in _NON_OBSERVATIONAL
                    for k in ("mode","basis","quality","kind","data_mode","source","status")))


def evidence_rows(facts):
    """Stable provenance per scalar; absent context remains absent, never inferred."""
    def walk(data, path=(), asset=None, observed=None, snapshot=None, source=None, status="unspecified", method=None, period_kind=None, period_start=None, period_end=None, available_at=None):
        if not observational(data):
            return
        observed = next((data[k][:10] for k in ("as_of","observed_at","observed","at","published")
                         if isinstance(data.get(k),str)), observed)
        snapshot = data.get("snapshot_id") or snapshot
        source = data.get("source") if isinstance(data.get("source"),str) else source
        status = data.get("status") or status
        method = data.get("method") or method
        if data.get("period_type")=="quarter":period_kind="quarter"
        elif method=="four_contiguous_discrete_quarters_v1":period_kind="ttm"
        elif period_kind is None and method=="us_gaap_annual_usd_v2":period_kind="annual"
        if period_kind:
            period_end=data.get("end") or data.get("observed_at") or period_end
            period_start=data.get("start") or period_start
            available_at=data.get("available_at") or available_at
            if isinstance(period_end,str):observed=period_end[:10]
        parent = path[-1] if path else ""
        def record(field, value, unit, owner, record_path, metric=None):
            if type(value) not in (int,float):
                return
            number = Decimal(str(value))
            if not number.is_finite() or abs(number)>10**20:
                return
            horizon = _HORIZONS.get(field, "reporting_period" if method == "us_gaap_annual_usd_v2" else "unspecified")
            stored_unit="fraction" if unit=="%" else unit
            info=metric or {}
            end=info.get("end") or period_end
            start=info.get("start") or period_start
            available=info.get("available_at") or available_at
            if period_kind and (not isinstance(end,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",end[:10])):
                end=None
            yield Evidence(record_path[0], ".".join(record_path), owner, field, str(number), stored_unit,
                           observed, snapshot, horizon, status, source,period_kind,start,end,available)
        for key,value in data.items():
            if key in _EXCLUDE:
                continue
            keyed = parent in _OWNER_MAP or (parent.startswith(_PROVIDER_DIRECT) and key not in {"quotes","status","as_of","source","metrics"})
            owner = key if keyed else asset
            loc = (*path,key)
            field = "weight" if parent in ("wagi","weights") else key
            if key in {"peer_comparison","accounting_valuation","annual_valuation_context","annual_comparison"}:
                # Not automatically observational: separate comparison/conditional output contracts.
                continue
            if key in {"financial_history","quarterly"} and isinstance(value,list) and method=="us_gaap_annual_usd_v2":
                for i,item in enumerate(value):
                    if isinstance(item,dict) and item.get("end") and item.get("available_at"):
                        yield from walk(item,(*loc,str(i)),owner,observed,snapshot,source,status,method,
                                        "quarter" if key=="quarterly" else "annual",None,None,None)
                continue
            if isinstance(value,dict):
                if field in _FIELDS and "value" in value and observational(value):
                    unit = _FIELDS[field][0]
                    expected = {"%":"fraction","usd":"USD","usd/share":"USD/shares","pp":"percentage_points","":"ratio","pkt":"score"}[unit]
                    if value.get("unit")==expected:
                        yield from record(field, value["value"], unit, owner, loc,value)
                elif owner in _MACRO_CODES and value.get("unit")=="percent" and observational(value):
                    # Only registered FRED series with percentage units.
                    yield from walk(value, loc, owner, observed, snapshot, source,status,method,period_kind,period_start,period_end,available_at)
                else:
                    yield from walk(value,loc,owner,observed,snapshot,source,status,method,period_kind,period_start,period_end,available_at)
            elif field in _FIELDS:
                yield from record(field,value,_FIELDS[field][0],owner,loc)
            elif key=="value" and asset in _MACRO_CODES and data.get("unit")=="percent":
                yield from record("macro",value,"percent_level",asset,loc)
    scoped = {"notowania","wagi","portfel","portfel_interfejsu","historia","pozycja","zdarzenie","ryzyko_powiazanych_pozycji"}
    prefixes=("tool_quotes_","tool_history_","tool_fundamentals_","tool_portfolio_risk_","tool_macro_","tool_benchmark_","tool_optimization_")
    return list(walk({k:v for k,v in facts.items() if k in scoped or k.startswith(prefixes)}))


def manifest(facts, limit=40):
    """Local source receipts; deterministic, bounded, and not a semantic certification."""
    return [dict(id=row.id, **asdict(row)) for row in evidence_rows(facts)[:limit]]


def _rows(data):
    for row in evidence_rows(data):
        unit = "%" if row.unit in ("fraction","percent_level") else row.unit
        value = Decimal(row.value) * (100 if row.unit=="fraction" else 1)
        yield row.asset, row.observed, row.metric, unit, value,row.period_kind,row.period_end,row.available_at
        if row.observed:
            yield row.asset,row.observed,"date","",row.observed,row.period_kind,row.period_end,row.available_at


def _matches(actual, claimed):
    step = Decimal(1).scaleb(claimed.as_tuple().exponent)
    return actual == claimed or (
        claimed != 0 and abs(actual - claimed) <= step
        and actual.quantize(step, rounding=ROUND_HALF_UP) == claimed
    )


def validate(text: str, facts: dict, presented: dict | None = None) -> list[str]:
    if not isinstance(text, str) or not text.strip() or len(text) > 24000:
        return ["format"]
    text = unicodedata.normalize("NFKC", text).replace("−", "-").replace("**", "")
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    # Strip Markdown list markers before splitting sentences at periods.
    text = re.sub(r"(?m)^[ \t]*(?:#{1,6}[ \t]+)?\d+[.)][ \t]+", "", text)
    problems = {code for code, pattern in _RULES.items() if re.search(pattern, text, re.I)}
    rows = list(_rows(facts))
    if presented is not None:
        visible = {r.id for r in evidence_rows(presented)}
        valid = {(r.asset,r.observed,r.metric,"%" if r.unit in ("fraction","percent_level") else r.unit,
                  Decimal(r.value)*(100 if r.unit=="fraction" else 1),r.period_kind,r.period_end,r.available_at) for r in evidence_rows(facts) if r.id in visible}
        dates = {(r[0],r[1]) for r in valid}
        rows = [r for r in rows if r in valid or (r[2]=="date" and (r[0],r[1]) in dates)]
    symbols = {row[0].upper() for row in rows if row[0]}
    for line in re.split(r"[;\n!?]|\.(?=\s)", text):
        line = re.sub(r"\b(?:VaR|ES)\s*95\s*%", lambda m: m[0][:2] if m[0].lower().startswith("es") else "VaR", line, flags=re.I)
        line = line.replace("(0–100)", "").replace("(0-100)", "")
        labels = list(_LABEL.finditer(line))
        tokens = list(_TOKEN.finditer(line))
        dates = [m["date"] for m in tokens if m["date"]]
        dates = ["-".join(reversed(d.split("."))) if "." in d else d for d in dates]
        assets = [m for m in re.finditer(r"(?<![\w:])[A-Z][A-Za-z0-9]*(?::[A-Za-z0-9._/-]+)+|\b[A-Z][A-Z0-9.]{1,15}\b", line)
                  if m[0].upper() in symbols or m[0] not in {"USD","HHI","VAR","ES","CVAR","AI","ETF","FRED","CPI","SEC","USA","PLN","EUR","GBP","ROA","ROE","EBIT","FCF","CFO","FY","TTM","EPS"}]
        # A fiscal year label is not an observational scalar. An unsupported
        # year or period label still invalidates the corresponding claim.
        fy_labels=list(re.finditer(r"(?i)\b(?:FY|rok(?:u)?(?: obrotow\w*)?|roczn\w* za)\s*(20\d{2})\b",line))
        for token in tokens:
            if any(m.start(1)==token.start() for m in fy_labels):
                if not any(r[5]=="annual" and r[6] and r[6][:4]==token["num"] for r in rows):
                    problems.add("unsupported_financial_period")
                continue
            prefix = line[:token.start()]
            # Bind in both directions inside the local claim. Unknown symbols
            # are NOT ignored, even when placed after the number.
            clause_start = max([0]+[m.end() for m in re.finditer(r",\s+|;|\boraz\b", prefix)])
            tail_clause = re.split(r",\s+|;|\boraz\b", line[token.end():], maxsplit=1)[0]
            clause_end = token.end()+len(tail_clause)
            local = [a[0].upper() for a in assets if a.start()>=clause_start and a.end()<=clause_end]
            prior = [a[0].upper() for a in assets if a.end()<=token.start()]
            owner = local[0] if len(set(local))==1 else None
            if len(set(local))>1:
                problems.add("ambiguous_asset")
            if not local and prior and re.search(r"\b(?:dla|w przypadku)\b",tail_clause,re.I):
                owner=prior[-1]
            pool = [row for row in rows if (row[0] or "").upper()==(owner or "")]
            if token["date"]:
                d = token["date"]
                iso = "-".join(reversed(d.split("."))) if "." in d else d
                if not any(row[1] == iso for row in (pool if owner else rows)):
                    problems.add("unsupported_date")
                continue
            if len(dates) == 1:
                pool = [row for row in pool if row[1] == dates[0]]
            left = [m for m in labels if clause_start<=m.start() and m.end()<=token.start()]
            field = left[-1].lastgroup if left else None
            tail = line[token.end():]
            suffix = _LABEL.match(tail.lstrip())
            if suffix:
                field = suffix.lastgroup
            unit = (token["unit"] or "").lower()
            if re.fullmatch(r"(?:pkt\.? *proc\.?|punkt\w* procentow\w*|p\.?p\.?)",unit):
                unit="pp"
            elif unit.startswith("proc"):
                unit = "%"
            if unit.startswith("punkt"):
                unit = "pkt"
            if re.match(r"usd\s*(?:/|na)",unit):
                unit="usd/share"
            if prefix.rstrip().endswith("$"):
                unit = "usd"
            clause = re.split(r"[,;:]|\boraz\b", prefix)[-1] + " " + re.split(r"[,;:]|\boraz\b",tail)[0][:30]
            if field in ("var_95", "es") and re.search(r"roczn|kwartaln|miesięczn|annual|monthly|w skali roku|per year", clause, re.I):
                problems.add("period")
            if field == "volatility" and re.search(r"dzienn|kwartaln|miesięczn|daily|monthly", clause, re.I):
                problems.add("period")
            if not field:
                # Shorthand is allowed only for a named price or named
                # macro series and only when no other metric is claimed.
                clean_prefix = re.sub(r"\s+", " ", prefix).strip()
                if owner and re.fullmatch(re.escape(owner)+r"\s*[:–-]?\s*\$?", clean_prefix,re.I):
                    field = "macro" if owner in _MACRO_CODES else "price_usd"
                else:
                    problems.add("unbound_metric")
            if field:
                pool = [row for row in pool if row[2] == field]
                financial_fields={"revenue","net_income","operating_income","operating_cash_flow","free_cash_flow",
                                  "operating_margin","gross_margin","net_margin","revenue_yoy","roa","roe","eps_diluted","fcf_margin","current_ratio","interest_coverage"}
                if field in financial_fields:
                    local_clause=line[clause_start:clause_end]
                    types=set()
                    if re.search(r"\bTTM\b|ostatni\w* dwanaście miesięcy|trailing twelve",local_clause,re.I):types.add("ttm")
                    if re.search(r"kwarta[łl]|quarter|\bQ[1-4]\b",local_clause,re.I):types.add("quarter")
                    if fy_labels or re.search(r"roczn|annual|\bFY\b",local_clause,re.I):types.add("annual")
                    if types:
                        if len(types)>1:problems.add("ambiguous_financial_period")
                        pool=[row for row in pool if row[5] in types]
                    years={m[1] for m in fy_labels if m.start()>=clause_start and m.end()<=clause_end}
                    if years:
                        pool=[row for row in pool if row[6] and row[6][:4] in years and row[5]=="annual"]
                    # Never match a bare fiscal quarter-number label without an
                    # explicit period end; the SEC fiscal year is issuer-specific.
                    if re.search(r"\bQ[1-4]\b",local_clause,re.I) and not dates:
                        problems.add("unverified_fiscal_quarter")
                    if (types or years) and not pool:problems.add("unsupported_financial_period")
                if not unit and field in _FIELDS and _FIELDS[field][0] == "pkt":
                    unit = "pkt"
            raw = token["num"].replace(",", ".").replace(" ", "")
            if len(raw) > 20 or not any(
                row[2] != "date" and row[3] == unit and _matches(row[4], Decimal(raw))
                for row in pool
            ):
                problems.add("unsupported_number")
    return sorted(problems)
