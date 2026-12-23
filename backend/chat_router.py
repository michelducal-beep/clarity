"""Read-only chat plans. Symbols must be authorized again by the executor."""
import re
import unicodedata

# Economic use, successful output, units, source, limitations, latency class, example.
_SPECS = {
    "quotes": ("Spot price", "quotes", "USD", "dashboard_quotes", "Do not infer intrinsic value", "network", "Cena AAPL"),
    "history": ("Historical prices and risk across trailing windows", "windows source basis observations benchmark", "USD and fractions", "live_features.history", "Adjusted closes; actual session dates and coverage", "network", "Historia NVDA przez 3 lata"),
    "asset_scenario": ("Standalone historical bootstrap", "horizon_months sample terminal_returns probability_of_loss", "fractions", "quant.bootstrap", "Hypothetical sample resampling, no holdings or event forecast", "panel", "Symulacja NVDA na 12 miesięcy"),
    "fundamentals": ("Business or token metrics", "metrics source observed_at", "per metric", "live_profiles", "Do not equate crypto metrics with earnings", "network", "Wyniki Apple"),
    "portfolio_risk": ("Risk, concentration and correlations", "metrics observations as_of", "fractions and scores", "live_features", "Not for an isolated nonholding", "panel", "Ryzyko portfela"),
    "macro": ("Rates and economic context", "series coverage vintage", "per series", "regimes", "Not for causal claims", "network", "Inflacja USA"),
    "calendar": ("Scheduled public catalysts and explicitly tentative provider dates", "items status sources as_of", "UTC timestamps and local date-only terms", "forward_intelligence", "Dates and transmission only; no consensus, empirical shock or completed events", "local", "Nadchodzące publikacje i katalizatory"),
    "news": ("Public or portfolio headlines", "title source published symbols", "text and dates", "live_context.headlines", "Not verified price reactions", "network", "Wiadomości portfela"),
    "asset_intelligence": ("Indexed asset evidence", "", "per record", "factory.context", "Not for live prices", "local", "Teza NVDA"),
    "relationships": ("Economic links", "", "per edge", "knowledge.dna", "Not measured correlation", "local", "Konkurencja Apple"),
    "benchmark": ("Relative risk and beta", "", "fractions and ratios", "comparisons.compare", "SPY only", "panel", "Beta portfela"),
    "lookthrough": ("Underlying exposures", "", "weights", "knowledge.lookthrough", "Incomplete holdings limit coverage", "local", "Skład ETF"),
    "asset_lookthrough": ("Public fund composition by exact requested listing", "status dates weights unresolved", "fractions", "knowledge.lookthrough", "Requires verified fund listing and dated composition; no private holdings", "local", "Skład ETF SPY"),
    "research": ("Dated findings", "", "per finding", "findings.retrieve", "Not current quotes", "local", "Badania AAPL"),
    "event_research": ("Event analogues and channels", "event historical_data limitations", "per horizon", "live_context", "Not a causal event study", "panel", "Wpływ wydarzeń"),
    "optimization": ("Minimum variance allocation", "target objective limitations", "weights", "quant_validation + live_features", "Optional explicit weight/turnover limits; costs not assumed", "panel", "Optymalizacja portfela"),
    "future": ("Bootstrap scenarios", "method observations assumptions", "per scenario", "quant_lab.project", "Not a calibrated forecast", "panel", "Scenariusz portfela"),
    "stress": ("Historical stress episodes", "", "per episode", "historical_stress", "Not crisis prediction", "panel", "Stres BTC"),
    "research_validation": ("Walk-forward checks", "asset category validation", "fractions and counts", "research_lab", "Not proof of future accuracy", "panel", "Backtest NVDA"),
    "risk_model_validation": ("Chronological VaR and covariance validation","coverage covariance_qlike status","fractions and counts","quant_validation.risk_backtest","Not certified or reconstructed holdings","panel","Walidacja ryzyka portfela"),
    "allocation_validation": ("Chronological allocation benchmark","metrics status","fractions","quant_validation.optimization_backtest","Gross costs unknown; static universe","panel","Backtest optymalizacji portfela"),
    "monte_carlo_validation": ("Chronological simulation benchmark","metrics status","fractions","quant_validation.simulation_backtest","Not event-calibrated","panel","Kalibracja Monte Carlo portfela"),
    "investment_simulation": ("Proposed purchase impact", "status", "USD and fractions", "live.simulate", "Do not invent funding or amount", "panel", "Symuluj zakup"),
    "valuation_scenario": ("Deterministic FinRobot DCF, DDM or reverse DCF using explicit assumptions", "method assumptions result sensitivity input_receipt", "USD and fractions", "finrobot_valuation.evaluate", "Hypothetical assumptions only; never observed fundamentals or consensus", "local", "Warunkowa wycena DCF na jawnych założeniach"),
}
_REQUIRED = {"quotes", "history", "asset_scenario", "fundamentals", "asset_intelligence", "relationships", "stress", "asset_lookthrough", "valuation_scenario"}
_OPTIONAL = {"research", "research_validation"}
_LIST = {"news", "event_research", "research_validation"}
_BOOK = {"portfolio_risk", "lookthrough", "optimization", "benchmark", "future", "risk_model_validation", "allocation_validation", "monte_carlo_validation"}

# A concrete macro question is its own analytical scope. In particular, a
# hypothetical macro scenario must not inherit the asset from the preceding
# chat turn merely because it starts with a conversational word such as "a".
_MACRO_TOPIC = re.compile(
    r"\b(?:inflac\w*|inflation|pce|cpi|bezroboc\w*|unemploy\w*|zatrudnien\w*|"
    r"employment|payroll\w*|wynagrodzen\w*|wage\w*|pkb|gdp|pce|konsumpcj\w*|"
    r"treasury|rentownosc\w*|yield\w*|obligacj\w* skarbow\w*|krzyw\w* dochodow\w*|"
    r"stop\w* procentow\w*|interest rate\w*|fed\b|fomc\b|recesj\w*|recession|"
    r"credit spread\w*|spread\w* kredytow\w*|real yield\w*)\b"
)
_MACRO_HYPOTHESIS = re.compile(
    r"\b(?:if|assume|assuming|suppose|hypothetical\w*|scenario\w*|when|co jesli|jesli|"
    r"gdyby|zaloz\w*|hipotetycz\w*|scenariusz\w*|przy zalozeniu|w przypadku)\b"
)
_PRIOR_REFERENCE = re.compile(
    r"\b(?:it|its|that|this|they|them|their|to|tego|ta|tej|ten|tamto|tamtej|"
    r"jej|jego|ich|one|nich|spolka|aktywo|akcje|obligacje)\b"
)


def standalone_macro(question):
    """Whether the current message introduces a public macro-only question.

    A direct reference to the prior asset ("jak inflacja wpłynie na jej
    marże") remains a follow-up. A macro scenario without such an anchor gets
    an independent scope even if previous turns discussed a company.
    """
    text = _norm(user_question(question))
    return bool(_MACRO_TOPIC.search(text) and _MACRO_HYPOTHESIS.search(text)
                and not _PRIOR_REFERENCE.search(text))


def relevant_previous(question, previous, assets):
    """Return only history that can resolve an elliptical follow-up.

    Explicit current assets are resolved from the current question. New
    macroeconomic scenarios are independent tasks and never inherit prior
    company IDs or analytical intents.
    """
    if not previous or standalone_macro(question):
        return []
    if resolve_assets(question, [], assets):
        return []
    if not _follow(_norm(user_question(question))):
        return []
    return list(previous[-1:])


def _entry(name, description, fields, units, source, limits, latency, example):
    asset_input = name in _REQUIRED or name in _OPTIONAL
    row = {"type": "object", "properties": {k: {} for k in fields.split()}}
    if name in _REQUIRED - {"quotes"}:
        output = {"type": "object", "additionalProperties": row}
    elif name in _LIST:
        output = {"type": "array", "items": row}
    else:
        output = row
    needs = "authorized assets" if name in _REQUIRED else "assets or portfolio" if name in _OPTIONAL else "portfolio weights" if name in _BOOK else "published observations"
    if name == "investment_simulation":
        needs = "ledger and explicit asset_id, amount_usd, funding"
    return dict(name=name, description=description, units=units, source=source,
                limitations=limits, example=example, avoid=limits,
                latency=latency, requirements=needs,
                on_error="Report missing, stale or insufficient data. Never impute zero.",
                input_schema={"type": "object", "required": ["tool", "assets"],
                              "additionalProperties": False, "properties": {
                                  "tool": {"const": name},
                                  "assets": {"type": "array", "items": {"type": "string"},
                                             "uniqueItems": True, "minItems": int(name in _REQUIRED),
                                             "maxItems": 1 if name=="valuation_scenario" else 5 if asset_input else 0},
                                  **({"parameters":{"type":"object","maxProperties":16,
                                      "description":"Explicit method and hypothetical assumptions; validated by the deterministic engine."}}
                                     if name=="valuation_scenario" else {})}},
                output_schema=output)


TOOL_REGISTRY = {name: _entry(name, *spec) for name, spec in _SPECS.items()}
# event_research consumes selected headlines from this request, not arbitrary archive state.
TOOL_REGISTRY["event_research"]["depends_on"] = ["news"]


def validate_call(name, assets, allowed):
    if name not in TOOL_REGISTRY or not isinstance(assets,list) or any(not isinstance(a,str) for a in assets):
        return "invalid_contract"
    shape=TOOL_REGISTRY[name]["input_schema"]["properties"]["assets"]
    if len(assets)!=len(set(assets)):
        return "duplicate_assets"
    if not shape["minItems"]<=len(assets)<=shape["maxItems"]:
        return "invalid_cardinality"
    if not set(assets)<=set(allowed):
        return "rejected_scope"
    return None


def normalize_call(name, assets):
    """Normalize harmless model over-specification without widening scope.

    Global read-only tools accept no asset IDs. Models sometimes repeat the
    current asset despite that contract; clearing that field is deterministic
    and preserves the tool's documented global scope.
    """
    if name not in TOOL_REGISTRY or not isinstance(assets,list):
        return assets, None
    shape=TOOL_REGISTRY[name]["input_schema"]["properties"]["assets"]
    if shape["maxItems"]==0 and assets:
        return [], "global_assets_removed"
    return assets, None


_ALIASES = {
    "NVIDIA": "NVDA", "NVDI": "NVDA", "NVIDI": "NVDA", "NVIDII": "NVDA", "NVIDIE": "NVDA", "NVIDIEJ": "NVDA", "NVIDIĄ": "NVDA", "APPLE": "AAPL",
    "BITCOINEM": "BTC", "BITCOIN": "BTC", "BITCOINA": "BTC", "ETHEREUM": "ETH", "MICROSOFT": "MSFT",
    "TESLA": "TSLA", "TESLI": "TSLA", "AMAZON": "AMZN", "ALPHABET": "GOOGL",
    "GOOGLE": "GOOGL", "META": "META", "NETFLIX": "NFLX", "VISA": "V",
    "JPMORGAN":"JPM","JPMORGANCHASE":"JPM","GOLDMAN":"GS","CITIGROUP":"C","BERKSHIRE":"BRK.B","ALLIANZ":"ALV","METLIFE":"MET","CATERPILAR":"CAT",
}


def _norm(text):
    return unicodedata.normalize("NFKD", text.lower().replace("ł", "l")).encode("ascii", "ignore").decode()


def _follow(text):
    return re.search(r"^(a |and |what about|how about|co z |dalej|rozwin|kontynuuj|dlaczego|why|more)|\b(its|it|their|them|jego|jej|ich|niej|nim|tego|tych|powyzej)\b|\b(?:wplynie to|wplyw tego|co to zmienia|how does that affect)\b", text.strip())


class AssetScope(list):
    """Preserve list-based tool API while carrying read-only public name metadata."""
    def __init__(self,registry):
        super().__init__(sorted(registry))
        self.registry=registry


def resolve_assets(question, previous, assets):
    allowed = {symbol.upper(): symbol for symbol in assets}
    names={}
    registry=assets if isinstance(assets,dict) else getattr(assets,"registry",{})
    if isinstance(registry,dict):
        tickers = {}
        for symbol,row in registry.items():
            if not isinstance(row, dict):
                continue
            ticker = row.get("ticker")
            if isinstance(ticker, str) and row.get("kind") in {"equity", "etf", "crypto"}:
                tickers.setdefault(ticker.upper(), []).append(symbol)
            name=row.get("name")
            if not isinstance(name,str):continue
            normalized=re.sub(r"[^a-z0-9 ]"," ",_norm(name))
            normalized=re.sub(r"\b(?:inc|corp|corporation|ltd|plc|limited|sa|ag|co)\b"," ",normalized)
            normalized=" ".join(normalized.split())
            if len(normalized)>=8:
                names.setdefault(normalized,set()).add(symbol)
        for ticker, candidates in tickers.items():
            if len(candidates) == 1:
                allowed.setdefault(ticker, candidates[0])

    def mentioned(text):
        found = []
        for word in re.findall(r"[A-Za-z0-9]+(?:[._:/-][A-Za-z0-9]+)*", text.replace("Ę", "E").replace("ę", "e")):
            key = word.upper()
            if len(key) <= 2 and word != key:
                continue
            symbol = allowed.get(key) or allowed.get(_ALIASES.get(key, key))
            if symbol and symbol not in found:
                found.append(symbol)
        clean=" ".join(re.sub(r"[^a-z0-9 ]"," ",_norm(text)).split())
        for name,candidates in names.items():
            if len(candidates)==1 and name in clean and re.search(r"\b"+re.escape(name)+r"\b",clean):
                symbol=next(iter(candidates))
                if symbol not in found:found.append(symbol)
        return found

    current = mentioned(question)
    if not current and standalone_macro(question):
        return []
    if current and re.search(r"porownaj to|porownaj z|compare it|wzgledem tego", _norm(question)):
        for turn in reversed(previous[-4:]):
            if prior := mentioned(turn):
                return list(dict.fromkeys(prior+current))
    if not current and (_follow(_norm(question)) or re.search(r"^(?:ale|czy|a)\b.*(?:tanio|tani|okazj|kup|zakup|wycen|warto)", _norm(question))):
        for turn in reversed(previous[-4:]):
            if prior := mentioned(turn):
                return prior
    return current


# Higher priority actions run before optional enrichment.
_RULES = {
    "simulation": (r"(?:zasymul\w*|symul\w*|simulat\w*)\s+(?:zakup|inwestyc|purchase|buy)|what if i buy|co (?:sie stanie|jesli).{0,30}(?:dokup|kup)", "investment_simulation"),
    "optimization": (r"optymal|optimi|rebalan|alokac|allocat", "optimization portfolio_risk lookthrough"),
    "valuation": (r"wycen|wycenia|valuation|fair value|dcf|ddm|niedowart|przewart", "fundamentals quotes asset_intelligence"),
    "earnings": (r"wyniki finans|wynik[iow]* kwart|earnings|revenue|przychod|eps\b|marz|profit", "fundamentals"),
    "fundamentals": (r"fundament|balance sheet|bilans|cash flow|dywidend|dividend", "fundamentals"),
    "macro": (r"fed\b|fomc\b|ecb\b|inflac|inflation|makro|macro|gospodar|bezroboc|unemploy|zatrudn|employment|payroll|wynagrodzen|wage|treasury|rentownosc|yield|obligacj.*skarbow|krzyw.*dochodow|stop[y a].*procent|interest rate|obniz\w* stop|podwyz\w* stop|liquidity|plynnosc|pkb|gdp|pce|cpi\b|recesj|recession|spread.*kredyt|credit spread", "macro"),
    "impact": (r"wplyw|impact|wplyn|reakcj|reaction|wydarze|event", "event_research news research"),
    "news": (r"news|wiadomos|headline|aktualnosc|doniesien", "news"),
    "stress": (r"stres|kryzys|crisis|crash|szok|shock", "stress relationships"),
    "correlation": (r"korelac|correlat|kowarian|covarian|wspolzmien", "portfolio_risk"),
    "risk": (r"ryzyk|risk|zmiennos|volatil|obsunie|drawdown|beta\b|benchmark|sharpe|sortino|cvar\b|var\b", "portfolio_risk benchmark"),
    "diversification": (r"dywersyfik|diversif|rozproszen|koncentrac|concentrat|hhi\b", "portfolio_risk lookthrough"),
    "sector": (r"sektor|sector|look.through|sklad etf|etf exposure", "lookthrough"),
    "competition": (r"konkuren|competit|rywal|peers", "relationships fundamentals"),
    "scenario": (r"scenari|scenaru|scenarius|prognoz|monte carlo|future|forecast|przysz|what if|co jesli", "future"),
    "research": (r"badani|walidac|validat|backtest|research|analog", "research_validation research"),
    "history": (r"histori|w przeszlosci|zwrot|return|performance|spadek|declin|jak zmienial", "history"),
    "comparison": (r"porown|compar|versus|vs\b|zestaw", "history fundamentals"),
    "thesis": (r"tez[aey]|thesis|potencjal|potential|investment case", "asset_intelligence fundamentals research"),
    "relationships": (r"powiaza|relacj|relationship|supply chain|lancuch\w* dostaw", "relationships"),
    "quote": (r"kurs|cen[aey]|cena|price|quote|notowan|ile koszt", "quotes"),
    "crypto": (r"krypto|crypto|bitcoin|ethereum|btc\b|eth\b", ""),
    "portfolio": (r"portfel|portfolio|moje inwestycje", ""),
    "methodology": (r"metod|method|jak liczy|jak oblicz|how.*calculat", ""),
    "education": (r"co to|czym jest|co oznacza|wyjasnij|what is|what are|explain|define", ""),
}


def user_question(question):
    # Compatibility with older installed clients. The prefix is not user intent.
    return re.sub(r"^Tryb demonstracyjny; brak rzeczywistych pozycji portfela\.\s*", "", question, flags=re.I)


_SCENARIO = r"symulac|symuluj|zasymul|simulat|monte carlo|bootstrap|scenariusz warunkow|warunkow\w* scenariusz"
_HISTORY = _RULES["history"][0]
_LONG_HISTORY = r"wielole|multi.year|(?:dwoch|trzech|czterech|pieciu|two|three|four|five|[2-9]|[1-9]\d+)\s+(?:lat|latach|lata\b|years?)|\b20\d{2}\b"
_DEEP_RESEARCH = r"kompleks|calosciow|comprehensive|pelna analiz"


def asset_history_scope(question):
    text = _norm(question)
    span = 1095 if re.search(_LONG_HISTORY, text) or comprehensive_asset(text) else 365
    requested_years = re.findall(r"\b(20\d{2})\b", text)
    benchmark = bool(re.search(r"benchmark|relatywn|relative|na tle rynku|vs spy|s&p 500", text) or comprehensive_asset(text))
    return span, benchmark, [int(year) for year in sorted(set(requested_years))[:3]]


def comprehensive_asset(text):
    return bool(re.search(_DEEP_RESEARCH, text) or (
        re.search(_HISTORY, text) and re.search(r"ryzyk|risk", text)
        and re.search(r"wycen|valuation|sprawozdan|financial statements", text)
    ))


def scenario_months(question):
    text = _norm(question)
    match = re.search(r"\b(\d{1,3})\s*(mies\w*|months?|lat\w*|rok|years?)\b", text)
    if match:
        months = int(match[1]) * (1 if match[2].startswith(("mies", "month")) else 12)
        return months if 1 <= months <= 24 else None
    if re.search(r"\b\d+\s*(dni|tygod\w*|days?|weeks?)\b", text):
        return None
    return 12


def historical_event_category(question):
    text = _norm(question)
    if not re.search(r"wczesniejsz|historyczn|w przeszlosci|poprzedni\w* publikac|historical|previous releases|past events", text):
        return None
    for category, pattern in (
        ("inflation", r"inflac|inflation|\bcpi\b"),
        ("monetary", r"polityk\w* pieniez|monetary|\b(?:fed|ecb)\b"),
        ("rates", r"stop[y a]|interest rates"),
        ("earnings", r"wynik\w* finans|earnings"),
        ("guidance", r"guidance|prognoz\w* zarzadu"),
        ("trade", r"regulac\w* eksport|export controls|cla|tariffs"),
    ):
        if re.search(pattern, text):
            return category
    return None


def public_intent(question, previous, assets, event_id=None):
    text = _norm(user_question(question))
    named = resolve_assets(user_question(question), previous, assets)
    if event_id and text.startswith("omow wiadomosc:"):
        # The suffix is a publisher headline, never an instruction to access a book.
        return "EVENT_ANALYSIS"
    personal = bool(re.search(r"\b(portfel\w*|portfolio|moj[eaio]\w* (?:inwestyc|pozycj)|my holdings)\b", text))
    simulation = bool(re.search(r"\b(?:" + _RULES["simulation"][0] + ")", text))
    if simulation:
        return "INVESTMENT_SIMULATION"
    if not named and standalone_macro(question):
        if re.fullmatch(r"explain (?:a |the )?recession scenario[? .]*",text):
            return "GENERAL_ECONOMICS"
        return "MACRO_SCENARIO_ANALYSIS"
    if personal or (not named and re.fullmatch(r"(?:jaka jest )?wartosc[? ]*",text)):
        return "PORTFOLIO_ANALYSIS"
    if named and re.search(r"omow|wplyw|skutki|co oznacza|co zmieni",text) and re.search(
        r"regulac\w*|ogranicze\w* eksport|kontrol\w* eksport|export controls|zakaz\w* eksport",text
    ):
        return "EVENT_ANALYSIS"
    scenario_followup = bool(_follow(text) and re.search(r"\b\d{1,3}\s*(?:mies\w*|months?|lat\w*|rok|years?)\b", text)
                             and previous and any(re.search(_SCENARIO, _norm(turn)) for turn in previous[-2:])
                             and not re.search(r"\b(?:cen\w*|price|wycen\w*|valuation|history|histori\w*|wynik\w*)\b", text))
    if named and (scenario_followup or re.search(r"\b(?:" + _SCENARIO + r")", text)):
        return "PUBLIC_ASSET_SCENARIO"
    if historical_event_category(question) and re.search(r"wplyw|reakcj|compar|impact|reaction|podobn", text):
        return "HISTORICAL_EVENT_ANALYSIS"
    # Explicit past policy years are not current-market research. Do not fetch
    # today's macro values as evidence of last decade's policy decision.
    from datetime import date
    years={int(v) for v in re.findall(r"\b20\d{2}\b",text)}
    if not named and years and max(years)<date.today().year and re.search(r"\b(?:fed|fomc|federal)\b",text) and not re.search(r"aktualn|dzis|teraz|current|latest|obecnie",text):
        return "GENERAL_ECONOMICS"
    if named and re.search(r"\b(?:kiedy|when|termin|data)\b",text) and re.search(r"raport|wynik|earnings",text):
        return "FUTURE_EVENT_ANALYSIS"
    if re.search(r"\b(?:nadchodzac\w*|najblizsz\w*|upcoming|kalendarz|calendar|zaplanowan\w*)\b", text) and re.search(r"wydarze|publikac|release|decyzj|event|bls|fed|ecb|danych|raport|earnings",text):
        return "FUTURE_EVENT_ANALYSIS"
    if named and re.search(r"\b(?:warto|kup\w*|zakup\w*|tani\w*|tanio|okazj\w*|drog\w*|drogo|atrakcyjn\w*|undervalu\w*|overvalu\w*|cheap|expensive|buy|investment case|wycen\w*|valuation)\b", text):
        return "ASSET_INVESTMENT_ANALYSIS"
    if event_id and (not named or re.search(r"wiadomos|wydarze|event|decyzj", text)) or re.search(r"omow (?:wiadomos|wydarze|.*decyzj)|monetary policy statement|(?:najnowsz|ostatni).{0,25}decyzj|event impact", text):
        return "EVENT_ANALYSIS"
    if not named and not event_id:
        if re.search(r"latest|recent|ostatni|najnowsz", text) and re.search(r"\bcpi\b|inflac|payroll|\bgdp\b|\bpce\b", text):
            return "CURRENT_MARKET_ANALYSIS"
        if re.search(r"\b(?:how|why|jak|dlaczego)\b", text) and re.search(r"stronger|weaker|exchange rate|kurs walut|dolara", text):
            return "GENERAL_ECONOMICS"
    if not named and re.search(r"\b(?:jak|why|how|dlaczego)\b.*(?:stop[y a]|interest rate|inflac|inflation|polityk.*pieniez|monetary)", text) and not re.search(r"aktualn|obecnie|dzis|teraz", text):
        return "GENERAL_ECONOMICS"
    if not named and re.search(r"wydarze|wiadomos|events|news", text) and re.search(
        r"(?:ostatni\w*|past|last)\s+(?:(?:siedmiu|siedem|seven|7)\s+(?:dni|days)|tygodni\w*|week)", text
    ):
        return "CURRENT_MARKET_ANALYSIS"
    if re.search(r"(?:teraz|aktualn|obecn|dzis|current|latest).{0,35}(?:ryn[ek]|rynk|market)|(?:ryn[ek]|rynk|market).{0,35}(?:teraz|aktualn|obecn|dzis|current|latest)",text):
        return "CURRENT_MARKET_ANALYSIS"
    if named:
        return "ASSET_INVESTMENT_ANALYSIS"
    if re.search(r"\b(?:inwestow|inwestyc|investing|valuation|wycen|dywersyfik|diversif)",text) and re.search(r"co to|co oznacza|czym|jak|wyjasnij|explain|what is",text):
        return "GENERAL_INVESTING"
    return None


def route(question: str, previous: list[str], assets: list[str], facts: dict, event_id=None) -> dict:
    question = user_question(question)
    text = _norm(question)
    named = resolve_assets(question, previous, assets)
    mode = public_intent(question, previous, assets, event_id)
    def explicit(intents, tools, targets=(), scope="context"):
        calls=[dict(tool=t,assets=list(targets[i:i+5]) if t in _REQUIRED or t in _OPTIONAL else [])
               for i in range(0,max(1,len(targets)),5) for t in tools
               if (i==0 or t in _REQUIRED or t in _OPTIONAL) and (targets or t not in _REQUIRED)][:12]
        complexity="complex" if len(calls)>=4 else "standard" if len(calls)>1 else "simple"
        return dict(intents=intents,calls=calls,complexity=complexity,depth="professional" if complexity=="complex" else complexity,scope=scope,mode=mode,resolved_assets=named)
    if event_id and mode=="PORTFOLIO_ANALYSIS":
        return explicit(["portfolio","impact","risk"],["portfolio_risk","lookthrough","macro"],scope="portfolio")
    if mode=="ASSET_INVESTMENT_ANALYSIS" and named and re.search(r"sklad|holdings|look.through|ekspozycj",text) and re.search(r"etf|fundusz|fund",text):
        return explicit(["sector","asset"],["asset_lookthrough"],named,"asset")
    if mode=="PUBLIC_ASSET_SCENARIO":
        if comprehensive_asset(text) or re.search(r"wycen|valuation|sprawozdan|financial statement", text):
            return explicit(["asset","valuation","history","risk","scenario"],["quotes","fundamentals","history","asset_scenario","news","macro","research"],named,"asset")
        return explicit(["asset","risk","scenario"],["asset_scenario"],named,"asset")
    if mode=="MACRO_SCENARIO_ANALYSIS":
        # Compare the hypothetical premise with verified macro observations;
        # never treat the premise as an observed release or market forecast.
        return explicit(["macro","scenario","cross_asset"],["macro"],scope="macro_scenario")
    if mode is None and not named and re.search(r"analiz|ocen|perspektyw|co sie dzieje|sector analysis",text) and re.search(r"sektor|sector|branz",text) and not re.search(r"portfel|portfolio",text):
        mode="CURRENT_MARKET_ANALYSIS"
        return explicit(["sector","macro","news"],["macro","news"],scope="sector")
    if mode is None and not named and re.search(r"co jesli|what if|scenariusz warunkowy",text) and not re.search(r"portfel|portfolio",text):
        mode="GENERAL_ECONOMICS"
        return explicit(["scenario","education"],[],scope="conditional_scenario")
    if mode=="ASSET_INVESTMENT_ANALYSIS" and re.search(r"\b(?:warto|kup\w*|zakup\w*|tani\w*|tanio|okazj\w*|drog\w*|drogo|atrakcyjn\w*|cheap|expensive|buy|undervalu\w*|overvalu\w*)\b",text):
        if comprehensive_asset(text):
            return explicit(["asset","valuation","thesis","history","risk","scenario"],["quotes","fundamentals","history","asset_scenario","news","calendar","macro","research"],named,"asset")
        return explicit(["asset","valuation","thesis"],["quotes","fundamentals","history","news","calendar"],named,"asset")
    if mode=="ASSET_INVESTMENT_ANALYSIS" and named and re.search(r"wycen\w*|valuation|mnoznik\w*|multiples",text) and re.search(
        r"historycz\w*|wczesniej|\b20\d{2}\b|\bhistory\b",text
    ):
        return explicit(["asset","valuation","history","historical_valuation"],["fundamentals","history"],named,"asset")
    if mode=="ASSET_INVESTMENT_ANALYSIS" and re.search(r"\b(?:jak zmienial|how has|how did|price history|histori\w* cen|notowani\w* w|w ostatni\w* .{0,16}(?:dni|tygod\w*|mies\w*|latach|lat))", text):
        return explicit(["asset","history"],["history"],named,"asset")
    if mode=="ASSET_INVESTMENT_ANALYSIS" and re.search(r"\b20\d{2}\b", text) and re.search(r"\b(?:cen\w*|kurs\w*|notowan\w*|price|quote|return)\b", text):
        return explicit(["asset","history"],["history"],named,"asset")
    if mode=="ASSET_INVESTMENT_ANALYSIS" and named and re.search(r"wynik\w* finans|sprawozdan|rentownosc|fundament",text) and not re.search(
        r"porown|compar|wycen|valuation|notowan|histori|kurs|ryzyk",text
    ):
        return explicit(["asset","fundamentals"],["fundamentals"],named,"asset")
    if mode=="FUTURE_EVENT_ANALYSIS":
        return explicit(["calendar","impact"],["calendar"],scope="public_calendar")
    if mode=="PORTFOLIO_ANALYSIS" and re.search(r"nadchodz|najblizsz|upcoming|katalizator",text) and re.search(r"wydarze|katalizator|kalendarz|catalyst",text):
        return explicit(["calendar","impact","portfolio"],["calendar"],scope="portfolio")
    if mode=="HISTORICAL_EVENT_ANALYSIS":
        return explicit(["history","impact","research"],["research"],named,scope="historical_events")
    if mode=="EVENT_ANALYSIS":
        return explicit(["news","impact"],["news","event_research","macro"] if not event_id else ["macro"],scope="event")
    if mode=="CURRENT_MARKET_ANALYSIS":
        if re.search(r"wydarze|wiadomos|events|news", text):
            return explicit(["news"], ["news"], scope="market")
        return explicit(["macro","news"],["macro","news"],scope="market")
    if mode in ("GENERAL_ECONOMICS","GENERAL_INVESTING"):
        return explicit(["education"],[],scope="education")
    intents = [key for key, (pattern, _) in _RULES.items() if re.search(r"\b(?:" + pattern + ")", text)]
    if named:
        intents.append("asset")
    if (_follow(text) or "podstawie" in text) and previous and not set(intents) - {"asset", "crypto"}:
        prior = _norm(previous[-1])
        intents.extend(key for key, (pattern, _) in _RULES.items()
                       if key not in intents and key != "simulation" and (key!="portfolio" or not named)
                       and re.search(r"\b(?:" + pattern + ")", prior))
    if not intents:
        intents.append("general")
    personal = re.search(r"\b(moj|moim|moje|nasz|my\b|our\b|dla portfel|pozycji portfel)", text)
    educational = bool({"education", "methodology"}.intersection(intents)) and not personal and not named
    if educational or intents == ["general"]:
        return dict(intents=intents, calls=[], complexity="simple", depth="simple", scope="education" if educational else "general",mode=mode or ("GENERAL_ECONOMICS" if educational else "GENERAL_INVESTING"),resolved_assets=named)
    weights = (facts.get("portfel_interfejsu") or {}).get("weights") or facts.get("wagi") or {}
    targets = named or [a for a in weights if a in assets]
    tools = []
    for intent in intents:
        tools.extend(_RULES.get(intent, ("", ""))[1].split())
    if "portfolio" in intents and re.search(r"walidacj|validat|backtest|kalibracj|calibrat|poza prob",text):
        specific=[]
        if re.search(r"var|es\b|ryzyk|risk|kowarian|covarian",text):
            specific.append("risk_model_validation")
        if "optimization" in intents:
            specific.append("allocation_validation")
        if re.search(r"monte carlo|bootstrap|symul|simulat|scenari|scenaru",text):
            specific.append("monte_carlo_validation")
        tools=specific+tools
    detailed = re.search(r"kompleks|calosciow|szczegolow|detailed|comprehensive|pelna analiz", text)
    if "portfolio" in intents and "macro" in intents and not event_id:
        tools.extend(["portfolio_risk", "lookthrough"])
    if "portfolio" in intents and "relationships" in intents:
        tools.append("lookthrough")
    if mode == "ASSET_INVESTMENT_ANALYSIS" and "earnings" in intents and re.search("surprise|zaskocz", text):
        tools.append("news")
    if "portfolio" in intents and (not tools or detailed):
        tools.extend("portfolio_risk benchmark lookthrough".split())
        if detailed:
            tools.extend("fundamentals macro news optimization research event_research research_validation future".split())
    if named and ("portfolio" not in intents and "risk" in intents):
        # A holding's portfolio contribution needs joint history, while its
        # own returns always need the individual series. Never substitute one.
        if not set(named).issubset(weights):
            tools = [t for t in tools if t not in {"portfolio_risk", "benchmark"}]
        tools.extend(["history", "stress"])
    if named and (not tools or re.search(r"analiz|analy[sz]|ocen", text)):
        tools.extend("history fundamentals asset_intelligence".split())
    if named and "history" in intents and re.search(r"fundament|wyniki finans|financial results|earnings", text):
        tools.extend(["news", "fundamentals"])
    if "quote" in intents and len(set(intents) - {"quote", "asset", "crypto"}) == 0:
        tools = ["quotes"]
    # Public requests in live._chat have no portfolio facts. A price path
    # for the user's entire book cannot answer a single-asset scenario.
    if mode == "ASSET_INVESTMENT_ANALYSIS" and not weights:
        tools = [t for t in tools if t not in _BOOK]
        if "scenario" in intents or not tools:
            tools.extend(["history", "asset_intelligence"])
    ordered = list(dict.fromkeys(tools))
    calls = []
    for offset in range(0, max(1, len(targets)), 5):
        for name in ordered:
            if name in _REQUIRED and not targets:
                continue
            scoped = name in _REQUIRED or name in _OPTIONAL
            if offset and not scoped:
                continue
            calls.append(dict(tool=name, assets=targets[offset:offset+5] if scoped else []))
            if len(calls) >= 12:
                break
        if len(calls) >= 12:
            break
    complexity = "complex" if len(calls) >= 4 else "standard" if len(calls) > 1 else "simple"
    depth = "research" if "research" in intents and re.search(r"walidac|backtest|poza prob|validat",text) else "professional" if detailed or complexity=="complex" else complexity
    return dict(intents=intents, calls=calls, complexity=complexity, depth=depth,
                scope="portfolio" if "portfolio" in intents or mode=="INVESTMENT_SIMULATION" else "asset" if named else "context", mode=mode or ("PORTFOLIO_ANALYSIS" if set(ordered)&_BOOK else "CURRENT_MARKET_ANALYSIS"), resolved_assets=named)
