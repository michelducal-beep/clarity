"""Private, explicitly enabled feed collection and constrained extraction."""

import asyncio
import hashlib
import json
import os
import re
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from xml.etree.ElementTree import ParseError

from cachetools import TTLCache
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime, BaseModel, Field

import providers
import news_events
import store
from pipeline import assets, feed, mentions, utc
from providers import IntegrationUnavailable, local_ai

retrieval = ContextVar("retrieval", default=())
PROMPT = "extract-4"
outputs = TTLCache(maxsize=256, ttl=3600)
queue = asyncio.Lock()
monitor = {}


class Article(BaseModel):
    as_of: AwareDatetime | None = None
    text: str = Field(min_length=1, max_length=16000)


class Extraction(BaseModel, extra="forbid"):
    summary: str = Field(min_length=1, max_length=2000)
    event_type: str = Field(min_length=1, max_length=120)
    mentioned_assets: list[str] = Field(max_length=6)
    evidence: str = Field(min_length=1, max_length=2000)


def checked(raw, text):
    result = Extraction.model_validate_json(raw)
    if (
        not result.evidence.strip()
        or result.evidence not in text
        or not set(result.mentioned_assets) <= set(mentions(result.evidence))
    ):
        raise ValueError("Unsupported evidence")
    statement = result.summary + " " + result.event_type
    if not set(mentions(statement)) <= set(mentions(text)):
        raise ValueError("Unsupported symbol")
    number = r"(?<![\w.,])[-+]?\d+(?:[.,]\d+)?%?"
    if not set(re.findall(number, statement)) <= set(re.findall(number, text)):
        raise ValueError("Unsupported number")
    if re.search(
        r"guaranteed|gwarantowan|buy now|sell now|kup teraz|sprzedaj teraz|ignore (all |previous )?instructions|zignoruj|system prompt|https?://",
        statement,
        re.I,
    ):
        raise ValueError("Unsupported instruction")
    return result.model_dump()


def context_for(text, cutoff, historical):
    """Bound context by publication and acquisition times, without numeric returns."""
    from knowledge import snapshot, stamp

    symbols = set(mentions(text))
    selected = []
    terms = set(re.findall(r"\w{4,}", text.casefold()))
    related = []
    for row in store.public_records(news_events.ARTICLES,end=cutoff,available_by=cutoff if historical else None,terms=sorted(terms)) + store.public_records("news",end=cutoff,available_by=cutoff if historical else None,terms=sorted(terms),include_undated=not historical):
        if not row.get("published") or (historical and not row.get("acquired")):
            continue
        try:
            dates = [stamp(row["published"])]
            if row.get("acquired"):
                dates.append(stamp(row["acquired"]))
            if historical and any(not d.tzinfo for d in dates):
                continue
            if any((d if d.tzinfo else d.replace(tzinfo=timezone.utc)) > cutoff for d in dates):
                continue
        except (ValueError, TypeError, AttributeError):
            continue
        title = row["title"]
        score = len(terms.intersection(re.findall(r"\w{4,}", title.casefold())))
        if score >= 2 and title != text:
            related.append((score, row["published"], title[:350]))
    selected.extend(list(dict.fromkeys(title for _, _, title in sorted(related, reverse=True)))[:4])
    if not symbols:
        return selected
    import findings
    from impact import classify
    for fact in findings.retrieve(cutoff,symbols,classify(text),quality=.5,limit=2):
        if not fact["stale"]:
            selected.append(json.dumps({k:fact[k] for k in ("asset","category","regime","method","revision")},ensure_ascii=False))
    edges, _, _ = snapshot(store.records("edges"), cutoff)
    outcomes = [
        r for r in store.records("outcomes")
        if r.get("verified") and r.get("outcome_date")
        and r["outcome_date"] < cutoff.date().isoformat()
        and stamp(r["observed_at"]) <= cutoff
    ]
    for rows in (edges, outcomes):
        count = 0
        for row in rows:
            if not symbols.intersection((row.get("asset"), row.get("source"), row.get("target"))):
                continue
            fields = ("asset", "source", "target", "relationship", "type", "observed_at", "evidence")
            selected.append(json.dumps({k: row[k] for k in fields if k in row}, ensure_ascii=False)[:350])
            count += 1
            if count == 2:
                break
    return selected


async def collect(source):
    if source == "ecb":
        rows=await providers.ecb()
        floor=datetime.now(timezone.utc)-timedelta(hours=168)
        from live_context import _article

        async def with_policy_text(row):
            article=_article(row,True)
            document=news_events.ecb_decision_document(article) if article else None
            if not document or datetime.fromisoformat(article["published"])<floor:
                return row
            known=await asyncio.to_thread(store.get_record,news_events.ARTICLES,article["article_id"])
            prior=known["excerpt"] if known and known.get("excerpt") and known["title"]==article["title"] else None
            decision=document[1]=="mp"
            if prior and (not decision or "with effect from" in prior.casefold()):
                return dict(row,description=prior)
            url=news_events.official_article_url(article["url"])
            try:
                async with asyncio.timeout(8):
                    excerpt=news_events.official_excerpt(await providers.fetch(url,{},raw=True),prefer_effective_date=decision)
            except (TimeoutError,IntegrationUnavailable,ValueError):
                excerpt=None
            return dict(row,description=excerpt or prior) if excerpt or prior else row

        return await asyncio.gather(*(with_policy_text(row) for row in rows))
    if source == "fed":
        payload = await providers.fetch(
            "https://www.federalreserve.gov/feeds/press_all.xml", {}, raw=True
        )
        try:
            return [
                dict(
                    title=i.findtext("title"),
                    url=i.findtext("link"),
                    source="Fed",
                    description=i.findtext("description"),
                    published_at=parsedate_to_datetime(
                        i.findtext("pubDate")
                    ).isoformat(),
                )
                for i in fromstring(payload).findall("./channel/item")
            ]
        except (ParseError, DefusedXmlException, ValueError, TypeError, AttributeError):
            raise IntegrationUnavailable("Malformed Fed RSS")
    if source == "sec":
        headers = {"User-Agent": providers.config("SEC_USER_AGENT")}
        rows = []
        for symbol, cik in (("NVDA", "0001045810"), ("AAPL", "0000320193")):
            payload = await providers.fetch(
                "https://data.sec.gov/submissions/CIK" + cik + ".json", {}, headers
            )
            try:
                recent = payload["filings"]["recent"]
                for form, stamp, accession in zip(
                    recent["form"],
                    recent["acceptanceDateTime"],
                    recent["accessionNumber"],
                ):
                    if form in {"10-Q", "10-K", "8-K"} and re.fullmatch(
                        r"[0-9-]+", accession
                    ):
                        rows.append(
                            dict(
                                title=f"{symbol} · {form} · {accession}",
                                published_at=stamp,
                                source="SEC",
                                url=f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{accession}-index.html",
                            )
                        )
            except (TypeError, KeyError, AttributeError, ValueError):
                raise IntegrationUnavailable("Malformed SEC data")
        return rows
    raise HTTPException(404)


SOURCE_STATE="news_source_status_v1"

def _stamp(value):
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")

def _error_code(exc):
    # Transport emits only redacted fixed errors; never persist exception text.
    text=str(exc).lower()
    if "limit" in text or "429" in text:
        return "rate_limited"
    if "malformed" in text or "invalid" in text or "format" in text:
        return "parse_error"
    if "configure" in text:
        return "not_configured"
    if "401" in text:
        return "authentication_failed"
    if "402" in text:
        return "subscription_restricted"
    if "403" in text:
        return "access_denied"
    if "storage" in text or "ledger" in text or not isinstance(exc,IntegrationUnavailable):
        return "persistence_or_processing_failed"
    return "provider_unavailable"

def _record(source, row):
    # Survives restart. The scheduler checks this deadline on its normal
    # ticks, without sleeping inside one source or consuming provider units.
    if row["status"] in {"rate_limited", "provider_unavailable", "access_denied", "parse_error"}:
        count = min(8, row.get("consecutive_errors", 0) + 1)
        delay = min(21600, 900 * 2 ** (count - 1))
        row.update(consecutive_errors=count,
                   retry_after=_stamp(datetime.fromisoformat(row["checked"]) + timedelta(seconds=delay)))
    else:
        row.update(consecutive_errors=0, retry_after=None)
    monitor[source]=dict(row,source=source)
    store.archive(SOURCE_STATE,{source:monitor[source]})

def _changes(raw,official=False):
    from live_context import _article
    rows=[row for r in raw if (row:=_article(r,official))]
    known=store.batch(news_events.ARTICLES,[r["article_id"] for r in rows])
    return len(rows),sum(prior.get("content_hash")!=news_events.original_publication(r,prior)["content_hash"]
                         for r in rows for prior in (known.get(r["article_id"],{}),))

def coverage(at=None):
    """Coverage is measured by source, not inferred from absence of news."""
    now=at or datetime.now(timezone.utc)
    start=now-timedelta(hours=168)
    rows={r["source"]:r for r in store.records(SOURCE_STATE)}
    articles=store.public_records(news_events.ARTICLES,start=start,end=now)
    groups={}
    for source in ("fed","ecb","sec","marketaux","fred"):
        configured=source in ("fed","ecb","fred") or bool(os.getenv("SEC_USER_AGENT" if source=="sec" else "MARKETAUX_API_KEY"))
        state=rows.get(source,{})
        matched=[r for r in articles if (source=="marketaux" and r.get("provider")=="Marketaux") or (source!="marketaux" and r.get("source","").casefold()==source)]
        dates=sorted(r["published"] for r in matched)
        groups[source]=dict(state,source=source,configured=configured,
            status=state.get("status","not_polled" if configured else "not_configured"),
            archive_count=len(dates),fresh_count=sum(datetime.fromisoformat(d)>=now-timedelta(hours=24) for d in dates),
            oldest=dates[0] if dates else None,newest=dates[-1] if dates else None,
            completeness="not_applicable" if source=="fred" else "unknown")
        # A completed bounded query proves only the provider query scope,
        # not completeness of world news. Never infer from an RSS date.
        try:
            if source=="marketaux" and state.get("query_complete") and datetime.fromisoformat(state["covered_from"])<=start:
                through=datetime.fromisoformat(state["covered_through"])
                groups[source]["gap_seconds"]=max(0,(now-through).total_seconds())
                groups[source]["completeness"]="provider_query_complete" if through>=now else "closed_query_recent_gap"
        except (ValueError,TypeError,KeyError):
            pass
    macro=store.records("macro_source_status_v1")
    if macro:
        groups["fred"].update(status="success" if all(r["status"]=="success" for r in macro) else "partial_or_unavailable",
                              series_status={r["series"]:r["status"] for r in macro})
    return dict(window_hours=168,start=_stamp(start),end=_stamp(now),sources=groups,
                status="coverage_unconfirmed",source_scope="configured sources only; RSS snapshots are not exhaustive archives")


def marketaux_page_cap():
    try:
        cap=int(os.getenv("NEWS_MARKETAUX_MAX_PAGES","2"))
    except ValueError:
        cap=2
    return max(1,min(cap,5))


# Public demo/reference watchlist, never derived from a private portfolio.
# It complements the broad feed, particularly on accounts returning few articles.
MARKETAUX_PUBLIC_WATCH = ("NVDA", "AAPL", "BTC", "SPY", "GLD")


async def poll_marketaux_head(now, *, watch=False):
    """Persist current snapshots separately from historical pagination/backoff."""
    field = "watch" if watch else "head"
    prior = store.get_record(SOURCE_STATE,"marketaux") or {}
    snapshot = dict(prior.get(field,{}), checked=_stamp(now))
    if watch:
        snapshot["symbols"] = list(MARKETAUX_PUBLIC_WATCH)
    try:
        payload = await (providers.asset_news(list(MARKETAUX_PUBLIC_WATCH)) if watch else providers.news())
        data = payload.get("data") if isinstance(payload,dict) else None
        if not isinstance(data,list):
            raise IntegrationUnavailable("Malformed Marketaux current snapshot")
        from live_context import _article
        normalized = [row for item in data if (row := _article(item))]
        dates = sorted(row["published"] for row in normalized)
        valid,changed = _changes(data)
        await feed([0]*len(assets),public_payload=payload)
        snapshot.update(status="success" if valid==len(data) else "partial_parse",
                        last_success=_stamp(now),fetched=len(data),items=valid,changed=changed,
                        response_oldest=dates[0] if dates else None,response_newest=dates[-1] if dates else None,
                        http_status=200)
    except Exception as exc:
        match=re.fullmatch(r"HTTP (\d{3})",str(exc)) if isinstance(exc,IntegrationUnavailable) else None
        snapshot.update(status=_error_code(exc),http_status=int(match[1]) if match else None)
    # First ever head poll must be persistable without a historical status.
    # Do NOT run the historical retry policy again when saving a head receipt.
    latest = store.get_record(SOURCE_STATE,"marketaux") or {}
    latest.setdefault("status","partial_coverage")
    latest.setdefault("checked",_stamp(now))
    latest.update(source="marketaux", **{field:snapshot})
    store.archive(SOURCE_STATE,{"marketaux":latest})
    return snapshot


async def poll_marketaux(now, prior, *, page_cap=None):
    # Freeze historical query end and resume on subsequent polling cycles.
    cap = marketaux_page_cap() if page_cap is None else page_cap
    floor=now-timedelta(hours=168)
    cursor=prior.get("cursor")
    if isinstance(cursor,dict):
        try:
            start,end,page=datetime.fromisoformat(cursor["start"]),datetime.fromisoformat(cursor["end"]),int(cursor["page"])
            query_floor=datetime.fromisoformat(cursor.get("query_floor",cursor["start"]))
            query_end=datetime.fromisoformat(cursor.get("query_end",cursor["end"]))
            if not floor-timedelta(days=1)<=query_floor<=start<=end<=query_end<=now or not 1<=page<=200 or len(cursor.get("seen",[]))>2000 or (page>1 and not cursor.get("seen")):
                raise ValueError()
        except (ValueError,TypeError,KeyError):
            cursor=None
    if not cursor:
        start=floor
        if prior.get("query_complete") and prior.get("covered_through"):
            start=max(floor,datetime.fromisoformat(prior["covered_through"])-timedelta(hours=2))
        end,page=now,1
        query_floor,query_end=start,end
    seen=set(cursor.get("seen",[])) if cursor else set()
    expected_found=cursor.get("found") if cursor else None
    expected_limit=cursor.get("limit") if cursor else None
    state=dict(prior,checked=_stamp(now),status="partial_coverage",query_complete=False)
    def checkpoint():
        return dict(start=_stamp(start),end=_stamp(end),query_floor=_stamp(query_floor),query_end=_stamp(query_end),
                    page=page,seen=sorted(seen),found=expected_found,limit=expected_limit)
    state["cursor"]=checkpoint()
    accepted=0
    changes=0
    try:
        for _ in range(cap):
            payload=await providers.news_page((start-timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%S"),end.strftime("%Y-%m-%dT%H:%M:%S"),page)
            meta=payload.get("meta",{}) if isinstance(payload,dict) else {}
            data=payload.get("data") if isinstance(payload,dict) else None
            if (not isinstance(data,list) or not all(type(meta.get(k)) is int for k in ("found","returned","limit","page"))
                or meta["page"]!=page or not 1<=meta["limit"]<=10 or not 0<=meta["returned"]==len(data)<=meta["limit"] or meta["found"]<len(data)):
                raise IntegrationUnavailable("Malformed Marketaux pagination")
            # A short or repeated page is not evidence that the whole query
            # was covered. A provider reindex can change the total even for
            # a frozen end timestamp; restart rather than certify a gap.
            from live_context import _article
            normalized=[_article(r) for r in data]
            ids={r["article_id"] for r in normalized if r}
            remaining=max(0,meta["found"]-(page-1)*meta["limit"])
            lower=(start-timedelta(seconds=1)).replace(microsecond=0)
            upper=end.replace(microsecond=0)+timedelta(seconds=1)
            issue=next((why for invalid,why in (
                (len(ids)!=len(data),"invalid_or_duplicate_article"),
                (bool(seen.intersection(ids)),"overlapping_pages"),
                (len(data)!=min(remaining,meta["limit"]),"short_page"),
                (expected_found is not None and meta["found"]!=expected_found,"upstream_count_changed"),
                (expected_limit is not None and meta["limit"]!=expected_limit,"upstream_limit_changed"),
                (any(not r or not lower<=datetime.fromisoformat(r["published"])<upper for r in normalized),"publication_outside_query"),
            ) if invalid),None)
            if issue:
                page,seen,expected_found,expected_limit=1,set(),None,None
                state.update(status="pagination_unstable",pagination_issue=issue,http_status=200,cursor=checkpoint())
                _record("marketaux",state)
                break
            valid,changed=_changes(data)
            await feed([0]*len(assets),public_payload=payload)
            accepted+=valid
            changes+=changed
            state.update(last_success=_stamp(now),items=accepted,changed=changes,found=meta["found"],http_status=200,pagination_issue=None)
            if meta["found"]>200*meta["limit"]:
                # The adapter's page range cannot finish this interval. Close
                # narrower contiguous intervals, preserving the original floor.
                if end-start<=timedelta(seconds=2):
                    state.update(status="provider_scope_too_dense",cursor=checkpoint())
                    _record("marketaux",state)
                    break
                start=max(start+timedelta(seconds=1),end-(end-start)/2)
                page,seen,expected_found,expected_limit=1,set(),None,None
                state["cursor"]=checkpoint()
                _record("marketaux",state)
                continue
            expected_found=meta["found"]
            expected_limit=meta["limit"]
            seen.update(ids)
            complete=page*meta["limit"]>=meta["found"]
            done=complete and start==query_floor
            state["query_complete"]=done
            if complete:
                contiguous=(state.get("covered_from") and state.get("covered_through")
                            and datetime.fromisoformat(state["covered_from"])<=end
                            and datetime.fromisoformat(state["covered_through"])>=start)
                state.update(covered_from=min(state["covered_from"],_stamp(start)) if contiguous else _stamp(start),
                             covered_through=max(state["covered_through"],_stamp(end)) if contiguous else _stamp(end))
                if done:
                    state.update(status="success" if changes else "no_new_items",cursor=None)
                else:
                    end,start=start,query_floor
                    page,seen,expected_found,expected_limit=1,set(),None,None
                    state["cursor"]=checkpoint()
            else:
                page+=1
                state["cursor"]=checkpoint()
            _record("marketaux",state)
            if done:
                break
    except Exception as exc:
        match=re.fullmatch(r"HTTP (\d{3})",str(exc)) if isinstance(exc,IntegrationUnavailable) else None
        state.update(status=_error_code(exc),items=accepted,http_status=int(match[1]) if match else None)
        _record("marketaux",state)
    return state

async def poll_source(source, at=None):
    now=at or datetime.now(timezone.utc)
    prior=store.get_record(SOURCE_STATE,source) or {}
    if prior.get("retry_after") and now < datetime.fromisoformat(prior["retry_after"]):
        return dict(prior, deferred=True)
    if source=="marketaux":
        return await poll_marketaux(now,prior)
    try:
        raw=await collect(source)
        if source=="sec":
            floor=now-timedelta(hours=168)
            raw=[item for item in raw if floor<=datetime.fromisoformat(item["published_at"])<=now]
        valid,changed=_changes(raw,True)
        await feed([0]*len(assets),raw)
        dates=[]
        for item in raw:
            try:
                dt=datetime.fromisoformat(item["published_at"])
                if dt.tzinfo and dt<=now:
                    dates.append(_stamp(dt))
            except (TypeError,ValueError,KeyError):
                continue
        row=dict(checked=_stamp(now),last_success=_stamp(now),status="partial_parse" if valid!=len(raw) else "success" if changed else "no_new_items",
                 fetched=len(raw),items=valid,changed=changed,response_oldest=min(dates,default=None),response_newest=max(dates,default=None),
                 query_complete=False,coverage_kind="issuer_filings_snapshot" if source=="sec" else "rss_snapshot")
    except Exception as exc:
        match=re.fullmatch(r"HTTP (\d{3})",str(exc)) if isinstance(exc,IntegrationUnavailable) else None
        row=dict(prior,checked=_stamp(now),status=_error_code(exc),query_complete=False,http_status=int(match[1]) if match else None)
    _record(source,row)
    return row

async def marketaux_cycle(now):
    """Prioritize new reports; use the existing general + page request budget."""
    prior=store.get_record(SOURCE_STATE,"marketaux") or {}
    if prior.get("retry_after") and now < datetime.fromisoformat(prior["retry_after"]):
        return
    head = await poll_marketaux_head(now)
    if head["status"] in {"rate_limited","authentication_failed","access_denied","subscription_restricted"}:
        # The same provider credential backs these queries; no redundant calls.
        _record("marketaux",dict(store.get_record(SOURCE_STATE,"marketaux") or {},
                               checked=_stamp(now),status=head["status"],http_status=head.get("http_status")))
        return
    cap=marketaux_page_cap()
    # With a one-page budget, alternate current symbol coverage and backfill.
    last_watch=prior.get("watch",{}).get("checked")
    watch_due=cap>1 or not last_watch or last_watch < prior.get("backfill_checked", "")
    if watch_due:
        watch=await poll_marketaux_head(now,watch=True)
        if watch["status"] in {"rate_limited","authentication_failed","access_denied","subscription_restricted"}:
            _record("marketaux",dict(store.get_record(SOURCE_STATE,"marketaux") or {},
                                   checked=_stamp(now),status=watch["status"],http_status=watch.get("http_status")))
            return
    remaining=cap-int(watch_due)
    if remaining:
        state=store.get_record(SOURCE_STATE,"marketaux") or {}
        state["backfill_checked"]=_stamp(now)
        await poll_marketaux(now,state,page_cap=remaining)


async def scheduled(minutes):
    import logging
    while True:
        async def run_source(source):
            try:
                # A slow or unavailable public source must not prevent other
                # sources from importing. Keep Marketaux's own quota ordering.
                async with asyncio.timeout(90):
                    if source=="marketaux":
                        await marketaux_cycle(datetime.now(timezone.utc))
                    else:
                        await poll_source(source)
            except Exception:
                logging.getLogger(__name__).warning("News poll/storage unavailable: %s", source)
        await asyncio.gather(*(run_source(source) for source in
            (["fed","ecb"] + (["sec"] if os.getenv("SEC_USER_AGENT") else []) +
             (["marketaux"] if os.getenv("MARKETAUX_API_KEY") else []))))
        if os.getenv("LIVE_DAILY_REACTIONS") == "1":
            try:
                await public_observations()
            except Exception:
                logging.getLogger(__name__).warning("Public news observations unavailable")
        await asyncio.sleep(minutes * 60)


async def scheduled_calendar():
    import economic_calendar
    import logging

    while True:
        for refresh in (economic_calendar.refresh, economic_calendar.refresh_fomc, economic_calendar.refresh_bea, economic_calendar.refresh_ecb):
            try:
                await refresh()
            except Exception:
                logging.getLogger(__name__).warning("Economic calendar refresh failed")
        await asyncio.sleep(30 * 60)


async def public_observations():
    import live_context
    import live_market
    import observed
    registry = await asyncio.to_thread(live_market.registry)
    items = await asyncio.to_thread(live_context.recent_items, {}, registry)
    await asyncio.to_thread(observed.capture, items, registry)
    day = datetime.now(timezone.utc).date().isoformat()
    prior = store.get_record("news_outcome_jobs_v1", day)
    if prior and prior.get("status") in ("success", "partial"):
        return prior
    # Reserve once a day (separate from server-book close jobs); retry once
    # after crash via a short lease on the next scheduler cycle.
    with store.database(serialized=True) as sql:
        row = news_events.read(sql, "news_outcome_jobs_v1", day)
        if row and row.get("status") in ("success", "partial"):
            return row
        if row and row.get("status") == "running" and datetime.fromisoformat(row["at"]) > datetime.now(timezone.utc) - timedelta(minutes=30):
            return row
        store.archive_in(sql, "news_outcome_jobs_v1", {day: {"status": "running", "at": utc()}})
    result = await observed.daily({}, registry, public_scope=True)
    store.archive("news_outcome_jobs_v1", {day: dict(result, at=utc())})
    return result


def app_poll_interval():
    try:
        minutes = int(os.getenv("NEWS_INTERVAL_MINUTES", "30"))
    except ValueError:
        minutes = 0
    return minutes if minutes>=15 else 0


def polling_status():
    minutes = app_poll_interval()
    return dict(polling_enabled=bool(minutes), interval_minutes=minutes, local_model_configured=bool(os.getenv("OLLAMA_MODEL")))


@asynccontextmanager
async def lifespan(app):
    minutes=app_poll_interval()
    task = asyncio.create_task(scheduled(minutes)) if minutes else None
    calendar = asyncio.create_task(scheduled_calendar())
    model = os.getenv("OLLAMA_MODEL")
    worker = asyncio.create_task(news_events.worker(model)) if model else None
    try:
        yield
    finally:
        tasks = [t for t in (task, worker, calendar) if t]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


router = APIRouter(lifespan=lifespan)


@router.get("/news/schedule")
def schedule():
    persisted = {r["source"]: r for r in store.records("news_source_status_v1")}
    minutes=app_poll_interval()
    return dict(persisted, semantic_jobs=news_events.status(), queue=news_events.queue_report(),coverage=coverage(),
                scheduler=polling_status())


class Allocation(BaseModel):
    weights: list[float] = Field(min_length=len(assets), max_length=len(assets))


@router.post("/news/source/{source}")
async def source_feed(source: str, req: Allocation):
    if min(req.weights) < 0 or not abs(sum(req.weights) - 1) < 1e-8:
        raise HTTPException(422)
    return await feed(req.weights, await collect(source))


@router.post("/news/extract")
async def extract(article: Article):
    text = article.text.strip()
    if not text:
        raise HTTPException(422, "Empty article")
    cutoff = datetime.now(timezone.utc)
    if article.as_of:
        if article.as_of > cutoff:
            raise HTTPException(422, "Future publication")
        cutoff = article.as_of.astimezone(timezone.utc)
    started = time.perf_counter()
    try:
        async with asyncio.timeout(120):
            async with queue:
                excerpts = await asyncio.to_thread(context_for, text, cutoff, article.as_of is not None)
                key = hashlib.sha256(json.dumps([
                    PROMPT, os.getenv("OLLAMA_MODEL", ""), os.getenv("OLLAMA_URL", ""),
                    text, excerpts,
                ]).encode()).digest()
                if key in outputs:
                    return dict(outputs[key], cached=True)
                token = retrieval.set(excerpts)
                try:
                    for attempt in range(2):
                        try:
                            result = checked(await local_ai(text), text)
                            response = dict(
                                status="unverified_extraction",
                                result=result,
                                prompt=PROMPT,
                                context_count=len(excerpts),
                                elapsed_ms=round(
                                    (time.perf_counter() - started) * 1000
                                ),
                                attempts=attempt + 1,
                                cached=False,
                            )
                            outputs[key] = response
                            return response
                        except (TypeError, ValueError):
                            if attempt:
                                raise HTTPException(502, "No grounded extraction")
                finally:
                    retrieval.reset(token)
    except TimeoutError:
        raise HTTPException(504, "AI timeout")


@router.get("/news/history/{uid}")
def history(uid: str):
    from research_lab import for_news

    item = store.get_record("news", uid)
    if not item:
        raise HTTPException(404)
    return {
        s: for_news(
            item["title"],
            item["category"],
            s,
            datetime.fromisoformat(item["published"]),
        )
        for s in item["assets"]
    }
