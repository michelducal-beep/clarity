"""Reviewed-in-code methodology notes, isolated from runtime evidence and user input."""
from copy import deepcopy
import json
import re
import unicodedata
from collections import Counter
from math import log

VERSION = "clarity-methods-2026-12-20.1"


def _note(domain, title, intent, tool, terms, method, question, evidence, analysis, error, check):
    return dict(
        title=title, author="Clarity", source="backend/chat_library.py#" + domain,
        date="2026-12-16", basis="Opracowanie własne Clarity", domain=domain,
        scope=intent, limitations=error, methodology=method, terms=terms,
        example=dict(question=question, intent=intent, required_tools=tool.split(),
                     input_evidence=evidence, analytical_methodology=method,
                     expected_analysis=analysis, expected_evidence_usage=check,
                     common_errors=error, validation_criteria=[check, "Oddziel przykład od faktów użytkownika."]),
    )


# All examples below are hypothetical. Only registered Clarity tools can be named.
NOTES = (
    _note("micro", "Siła cenowa", "sector", "fundamentals research",
          "konkurenc przewag pricing popyt elastyczn sektor wolumen",
          "Oddziel cenę, wolumen i zmianę miksu produktów.",
          "Czy firma ma siłę cenową?", "Cena +10%, wolumen −10%, jeden produkt.",
          "Sprzedaż spada o 1%. Sprawdź reakcję konkurencji.",
          "Jedna obserwacja nie identyfikuje elastyczności.", "Porównaj przychód względny 1,10 × 0,90."),
    _note("macro", "Inflacja i siła nabywcza", "macro", "macro history",
          "inflac makro cpi inflat realn deflac",
          "Podziel czynnik nominalnego wzrostu przez wzrost cen.",
          "Czy wzrosła siła nabywcza?", "Rocznie zwrot 5%, CPI 5%.",
          "Realny zwrot przed kosztami wynosi zero.",
          "CPI nie musi odpowiadać wydatkom inwestora.", "Zgodność waluty, okresu i dat publikacji."),
    _note("corporate", "Zdolność obsługi długu", "debt", "fundamentals",
          "zadluz dlug odset debt leverage kredyt",
          "Zestaw EBIT z kosztami odsetkowymi i terminami zapadalności.",
          "Czy dług jest bezpieczny?", "EBIT 60, odsetki 20 mln USD za rok.",
          "Pokrycie 3×. Brak harmonogramu spłat ogranicza ocenę płynności.",
          "EBIT nie jest gotówką.", "Sprawdź ten sam okres i dodatnie koszty odsetek."),
    _note("equity", "Wzrost a rentowność", "earnings", "fundamentals",
          "marz revenue wzrost przychod earnings raport wynik fundamental spolk",
          "Porównaj tempo sprzedaży z marżą operacyjną i konsensusem, jeśli istnieje.",
          "Czy wzrost poprawił rentowność?", "Sprzedaż 100→120, EBIT 20→18 mln USD rok do roku.",
          "Sprzedaż rośnie o 20%, ale marża spada z 20% do 15%.",
          "Bez konsensusu nie oceniaj zaskoczenia.", "Rozróżnij −5 pkt proc. i zmianę względną."),
    _note("statements", "Jakość zysku", "fundamentals", "fundamentals",
          "zysk jakosc cash przeplyw operacyjn cfo fcf",
          "Uzgodnij wynik netto z przepływami operacyjnymi i kapitałem obrotowym.",
          "Czy wynik ma pokrycie w gotówce?", "Zysk netto 50, CFO 30 mln PLN za rok.",
          "CFO pokrywa 60% zysku. Sprawdź wzrost należności.",
          "Jednorazowy odpływ nie dowodzi manipulacji.", "Zweryfikuj okres, znak i skalę kwot."),
    _note("pricing", "Wrażliwość rynkowa", "benchmark", "benchmark",
          "beta alfa alpha aktyw benchmark spy",
          "Beta to kowariancja z rynkiem podzielona przez wariancję rynku.",
          "Jak czytać betę?", "Beta 1,2 względem szerokiego indeksu.",
          "Historyczna wrażliwość przekracza jednostkową. Sprawdź dopasowanie indeksu.",
          "Beta nie prognozuje zwrotu.", "Wspólne daty, waluta i niezerowa wariancja."),
    _note("portfolio", "Koncentracja kapitału", "portfolio_risk", "portfolio_risk lookthrough",
          "portfel portfolio koncentrac dywersyfik hhi diversification etf wag",
          "Porównaj HHI z wkładami w ryzyko oraz składem ETF.",
          "Czy dwie pozycje wystarczą?", "Wagi 80% i 20%.",
          "HHI wynosi 0,68. Pierwsza pozycja dominuje kapitał.",
          "Bez kowariancji nie ustalisz wkładu w ryzyko.", "Zweryfikuj sumę kwadratów wag i pokrycie ETF."),
    _note("behavior", "Awersja do strat", "behavior", "stress research",
          "panik strach behaw emocj sentyment stress presj psychol",
          "Oddziel obserwowaną skalę spadków od hipotez o motywacji.",
          "Czy trwa panika?", "Wysoka presja cenowa bez danych o przepływach.",
          "Możliwa jest też mechaniczna redukcja ekspozycji.",
          "Ceny nie ujawniają intencji.", "Nazwij źródło proxy i konkurencyjne wyjaśnienie."),
    _note("risk", "Ogon strat", "risk", "portfolio_risk stress",
          "ryzyk risk var cvar sharpe sortino obsunie zmienn strata",
          "Porównaj próg VaR ze średnią skrajnych strat ES w tym samym horyzoncie.",
          "Czy VaR ogranicza stratę?", "Dzienny VaR 95% równy 2%, ES 3%.",
          "Najgorsze sesje przynoszą średnio większą stratę niż próg.",
          "Żadna z miar nie ogranicza straty.", "Podaj horyzont i konwencję znaku."),
    _note("quant", "Zależności zwrotów", "correlation", "portfolio_risk",
          "korelac kowarianc correlation covariance zalezn",
          "Kowariancja to korelacja razy oba odchylenia standardowe.",
          "Czy korelacja określa ryzyko?", "Korelacja 0,5, zmienności roczne 10% i 20%.",
          "Kowariancja wynosi 0,01 w skali rocznej. Potrzebne są też wagi.",
          "Korelacja może zmieniać się w stresie.", "Nie mieszaj procentów z ułamkami."),
    _note("bonds", "Ryzyko stopy procentowej", "fixed_income", "macro research",
          "obligac duration rentownosc bond kupon yield",
          "Przybliż zmianę ceny przez ujemną duration zmodyfikowaną razy zmianę rentowności.",
          "Jaka jest wrażliwość obligacji?", "Duration zmodyfikowana 4 lata, rentowność +25 pb.",
          "Przybliżona zmiana ceny −1%, pomijając wypukłość.",
          "Duże lub nierównoległe ruchy wymagają pełnej wyceny.", "25 pb odpowiada 0,0025."),
    _note("crypto", "Podaż tokenów", "crypto", "fundamentals quotes",
          "bitcoin btc ethereum eth krypto crypto token blockchain",
          "Rozdziel podaż w obiegu, rozwodnienie i płynność.",
          "Czy kapitalizacja mierzy płynność?", "Cena 2 USD, podaż w obiegu 5 mln.",
          "Kapitalizacja 10 mln USD. Brak głębokości rynku.",
          "Aktywność sieci nie stanowi przychodu posiadacza.", "Cena i podaż z tej samej chwili."),
    _note("monetary", "Transmisja polityki pieniężnej", "monetary", "macro news",
          "fed ecb nbp stop pieniez monetar bank central",
          "Porównaj decyzję z oczekiwaniami, oddziel koszt finansowania od sygnału popytu.",
          "Czy obniżka wspiera akcje?", "Cięcie stóp, konsensus niedostępny.",
          "Tańszy kredyt może pomóc, lecz obniżka może sygnalizować słabszy popyt.",
          "Bez oczekiwań nie znasz zaskoczenia.", "Zweryfikuj moment komunikatu."),
    _note("cycle", "Faza cyklu", "cycle", "macro research",
          "cykl reces pkb gdp bezroboc gospodark koniunkt",
          "Porównaj aktywność, zatrudnienie i ceny w wersjach dostępnych w dniu oceny.",
          "Czy zaczęła się recesja?", "Spadek produkcji przy stabilnym zatrudnieniu.",
          "Sygnały są mieszane. Sprawdź szerokość spowolnienia.",
          "Dane mogą podlegać rewizjom.", "Nie stosuj późniejszych rewizji w teście historycznym."),
    _note("valuation", "Wycena scenariuszowa", "valuation", "fundamentals quotes",
          "dcf ddm wacc wycen wartosc valuation mnoznik multiples ttm ebitda",
          "Cena nominalna ani spadek kursu nie dowodzą niedowartościowania. Porównaj mnożnik z zyskami, przepływami, wzrostem i ryzykiem; użyj zgodnych okresów i jednostki akcji. DCF wymaga jawnych przepływów, WACC i wzrostu końcowego poniżej WACC. Uzgodnij EV z kapitałem i liczbą akcji.",
          "Czy EV to kapitał własny?", "EV 100, dług netto 30 mln USD, brak innych korekt.",
          "Kapitał 70 mln USD. Brak liczby akcji wyklucza wynik na akcję.",
          "Scenariusz nie potwierdza ceny godziwej.", "Uzgodnij walutę, okres TTM i datę bilansu."),
    _note("events", "Reakcja po informacji", "event_research", "news event_research",
          "news wiadomosc wydarzen event wplyw reakc analog ekspozycj",
          "Porównaj zwrot aktywa z benchmarkiem w tym samym oknie po publikacji.",
          "Czy wiadomość spowodowała wzrost?", "W sesji aktywo +4%, indeks +3%.",
          "Prosta nadwyżka 1 pkt proc. Inne wiadomości mogły mieć wpływ.",
          "Następstwo czasowe nie dowodzi przyczyny.", "Sprawdź godzinę publikacji i jednoczesne zdarzenia."),
    _note("statistics", "Walidacja modeli", "research_validation", "research_validation",
          "walidac statyst backtest probk prognoz model rmse kalibrac",
          "Porównaj model z prostą bazą poza próbą, zachowując kolejność czasu.",
          "Czy wynik jest wiarygodny?", "Trafione 3 z 4 niezależnych kierunków.",
          "Trafność 75%, ale próba jest bardzo mała.",
          "Trafność nie mierzy zysku.", "Podaj licznik, mianownik i ograniczenia próby."),
    _note("allocation", "Zmiana alokacji", "optimization", "optimization investment_simulation",
          "optymaliz alokac symulac inwestyc zakup dokup rebalanc",
          "Porównaj oba warianty na identycznych datach i określ źródło finansowania.",
          "Czy zmiana poprawia portfel?", "Zmienność 15% przed i 13% po na próbie uczącej.",
          "Spadek o 2 pkt proc. Sprawdź koszty i koncentrację.",
          "Wynik w próbie nie uzasadnia transakcji.", "Oddziel dopłatę od przesunięcia środków."),
)


def _words(text):
    plain = unicodedata.normalize("NFKD", text.lower().replace("ł", "l"))
    return set(re.findall("[a-z0-9]+", plain.encode("ascii", "ignore").decode()))


_FREQ = Counter(tool for note in NOTES for tool in note["example"]["required_tools"])


# Controlled bilingual domain vocabulary, not embeddings or a learned model.
# Prefixes of at least four characters accommodate inflection. Short terms
# match exactly to avoid collisions such as ES / estimates or beta / Betamax.
_ALIGNED = {
    "micro":"pricing elasticity price competition marketshare wolumen rabat miks elastycz popyt przerzuc markup koszt surowc konkurenc produkt sprzedaw klient",
    "macro":"inflac inflation cpi deflac purchasing power nominal realn real return pieniadz koszyk konsump dochod place ceny koszt zycia",
    "corporate":"debt dlug zadluz leverage kredyt odset interest coverag servicing refinans zapadal zobowiaz covenant rata floating oprocentowan kupon EBIT",
    "equity":"earnings revenue przychod sprzedaz rentown marz profitabil konsensus consensus wynik kwartal EBIT obrot top-line zaskocz",
    "statements":"cash przeplyw cfo fcf nalezn receivable working capital obrotow zapas amortyz gotow konwers quality jakosc ksieg naklad accrual",
    "pricing":"beta alpha alfa benchmark indeks odniesien index wrażliw wrazliw regression regresj kowarianc market sensitivity",
    "portfolio":"hhi concentration koncentrac dywersyfik diversif overlap pokryc holdings pozycj wagi udzial ekspozyc sklad etf rozprosz capital",
    "behavior":"sentiment sentyment panik strach fear behaw emot awersj emocj nastroj motives intenc euphor eufori spekul proxy forced mechanical mechanicz",
    "risk":"var cvar es shortfall quantile kwantyl ogon tail volatility zmiennos obsunie drawdown sharpe sortino loss strata ryzyk risk skrajn odchylen",
    "quant":"correlation covariance korelac kowarianc wspolzmien macierz variance wariancj odchylen jednostk osie wspolczynnik",
    "bonds":"bond obligac dlużn dluzn coupon kupon duration modified rentownos yield convex wypukl basispoints bazow krzyw zerokupon",
    "crypto":"token bitcoin btc krypto crypto ethereum eth blockchain circulating podaz kapitaliz marketcap diluted rozwodn staking emisj coingecko",
    "monetary":"fed ecb nbp central bank pieniez monetar monetary stop procentow rate cut polityk forward guidance oczekiwan kredyt dyskont transmis",
    "cycle":"reces recession cycle cykl pkb gdp bezroboc unemployment koniunkt gospodark economy aktywnosc produkcj przemysl rewizj spowol downturn labor",
    "valuation":"dcf ddm wacc terminal discount dyskont wycen valuation wycena per-share capital equity enterprise mnoznik rezydual dywidend ttm wartosc",
    "events":"event news announcement publication publikac komunikat wiadomos wydarzen reakc reaction analog abnormal okno sesj przyczyn benchmark",
    "statistics":"backtest walk-forward walidac validat kalibrac calibrat statyst rmse mae oos chronolog baseline próbk probk prognoz test holdout leakage przeciek trafnos forecast",
    "allocation":"allocation alokac optym optim symul simulat rebalanc rownowaz przesunie doplat finansowan purchase zakup wariant solver variance wariancj koszt wykonal",
}


_STOP = set("jak czy co to jest i z w na po od dla do ze lub a o sie how does do a an the from is in of to and can what why with when for".split())


def legacy_rank(question, intents):
    """Frozen baseline ranking from V4, without payload truncating rank to three."""
    words = _words(question[:8192])
    tags = {tag.lower() for tag in intents if isinstance(tag,str)}
    ranked=[]
    for note in NOTES:
        hits=sum(any(w==term or (len(term)>=4 and w.startswith(term)) for w in words) for term in note["terms"].split())
        direct=bool(tags & {note["scope"],note["domain"]})
        tools=tags.intersection(note["example"]["required_tools"])
        if hits or direct or tools:
            score=5*hits+len(words.intersection(note["terms"].split()))+3*direct+sum(1/(1+log(_FREQ[t])) for t in sorted(tools))
            ranked.append((score,note))
    return sorted(ranked,key=lambda pair:-pair[0])


def _matches(word,term):
    return word==term or (len(term)>=4 and word.startswith(term))


_TERMS = {n["domain"]:{*n["terms"].split(),*_words(_ALIGNED[n["domain"]])} for n in NOTES}


def rank(question, intents):
    """Weighted lexical/domain retrieval; exact domain frequency is an IDF proxy.
    No query text or user evidence is written to the knowledge library.
    """
    words=_words(question[:8192])-_STOP
    tags={tag.lower() for tag in intents if isinstance(tag,str)}
    hits={w:{d for d,terms in _TERMS.items() if any(_matches(w,t) for t in terms)} for w in words}
    ranked=[]
    for note in NOTES:
        d=note["domain"]
        primary=set(note["terms"].split())
        # IDF penalizes shared financial terms. Original curated stems get a
        # modest boost. No single generic tool tag can swamp direct text.
        score=sum((1+log((len(NOTES)+1)/(len(hits[w])+1))) * (1.3 if any(_matches(w,t) for t in primary) else 1)
                  for w in sorted(words) if d in hits[w])
        direct=bool(tags & {note["scope"],d})
        tools=tags.intersection(note["example"]["required_tools"])
        # Explicit instrument-class anchors break generic "stress/pressure"
        # ties without letting asset names authorize any numeric evidence.
        if d=="crypto" and words & {"btc","eth","bitcoin","ethereum","krypto","crypto"}:
            score+=1.0
        score+=2.5*direct+sum(.3/(1+log(_FREQ[t])) for t in sorted(tools))
        if score>0:
            ranked.append((score,note))
    return sorted(ranked,key=lambda pair:(-pair[0],pair[1]["domain"]))


def retrieve(question: str, intents: list[str], *, mode=None) -> dict:
    ranked=rank(question,intents)
    if mode=="ASSET_INVESTMENT_ANALYSIS" and {"valuation","thesis"}.intersection(intents):
        # A purchase inquiry is a valuation question, not an allocation
        # simulation. Keep the primary method ahead of keyword 'zakup'.
        crypto=bool(_words(question)&{"btc","bitcoin","bitcoina","ethereum","eth","krypto","crypto"})
        priority=("crypto","risk") if crypto else ("valuation","equity","statements")
        by_domain={n["domain"]:n for n in NOTES}
        ranked=[(100-i,by_domain[d]) for i,d in enumerate(priority)]+[(score,n) for score,n in ranked if n["domain"] not in priority and n["domain"]!="allocation"]
    result=dict(version=VERSION,purpose="Metody i przykłady syntetyczne. Nie cytuj jako danych inwestora.",
                notes=[],examples=[],omitted=len(ranked))
    for _,note in ranked[:3]:
        result["notes"].append({k:note[k] for k in ("title","source","methodology","limitations")})
        if not result["examples"]:
            result["examples"].append(deepcopy(note["example"]))
        if len(json.dumps(result))>3000:
            result["notes"].pop()
            if not result["notes"]:
                result["examples"]=[]
            break
        result["omitted"]-=1
    return result
