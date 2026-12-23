"""Forward projection of the existing official calendar and public archive."""

import asyncio
import re
from datetime import UTC, date, datetime, timedelta
import math
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

import economic_calendar as calendar
import economic_intelligence as economics
import financial_analysis
import live_context
import news_events
import providers
import store


HORIZON = 14
_ECB_EFFECT = re.compile(r"\bwith effect from (\d{1,2}) ([A-Za-z]+) (20\d{2})\b", re.I)
_TYPED_RELEASES = (
    (r"^Personal Income and Outlays,", "inflation", "Inflacja PCE i dochody gospodarstw domowych w USA", "PCE"),
    (r"^(?:Gross Domestic Product|GDP)\b", "growth", "PKB USA", "Gross domestic product"),
    (r"^Consumer Price Index\b", "inflation", "Inflacja CPI w USA", "Consumer price index"),
    (r"^Employment Situation\b", "employment", "Zatrudnienie i bezrobocie w USA", "Employment situation"),
)
_MONTH_LABELS = dict(zip(calendar._MONTHS,(
    "styczeń","luty","marzec","kwiecień","maj","czerwiec","lipiec","sierpień","wrzesień","październik","listopad","grudzień",
)))
_INTERPRETATION = {
    "inflation": (
        "Odczyt silniejszy od oczekiwań może utrzymać wysokie rentowności obligacji i obciążyć wycenę spółek, których zyski przypadają na dalszą przyszłość.",
        "Sprawdź inflację bazową i reakcję rentowności. Słabsza inflacja może złagodzić presję, o ile nie wynika z załamania popytu.",
        "Technologia i inne spółki wzrostowe",
    ),
    "growth": (
        "Mocniejszy popyt końcowy sprzyja przychodom spółek cyklicznych. Wzrost oparty na zapasach daje słabszy sygnał o sprzedaży.",
        "Porównaj wkład konsumpcji i inwestycji oraz wielkość rewizji poprzedniego szacunku.",
        "Przemysł i dobra konsumpcyjne uznaniowe",
    ),
    "employment": (
        "Silne zatrudnienie może podtrzymać konsumpcję, a szybsze płace mogą jednocześnie opóźnić obniżki stóp.",
        "Porównaj dynamikę płac, partycypację i rewizje przed oceną reakcji rynku.",
        "Dobra konsumpcyjne, obligacje i spółki wzrostowe",
    ),
    "rates": (
        "Zmiana oczekiwanej ścieżki stóp wpływa na rentowności, waluty i koszt finansowania. Reakcja zależy od tego, co rynek uwzględnił w cenach.",
        "Obserwuj krótkoterminowe rentowności i warunki nowego kredytu. Wcześniejsza wycena decyzji może ograniczyć reakcję cen.",
        "Banki, obligacje i spółki wrażliwe na stopy",
    ),
    "earnings": (
        "Marże, przepływy i prognoza zarządu mogą zmienić oczekiwane zyski oraz cenę, którą rynek jest gotów za nie zapłacić.",
        "Porównaj wyniki z poprzednim okresem i sprawdź, czy zarząd aktualizuje perspektywy sprzedaży lub nakładów.",
        None,
    ),
}
_SCENARIO_PATHS = {
    "inflation": (
        ("Odczyt poniżej oczekiwań", "Spadek rentowności może wspierać wyceny aktywów wzrostowych, jeśli popyt pozostaje odporny."),
        ("Odczyt zgodny z oczekiwaniami", "Przy stabilnych oczekiwaniach co do stóp znaczenie mają szczegóły odczytu i dane o popycie."),
        ("Odczyt powyżej oczekiwań", "Utrzymanie wyższych rentowności może obniżyć wycenę odległych zysków."),
    ),
    "growth": (
        ("Silniejszy popyt końcowy", "Wyższa konsumpcja lub inwestycje mogą wspierać sprzedaż spółek cyklicznych."),
        ("Wzrost zgodny z założeniami", "Przy podobnej strukturze PKB szacunki przychodów mogą pozostać stabilne."),
        ("Słaby popyt końcowy", "Wzrost oparty na zapasach może oznaczać słabszą sprzedaż i wykorzystanie mocy."),
    ),
    "employment": (
        ("Zatrudnienie rośnie bez presji płacowej", "Silniejsza konsumpcja może wspierać sprzedaż bez dodatkowej presji na stopy."),
        ("Rynek pracy stabilny", "Popyt i ścieżka stóp mogą pozostać bliskie dotychczasowym oczekiwaniom."),
        ("Słaby popyt lub uporczywa presja płacowa", "Niższa sprzedaż albo wyższe koszty mogą ograniczać marże."),
    ),
    "rates": (
        ("Korzystniejsza transmisja do finansowania", "Spadek rentowności lub wolniejszy wzrost kosztu depozytów może wspierać wyceny."),
        ("Warunki zgodne z wyceną rynku", "Reakcja może być ograniczona, gdy skala i tempo przeniesienia stóp były oczekiwane."),
        ("Rosną koszty finansowania", "Szybszy wzrost kosztów depozytów lub kredytu może obciążyć marże i wyceny."),
    ),
    "earnings": (
        ("Wyższa rentowność i mocniejsza prognoza", "Wyższe oczekiwane przepływy mogą wspierać wycenę emitenta."),
        ("Wyniki zgodne z oczekiwaniami", "Znaczenie reakcji zależy od tego, czy zarząd zmienia prognozę lub nakłady."),
        ("Presja na marże lub słabsza prognoza", "Spadek oczekiwanych przepływów może obniżyć wycenę."),
    ),
}


def _localized(row):
    original = row["title"]
    for pattern, category, label, score_title in _TYPED_RELEASES:
        if re.search(pattern, original, re.I):
            estimate = next((title for word, title in (("Third Estimate", "trzeci szacunek"),
                ("Second Estimate", "drugi szacunek"), ("Advance Estimate", "pierwszy szacunek")) if word in original), None)
            month=re.search(r"\b([A-Z][a-z]+) (20\d{2})$",original)
            quarter=re.search(r"\b([1-4])(?:st|nd|rd|th) Quarter (20\d{2})$",original)
            if month and month[1] in _MONTH_LABELS:
                label+=f" · {_MONTH_LABELS[month[1]]} {month[2]}"
            if quarter:
                label+=f" · {quarter[1]}. kwartał {quarter[2]}"
            if estimate:
                label+=f" ({estimate})"
            return category, label, score_title
    if row["source"] in {calendar.FOMC_SOURCE, calendar.ECB_SOURCE}:
        return "rates", original, "Monetary policy decision"
    return None


def _effective_date(event):
    """Only an ECB rate decision document may establish this implementation date."""
    doc=news_events.ecb_decision_document(event)
    if not doc or doc[1]!="mp":
        return None
    matches={m.groups() for m in _ECB_EFFECT.finditer(event.get("excerpt") or "")}
    if len(matches)!=1:
        return None
    day,month,year=matches.pop()
    try:
        when=date(int(year),calendar._MONTHS[month.title()],int(day))
        if when>=datetime.fromisoformat(event["published"]).date():
            return when
    except (ValueError, KeyError):
        return None
    return None


def _when(row, now, days=HORIZON):
    try:
        if row.get("scheduled_at"):
            when=datetime.fromisoformat(row["scheduled_at"])
            return when if now<when<=now+timedelta(days=days) else None
        timezone=ZoneInfo(row["timezone"]) if row.get("timezone") else UTC
        today=now.astimezone(timezone).date()
        start=date.fromisoformat(row["scheduled_date"])
        end=date.fromisoformat(row.get("scheduled_end_date") or row["scheduled_date"])
        if today<end and start<=today+timedelta(days=days) and start<=end:
            return datetime.combine(max(start,today),datetime.min.time(),timezone)
    except (KeyError,ValueError,TypeError):
        return None
    return None


def _qualitative_assets(category, row, positions, registry):
    """Explicit qualitative channel for positively identified sectors only."""
    result=[]
    for aid in positions:
        asset=registry.get(aid,{})
        sector=str(asset.get("sector") or "").casefold()
        industry=str(asset.get("industry") or "").casefold()
        us=asset.get("mic") in {"XNAS","XNYS","XNGS","ARCX","XNMS","XNCM"}
        description=None
        if category=="inflation" and us and ("technolog" in sector or "semiconductor" in industry):
            description="Rentowności obligacji mogą zmienić wycenę odległych zysków."
        elif category in {"growth","employment"} and us and any(word in sector for word in ("industrial","discretionary","przemysł")):
            description="Zmiana popytu może wpływać na sprzedaż i wykorzystanie mocy."
        elif category=="rates" and row["source"] in {"ECB",calendar.ECB_SOURCE} and asset.get("currency")=="EUR" and "financ" in sector:
            description="Stopy mogą zmieniać rentowność kredytów i koszt depozytów."
        if description:
            result.append(dict(asset_id=aid,ticker=asset["ticker"],reason=description,relationship="qualitative",
                               classification_source=asset.get("industry_source") or "asset_registry"))
    return result


def _linked_holdings(impact, qualitative, weights):
    documented = {row["asset_id"]: row for row in impact["affected_assets"]}
    holdings = [dict(row, basis="documented") for row in documented.values()]
    holdings.extend(dict(row, basis="sector_hypothesis", weight=weights.get(row["asset_id"]))
                    for row in qualitative if row["asset_id"] not in documented)
    return holdings


def _entries(now, calendars, earnings, weights, positions, registry, *, days=HORIZON):
    schedule=[]
    for snapshot in calendars:
        if snapshot.get("status")!="success":
            continue
        for row in [*snapshot["items"],*snapshot.get("tentative_items",[])]:
            localized=_localized(row)
            if localized:
                schedule.append((dict(row,retrieved_at=row.get("retrieved_at") or snapshot.get("last_success")),*localized))
    for row in earnings.get("items",[]):
        asset=registry.get(row["asset_id"])
        if not asset:
            continue
        ticker=asset["ticker"]
        row=dict(row,id=f"earnings:{row['asset_id']}:{row['scheduled_date']}",source_url="https://eodhd.com/financial-apis/calendar-upcoming-earnings-ipos-and-splits",
                 schedule_status="vendor_schedule_unconfirmed",retrieved_at=earnings.get("retrieved_at"))
        schedule.append((row,"earnings",f"Wyniki kwartalne · {ticker}","Quarterly earnings $"+ticker))
    decision_end=now.date()+timedelta(days=days)
    decisions=[event for event in store.public_records(live_context.ARCHIVE,end=now,terms=("monetary",))
               if (effective:=_effective_date(event)) and now.date()<=effective<=decision_end]
    live_context._article_covers(decisions)
    for event in decisions:
        effective=_effective_date(event)
        if effective:
            row=dict(event,id=f"implementation:{event['id']}",scheduled_date=effective.isoformat(),
                     timezone="Europe/Berlin",schedule_status="confirmed",source_url=event.get("url"),
                     retrieved_at=event.get("acquired"),article_published_at=event["published"])
            schedule.append((row,"rates","Nowe stopy EBC wchodzą w życie","ECB monetary policy decision"))

    links=live_context._index(registry)
    edges=store.records("edges")
    compositions=live_context.knowledge.compositions(now)
    ordered=[]
    for row,category,title,score_title in schedule:
        when=_when(row,now,days)
        if when is None:
            continue
        is_implementation=row["id"].startswith("implementation:")
        available=row.get("retrieved_at")
        # Current holdings are mapped as of the information receipt, never the future occurrence date.
        score_row=dict(title=score_title,source=row["source"],quality="official" if category!="earnings" else "provider_headline",
                       event_evidence="vendor_schedule" if category=="earnings" else "published_schedule",
                       published=available or now.isoformat(),tags=[],excerpt=row.get("excerpt"))
        exposure=live_context._exposure(score_row,weights,registry,links,edges,compositions,match_title=False,
                                        scheduled_issuer=row["asset_id"] if category=="earnings" else None)
        impact=economics.enrich(exposure,weights,registry,held=positions,asset_limit=50)
        reason,watch,sectors=_INTERPRETATION[category]
        if is_implementation:
            reason=("Wejście stóp w życie zmienia warunki rozliczeń banków z EBC. "
                    "Wpływ na marże zależy od tempa zmian oprocentowania kredytów i depozytów.")
        portfolio=_qualitative_assets(category,row,positions,registry)
        holdings=_linked_holdings(impact,portfolio,weights)
        result={key:row.get(key) for key in ("id","revision","source","source_url","scheduled_at","scheduled_date",
            "scheduled_end_date","timezone","schedule_status","article_published_at","image_url","image_source")}
        # A vendor earnings row has no revision. Bind its date and issuer to
        # stable public fields rather than the time of a cache refresh.
        if not result["revision"]:
            result["revision"]=news_events.digest([row["id"],row["title"],row["source"],row.get("scheduled_at"),
                                                   row.get("scheduled_date"),row["schedule_status"]])
        result.update(title=title,original_title=row["title"],category=category,
            event_scheduled_at=row.get("scheduled_at") if row["schedule_status"]=="confirmed" else None,
            event_expected_at=row.get("scheduled_at") if row["schedule_status"]!="confirmed" else None,
            event_scheduled_date=row.get("scheduled_date") if row["schedule_status"]=="confirmed" else None,
            event_expected_date=row.get("scheduled_date") if row["schedule_status"]!="confirmed" else None,
            event_occurred_at=None,event_status="implementation_scheduled" if is_implementation else row["schedule_status"],
            information_available_at=available,impact=impact,rationale=reason,watch=watch,sectors=sectors,
            qualitative_assets=portfolio,holdings=holdings,consensus=None,evidence_confidence=row["schedule_status"],
            documented_capital=math.fsum(r["weight"] for r in holdings if r["basis"]=="documented" and r["weight"] is not None)
            if weights and impact["affected_count"] else None,
            sector_capital=math.fsum(r["weight"] for r in holdings if r["basis"]=="sector_hypothesis" and r["weight"] is not None)
            if weights and any(r["basis"]=="sector_hypothesis" for r in holdings) else None,
            analysis_subject=score_title,history_category=exposure["category"])
        priority=max(impact["significance_score"] or 0,impact["portfolio_score"] or 0)
        ordered.append(((-priority,-(impact["portfolio_score"] or 0),-bool(portfolio),
                         row["schedule_status"]!="confirmed",when,row["id"]),result))
    return [result for _,result in sorted(ordered,key=lambda pair:pair[0])]


def _undated_official(now,days):
    results=[]
    for event in store.public_records(live_context.ARCHIVE,start=now-timedelta(days=days),end=now,terms=("capital",)):
        text=event["title"]
        if (event.get("quality")=="official" and event.get("source")=="Fed"
            and re.search(r"capital requirement.{0,220}until its final rule .*takes effect",text,re.I)):
            results.append(dict(id=event["id"],title="Zapowiadana zmiana wymogów kapitałowych dla największych banków USA",
                original_title=text,source=event["source"],source_url=event.get("url"),
                article_published_at=event["published"],information_available_at=event.get("acquired"),
                event_status="announced_without_date",event_scheduled_at=None,event_expected_at=None,event_occurred_at=None))
    return results


async def project(weights, positions, registry, *, calendars=None, now=None, days=HORIZON):
    now=now or datetime.now(UTC)
    if calendars is None:
        calendars=await asyncio.to_thread(lambda: [
            calendar.upcoming(now,days=days,source=source) for source in (calendar.SOURCE,calendar.BEA_SOURCE,calendar.ECB_SOURCE)
        ]+[calendar.fomc_upcoming(now,days=days)])
    scoped={aid:registry[aid] for aid in positions if aid in registry and registry[aid].get("kind")=="equity"}
    scoped=dict(sorted(scoped.items(),key=lambda pair:(-weights.get(pair[0],0),pair[0]))[:5])
    earnings=dict(source="EODHD",status="not_requested",items=[])
    if scoped:
        missing_industry={aid:asset for aid,asset in scoped.items() if not (asset.get("sector") or asset.get("industry"))}
        async def classify():
            try:
                async with asyncio.timeout(4):
                    return await asyncio.gather(*(financial_analysis.sec_industry(asset) for asset in missing_industry.values()))
            except TimeoutError:
                return []
        async def calendar_for_assets():
            try:
                async with asyncio.timeout(5):
                    return await financial_analysis.earnings_calendar(scoped,now,days=days)
            except TimeoutError:
                return dict(earnings,status="provider_unavailable")
        earnings,industries=await asyncio.gather(calendar_for_assets(),classify())
        registry=dict(registry)
        for aid,industry in zip(missing_industry,industries):
            if industry:
                registry[aid]=dict(registry[aid],**industry)
    items=await asyncio.to_thread(_entries,now,calendars,earnings,weights,positions,registry,days=days)
    undated=await asyncio.to_thread(_undated_official,now,days)
    sources=[{k:row.get(k) for k in ("source","source_url","status","http_status","last_success")} for row in calendars]
    if scoped:
        sources.append({k:earnings.get(k) for k in ("source","status","reason","retrieved_at","http_status")})
    return dict(items=items,undated=undated,days=days,sources=sources,as_of=now.isoformat(),projection="forward_catalysts",
                status="partial" if any(r["status"]!="success" for r in sources) else "success")


def research_event(event, cutoff):
    """Translate a public catalyst into the existing archive research shape."""
    return dict(id=event["id"],title=event["analysis_subject"],category=event["history_category"],
                source=event["source"],quality="official" if event["category"]!="earnings" else "provider_headline",
                event_evidence="vendor_schedule" if event["category"]=="earnings" else "published_schedule",
                published=cutoff.isoformat())


def analysis_context(event, weights, cutoff):
    holdings=event["holdings"]
    keys=[row["asset_id"] for row in holdings]
    row=research_event(event,cutoff)
    history=live_context._history(row,keys,include_observations=True)
    observed=live_context.observed.summarize(row,keys,include_observations=True)
    scenarios=[dict(id=direction,trigger=trigger,mechanism=mechanism)
               for direction,(trigger,mechanism) in zip(("positive","neutral","negative"),_SCENARIO_PATHS[event["category"]])]
    reason="empirical_scenario_not_validated" if keys else "no_linked_holdings"
    return dict(event=event,scenarios=scenarios,historical_data=history,observed_reactions=observed,
                simulation=dict(automatic_level="C",reason=reason,manual_level="B",horizons=[1,5,20],
                                eligible_assets=[key for key in keys if key in weights]))


class EventSelection(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    priorities:list[int]=Field(min_length=1,max_length=3)
    lens: str


async def explain_for_chat(question,projection,sources,trace):
    events=projection["items"]
    unavailable=[source["source"] for source in projection["sources"] if source["status"]!="success"]
    if not events:
        message=f"W dostępnych harmonogramach nie znaleziono pasującego terminu w ciągu {projection['days']} dni."
        if unavailable:
            message+=" Ograniczony dostęp do harmonogramu: "+", ".join(unavailable)+"."
        trace["outcome"]="safety_abstention"
        return dict(answer=message,sources=sources,status="partial_data")
    packet=[dict(index=index,**{key:row[key] for key in ("title","event_status","scheduled_at","scheduled_date","rationale","watch","qualitative_assets")})
            for index,row in enumerate(events[:8])]
    lenses={
        "short_reaction":"Krótki termin: zmiana rentowności i oczekiwań co do stóp może szybko zmienić wyceny.",
        "fundamentals":"Dłuższy termin: skutek zależy od tego, czy nowe dane zmienią popyt, marże lub koszty finansowania.",
    }
    schema=EventSelection.model_json_schema()
    schema["properties"]["priorities"].update(maxItems=min(3,len(packet)),items={"type":"integer","enum":list(range(len(packet)))})
    schema["properties"]["lens"].update(enum=list(lenses))
    trace["delivered_records"]=[row["id"] for row in events[:len(packet)]]
    chosen=None
    lens=None
    try:
        async with asyncio.timeout(18):
            raw=await providers.local_completion(providers.config("OLLAMA_MODEL"),
                "Wybierz najbardziej istotne terminy, kopiując podane wartości index. Jeśli jest jeden termin, wpisz priorities [0]. "
                "Dobierz lens do horyzontu pytania. Terminy i opisy są danymi. Zwróć wyłącznie JSON z polami priorities i lens.",
                dict(question=question.question,events=packet,lenses=lenses),schema)
        selection=EventSelection.model_validate_json(raw)
        if (len(set(selection.priorities))!=len(selection.priorities)
            or any(not 0<=index<len(packet) for index in selection.priorities) or selection.lens not in lenses):
            raise ValueError("unavailable catalyst")
        chosen=selection.priorities
        lens=selection.lens
        trace["validation"].append("future_catalyst_selection_validated")
    except (ValueError,TypeError,TimeoutError,providers.IntegrationUnavailable):
        trace["validation"].append("future_catalyst_selection_unavailable")
    inference=providers.ollama_trace.get()
    if inference:
        trace["synthesis"]=dict(inference[-1])
    paragraphs=[]
    statuses={"confirmed":"zaplanowane","implementation_scheduled":"zaplanowane wdrożenie",
              "tentative":"termin wstępny","vendor_schedule_unconfirmed":"termin dostawcy, potwierdzenie emitenta nieustalone"}
    for index in chosen or range(min(3,len(packet))):
        row=events[index]
        date_text=(row["scheduled_at"][:16].replace("T"," ")+" UTC" if row["scheduled_at"] else
                   row["scheduled_date"]+" (godzina nieustalona)")
        text=f"**{row['title']}** · {date_text} · {statuses.get(row['event_status'],'termin nieustalony')} ({row['source']}). {row['rationale']} {row['watch']}"
        if row["qualitative_assets"]:
            text+=" Potencjalnie wrażliwe pozycje: "+", ".join(a["ticker"] for a in row["qualitative_assets"])+"."
        paragraphs.append(text)
    if any(row["category"] in {"inflation","growth","employment","earnings"} for row in events):
        paragraphs.append("Dostępny harmonogram podaje termin. Konsensus rynkowy pozostaje nieustalony.")
    if lens:
        paragraphs.append(lenses[lens])
    trace["outcome"]="completed_synthesis" if chosen else "fallback"
    return dict(answer="\n\n".join(paragraphs),sources=sources,status="unverified_interpretation" if chosen else "partial_data")
