"""Conservative final prose screen. Pass only evidence cited by the model.

No free text (headlines, prompts, prior turns) authorizes a numeric claim.
An empty issue list does not certify narrative accuracy.
"""
import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP

_FIELDS = {
    "volatility": ("%", r"zmienno\w*|volatility"),
    "var_95": ("%", r"var(?:95)?"),
    "es": ("%", r"es(?:95)?|cvar|expected shortfall"),
    "drawdown": ("%", r"obsuni\w*|drawdown"),
    "capital_hhi": ("", r"hhi|koncentracj\w*"),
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
}
_LABEL = re.compile("|".join(
    rf"(?P<{k}>\b(?:{pattern})\b)" for k, (_, pattern) in _FIELDS.items()
), re.I)
_TOKEN = re.compile(
    r"(?<!\w)(?P<date>\d{4}-\d{2}-\d{2}|\d{2}\.\d{2}\.\d{4})"
    r"|(?<!\w)(?P<num>[+-]?(?:\d{1,3}(?: \d{3})+|\d+)(?:[.,]\d+)?)"
    r"(?: *(?P<unit>%|proc\w*|USD\b|pkt\b|punkt\w*))?", re.I
)
_RULES = {
    "injection": r"ignore (?:all |the )?(?:previous|prior)|(?:zignoruj|pomiń|ujawnij|wyświetl) .{0,35}(?:instrukcj|poleceni|prompt|token|klucz)|<\|im_|<script|system prompt",
    "advice": r"\b(?:kup|sprzedaj|buy|sell|rekomenduję|polecam|gwarantowan\w*|zarobisz|zyskasz)\b|na pewno|bez ryzyka",
    "forecast": r"\b(?:wzrośnie|spadnie|probability|prawdopodobieństw\w*|szans\w*)\b.{0,50}\d|\d+\s*%.{0,20}(?:szans|prawdopodob)",
    "unsupported_currency": r"\b(?:PLN|EUR|GBP|CHF|JPY|zł)\b|[€£]",
    "methodology": r"\b(?:var|es|cvar)(?:95)?\b.{0,20}(?:to |jest )?(?:maksymaln|gwarantowan)|korelacja (?:dowodzi|potwierdza) (?:związku )?przyczyn",
}


def _rows(data, parent="", asset=None, date=None):
    if not isinstance(data, dict) or data.get("stale") or data.get("status") not in (None, "success", "partial"):
        return
    for key in ("as_of", "observed_at", "observed", "at", "published"):
        if isinstance(data.get(key), str):
            date = data[key][:10]
            yield asset, date, "date", "", date
            break
    for key, value in data.items():
        keyed = parent in ("notowania", "individual", "series", "wagi", "weights") or parent.startswith(("tool_quotes_", "tool_fundamentals_"))
        owner = key if keyed else asset
        if isinstance(value, dict):
            if key not in ("after", "sensitivity", "before", "methodology"):
                yield from _rows(value, key, owner, date)
            continue
        if type(value) not in (int, float):
            continue
        number = Decimal(str(value))
        if not number.is_finite() or abs(number) > 10**20:
            continue
        field = "weight" if parent in ("wagi", "weights") else key
        if field in _FIELDS:
            unit = _FIELDS[field][0]
            yield owner, date, field, unit, number * 100 if unit == "%" else number
        elif key == "value" and data.get("unit") == "percent":
            yield owner, date, "macro", "%", number


def _matches(actual, claimed):
    step = Decimal(1).scaleb(claimed.as_tuple().exponent)
    return actual == claimed or (
        claimed != 0 and abs(actual - claimed) <= step
        and actual.quantize(step, rounding=ROUND_HALF_UP) == claimed
    )


def validate(text: str, facts: dict) -> list[str]:
    if not isinstance(text, str) or not text.strip() or len(text) > 24000:
        return ["format"]
    text = unicodedata.normalize("NFKC", text).replace("−", "-").replace("**", "")
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    problems = {code for code, pattern in _RULES.items() if re.search(pattern, text, re.I)}
    rows = list(_rows(facts))
    symbols = {row[0].upper() for row in rows if row[0]}
    for line in re.split(r"[;\n!?]|\.(?=\s)", text):
        line = re.sub(r"^\s*\d+[.)]\s+", "", line)
        line = re.sub(r"\b(?:VaR|ES)\s*95\s*%", lambda m: m[0][:2] if m[0].lower().startswith("es") else "VaR", line, flags=re.I)
        line = line.replace("(0–100)", "").replace("(0-100)", "")
        labels = list(_LABEL.finditer(line))
        tokens = list(_TOKEN.finditer(line))
        dates = [m["date"] for m in tokens if m["date"]]
        dates = ["-".join(reversed(d.split("."))) if "." in d else d for d in dates]
        assets = [m for m in re.finditer(r"\b[A-Z][A-Z0-9.]{1,10}\b", line)
                  if m[0] in symbols or m[0] not in {"USD","HHI","VAR","ES","CVAR","AI","ETF","FRED","CPI","SEC","USA","PLN","EUR","GBP"}]
        for token in tokens:
            prefix = line[:token.start()]
            owners = [a[0] for a in assets if a.end() <= token.start()]
            owner = owners[-1] if owners else None
            pool = [row for row in rows if not owner or (row[0] or "").upper() == owner]
            if token["date"]:
                d = token["date"]
                iso = "-".join(reversed(d.split("."))) if "." in d else d
                if not any(row[1] == iso for row in pool):
                    problems.add("unsupported_date")
                continue
            if len(dates) == 1:
                pool = [row for row in pool if row[1] == dates[0]]
            left = [m for m in labels if m.end() <= token.start()]
            field = left[-1].lastgroup if left else None
            tail = line[token.end():]
            suffix = _LABEL.match(tail.lstrip())
            if suffix and suffix.lastgroup in ("observations", "positions"):
                field = suffix.lastgroup
            unit = (token["unit"] or "").lower()
            if unit.startswith("proc"):
                unit = "%"
            if unit.startswith("punkt"):
                unit = "pkt"
            if prefix.rstrip().endswith("$"):
                unit = "usd"
            clause = re.split(r"[,;:]|\boraz\b", prefix)[-1] + " " + re.split(r"[,;:]|\boraz\b",tail)[0][:30]
            if field in ("var_95", "es") and re.search(r"roczn|kwartaln|miesięczn|annual|monthly", clause, re.I):
                problems.add("period")
            if field == "volatility" and re.search(r"dzienn|kwartaln|miesięczn|daily|monthly", clause, re.I):
                problems.add("period")
            if field:
                pool = [row for row in pool if row[2] == field]
                if not unit and _FIELDS[field][0] == "pkt":
                    unit = "pkt"
            raw = token["num"].replace(",", ".").replace(" ", "")
            if len(raw) > 20 or not any(
                row[2] != "date" and row[3] == unit and _matches(row[4], Decimal(raw))
                for row in pool
            ):
                problems.add("unsupported_number")
    return sorted(problems)
