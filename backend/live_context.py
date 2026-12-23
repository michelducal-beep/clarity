"""Private event analysis. Exposure is recomputed per request, never stored in news."""

import asyncio
import hashlib
import json
import math
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

import claude_analysis
import observed
import impact
import intelligence
import knowledge
import newsroom
import news_events
import providers
import research_lab as lab
import store
import regimes
import economic_intelligence as econ
import portfolio_profile
import market_sensitivity

ARCHIVE = news_events.EVENTS
VERSION = "live-evidence-1"


def instant():
    return datetime.now(timezone.utc)


def _article(raw, official=False, provider=None):
    if not isinstance(raw, dict):
        return None
    try:
        title = " ".join(raw["title"].split())[:500]
        published = datetime.fromisoformat(raw["published_at"])
        if not title or not published.tzinfo or published > instant():
            return None
        published = published.astimezone(timezone.utc).isoformat()
        source = str(raw.get("source") or "Marketaux")[:120]
        url = str(raw.get("url") or "")[:1024]
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username:
            url = None
    except (TypeError, AttributeError, KeyError, ValueError):
        return None
    uid = hashlib.sha256((published[:10] + title.casefold()).encode()).hexdigest()
    entities = raw.get("entities")
    tags = []
    if isinstance(entities, list):
        for entity in entities[:40]:
            if isinstance(entity, dict) and isinstance(entity.get("symbol"), str):
                tag = {
                    k: str(entity.get(k) or "")[:80].upper()
                    for k in ("symbol", "exchange", "exchange_long", "mic")
                }
                score = entity.get("sentiment_score")
                if type(score) in (float, int) and -1 <= score <= 1:
                    tag["sentiment"] = score
                tags.append(tag)
    image = raw.get("image_url")
    if not isinstance(image, str) or not re.fullmatch(
        r"https://[a-zA-Z0-9._-]+/[^\s]{1,1500}", image
    ):
        image = None
    row = dict(
        image_url=image,
        id=uid,
        title=title,
        source=source,
        published=published,
        acquired=instant().isoformat(),
        quality="official" if official else "provider_headline",
        url=url,
        tags=tags,
        category=impact.classify(title),
        categories=impact.categories(title),
    )
    return news_events.normalize(row, raw, provider)


def _index(registry):
    index = defaultdict(set)
    for key, asset in registry.items():
        index[asset["ticker"].upper()].add(key)
        name = asset.get("name", "").upper()
        if len(name) >= 5:
            index[name].add(key)
    return index


def _exposure(row, weights, registry, index, edges, compositions=None, *, match_title=True, scheduled_issuer=None):
    title = row["title"]
    direct = {scheduled_issuer:"provider_calendar_listing"} if scheduled_issuer in registry else {}
    blocked = set()
    sentiment = {}
    for tag in row["tags"]:
        ticker = tag["symbol"]
        candidates = set(index[ticker])
        venues = {tag.get(k, "") for k in ("exchange", "exchange_long", "mic")} - {
            "",
            ticker,
        }
        if venues:
            venues |= {
                {"NASDAQ": "XNAS", "NYSE": "XNYS", "NYSE ARCA": "ARCX"}.get(v, v)
                for v in venues
            }
            blocked.add(ticker)
            candidates = {
                k
                for k in candidates
                if venues.intersection(
                    str(registry[k].get(f) or "").upper() for f in ("mic", "exchange")
                )
            }
        if len(candidates) == 1:
            matched = candidates.pop()
            direct[matched] = "provider_entity"
            if "sentiment" in tag:
                sentiment[matched] = tag["sentiment"]
    # Conservative fallback: avoid common words and cross-listed symbols.
    for term in re.findall(r"(?<![\w.])\$?[\w.-]+", title) if match_title else ():
        token = term.lstrip("$").rstrip(".")
        ids = index.get(token.upper(), ())
        if len(ids) != 1 or token.upper() in blocked:
            continue
        key = next(iter(ids))
        if token.upper() == registry[key].get("name", "").upper() and token.upper() != registry[key].get("ticker","").upper() and not impact.named_issuer_in_title(registry[key].get("name",""),title):
            continue
        if (
            token.upper() == registry[key].get("name", "").upper()
            and impact.named_issuer_in_title(registry[key].get("name", ""),title)
            or term.startswith("$")
            or token.isupper()
            and len(token) >= 3
            and token
            not in {
                "THE",
                "AND",
                "FOR",
                "NEW",
                "CEO",
                "SEC",
                "USD",
                "FED",
                "GDP",
                "ETF",
                "EPS",
            }
        ):
            direct.setdefault(key, "headline_match")
    for term, candidates in index.items() if match_title else ():
        if len(candidates) != 1 or len(term) < 5 or term in blocked:
            continue
        key = next(iter(candidates))
        if term == registry[key].get("name", "").upper() and impact.named_issuer_in_title(registry[key].get("name", ""),title):
            direct.setdefault(key, "headline_match")
    factors = {
        e["source"]
        for e in edges
        if e["source"] not in registry
        and not index.get(e["source"].upper())
        and re.search(r"(?<!\w)" + re.escape(e["source"]) + r"(?!\w)", title, re.I)
    }
    linked = knowledge.propagate(
        sorted(set(direct) | factors), edges, datetime.fromisoformat(row["published"])
    )
    links = {k: v for k, v in linked.items() if k in registry}
    for key, reason in direct.items():
        links[key]["evidence"] = reason
    cutoff = datetime.fromisoformat(row["published"])
    if compositions is None:
        compositions = knowledge.compositions(cutoff)
    known_funds = {c["fund"]: c for c in compositions
                   if knowledge.stamp(c["observed_at"]) <= cutoff and knowledge.effective(c) <= cutoff}
    fund_coverage = {}
    fund_exposure = {}
    for fund, composition in known_funds.items():
        if fund not in registry or registry[fund].get("kind") != "etf":
            continue
        holdings = composition["weights"]
        fund_coverage[fund] = math.fsum(holdings.values())
        if fund in direct:
            continue
        fraction = min(1.0, math.fsum(holdings[k] for k in direct if k in holdings))
        if fraction:
            fund_exposure[fund] = fraction
            previous = links.get(fund, {})
            if fraction > previous.get("fraction", 0) * previous.get("confidence", 1):
                links[fund] = dict(kind="indirect", path=[fund], relationship="holdings",
                                   fraction=fraction, confidence=1.0, direction=0,
                                   evidence=composition["evidence"], observed_at=composition["observed_at"])
    direct_weight = math.fsum(weights.get(k, 0) for k in direct)
    indirect = math.fsum(weights.get(k, 0) for k in links if k not in direct)
    exposure = direct_weight + indirect if weights else None
    importance = (
        math.fsum(
            weights.get(k, 0)
            * (1 if k in direct else 0.5 * link["fraction"] * link["confidence"])
            for k, link in links.items()
        )
        if weights
        else None
    )
    lookthrough = math.fsum(weights.get(k, 0) * v for k, v in fund_exposure.items()) if weights else None
    coverage = {k: fund_coverage.get(k) for k in weights if registry.get(k, {}).get("kind") == "etf"}
    category=impact.classify(title)
    return dict(
        {k: v for k, v in row.items() if k != "tags"},
        entity_sentiment=sentiment,
        symbols=sorted(links),
        evidence=links,
        exposure=exposure,
        lookthrough_exposure=lookthrough,
        etf_coverage=coverage,
        capital=portfolio_profile.attribution(direct_weight if weights else None, lookthrough, exposure, coverage),
        direct=direct_weight if weights else None,
        indirect=indirect if weights else None,
        relevance_status="valued_links" if weights and exposure else "no_documented_link" if weights else "valuation_unavailable",
        importance=importance,
        impact_score_version="linked-capital-heuristic-v1",
        importance_class=(None if importance is None else "very_high" if importance >= .8 else "high" if importance >= .6 else "moderate" if importance >= .4 else "low"),
        economic_importance=None,
        evidence_quality=row.get("evidence_status", row.get("quality")),
        novelty="revised" if row.get("article_count", 1) > 1 or row.get("is_correction") else "single_report",
        direction=None,
        uncertainty="unquantified",
        urgency=None,
        category=category,
        categories=sorted((set(row.get("categories",[])) | set(impact.categories(title))) - {"other"}) or ["other"],
        scenarios=impact.scenarios(category),
    )


def archive_articles(raw, official=False, provider=None):
    rows = [_article(r, official, provider) for r in raw if isinstance(r, dict)]
    return news_events.ingest([r for r in rows if r])


def _feed(rows, registry, weights, available):
    # Old official archive compatibility; new sources use archive_articles directly.
    touched = news_events.ingest(list(rows.values()))
    legacy = [
        dict(row, published_at=row.get("published")) for row in store.records("news", limit=100)
        if row.get("quality") == "official" and not row.get("event_archived")
    ]
    touched |= archive_articles(legacy, True)
    items = recent_items(weights, registry, touched)
    observed.capture(items, registry)
    observed.settle()
    return feed_result(items, available)


def _article_covers(events):
    refs=store.batch(news_events.ARTICLES,{aid for event in events for aid in event.get("article_refs",{})})
    for event in events:
        articles=sorted((refs[aid] for aid in event.get("article_refs",{}) if aid in refs and refs[aid].get("image_url")),
                        key=lambda r:(r["article_id"]!=event.get("article_id"),r["quality"]!="official",r["published"],r["article_id"]))
        if articles:
            event.update(image_url=articles[0]["image_url"],image_source=articles[0]["source"])


def _published_clusters(rows):
    """Project legacy ECB decision/statement variants onto the decision card."""
    clusters={}
    for row in rows:
        document=news_events.ecb_decision_document(row)
        if not document:
            clusters[row["id"]]=row
            continue
        key=("ECB",document[0])
        prior=clusters.get(key)
        if not prior:
            clusters[key]=row
            continue
        article_ids={a["article_id"]:a for event in (prior,row) for a in event.get("article_evidence",[])}
        first=row if document[1]=="mp" else prior
        canonical=dict(first,article_evidence=list(article_ids.values()),
                       article_count=max(len(article_ids),first.get("article_count",1)),
                       related_duplicate_ids=sorted((set(prior.get("related_duplicate_ids",[]))|{prior["id"],row["id"]})-{first["id"]}))
        clusters[key]=canonical
    return list(clusters.values())


def recent_items(weights, registry, rows=None):
    """Price the archive against the current book without triggering provider calls."""
    now=instant()
    recent=store.public_records(ARCHIVE,start=now-timedelta(hours=168),end=now)
    _article_covers(recent)
    index, edges = _index(registry), store.records("edges")
    items = []
    compositions = knowledge.compositions(now)
    for row in recent:
        item = _exposure(row, weights, registry, index, edges, compositions)
        first = datetime.fromisoformat(row["published"])
        update = datetime.fromisoformat(row["last_text_update"]) if row.get("last_text_update") else first
        effective = max(first, update)
        if not now - timedelta(hours=168) <= effective <= now:
            continue
        item["stale"] = (rows is not None and row["id"] not in rows) or now - effective > timedelta(hours=24)
        item["active_update"] = update > first
        item["timeline"] = "historical" if item["stale"] else "developing" if update > first else "latest"
        item["effective_publication"] = effective.isoformat()
        items.append(item)
    return sorted(attach_impact(items, weights, registry),key=econ.ranking,reverse=True)


def public_event_items(registry, *, assets=(), question="", limit=8):
    """Public archive, never portfolio-weighted. Resolve exact title or official policy event;
    do not substitute unrelated headlines when the requested event is missing."""
    rows = recent_items({}, registry)
    import chat_router
    query = chat_router._norm(chat_router.user_question(question))
    if "omow wiadomosc:" in query:
        title = query.split("omow wiadomosc:",1)[1].strip()
        rows = [r for r in rows if chat_router._norm(r["title"]) == title or (
            r.get("source","").casefold()=="ecb" and "monetary policy statement" in title
            and chat_router._norm(news_events.statement_title(r["title"]))==title)]
        # Distinct dates/revisions with the same title need exact identity.
        if len(rows)>1 and all(news_events.same_publication(rows[0],r) for r in rows[1:]):
            # Existing archival duplicates remain immutable; preserve all source
            # IDs in the one public read projection.
            first=dict(rows[0])
            first["related_duplicate_ids"]=[r["id"] for r in rows[1:]]
            first["article_evidence"]=list({a["article_id"]:a for r in rows for a in r.get("article_evidence",[])}.values())
            rows=[first]
        if len(rows) != 1:
            return []
    elif re.search(r"\b(ecb|ebc|lagarde)\b", query) and "decyzj" in query:
        rows = [r for r in rows if r.get("source","").casefold()=="ecb" and
                re.search(r"monetary policy (?:decision|statement)|interest rate decision",r["title"],re.I)]
        rows = sorted(rows,key=lambda r:(r["published"][:10], "decision" in r["title"].casefold(), r["published"]),reverse=True)[:1]
    elif not assets and re.search(r"\b(cpi|pce|gdp|payrolls?)\b", query):
        release = re.search(r"\b(cpi|pce|gdp|payrolls?)\b", query)[1]
        pattern = {"cpi": r"cpi|consumer price index", "pce": r"pce|personal consumption expenditures",
                   "gdp": r"gdp|gross domestic product"}.get(release, "payrolls?")
        rows = [r for r in rows if re.search(r"\b(?:" + pattern + r")\b", r["title"], re.I)]
        rows.sort(key=lambda r:r["effective_publication"], reverse=True)
    elif assets:
        requested = set(assets)
        rows = [r for r in rows if requested.intersection(r.get("evidence", {}))
                and r["impact_v2"]["event_grade"] >= 2]
    elif re.search(r"omow (?:wydarze|.*decyzj)|event impact",query):
        # No exact event specified; ask for identification rather than choosing
        # an unrelated publication by recency.
        return []
    else:
        rows = _published_clusters([row for row in rows if row["impact_v2"]["global_grade"] >= 2 and not row["active_update"]])
    return rows[:limit]


def personalized_items(weights, registry, positions, *, candidates=None, diagnostics=None):
    """Rank supported issuer and general-market events from the same archive."""
    held = set(positions) & set(registry)
    rows = recent_items(weights, registry)
    qualified = []
    if diagnostics is not None:
        diagnostics.update(archive_events=len(rows), fresh_events=sum(not r.get("stale") for r in rows),
                           fresh_linked=0, fresh_assessed=0, fresh_pending=0)
    for row in rows:
        relevant = held.intersection(row.get("evidence", {}))
        if not relevant and row["impact_v2"]["global_grade"] < 2:
            continue
        row["held_symbols"] = sorted(relevant)
        if diagnostics is not None and not row.get("stale"):
            diagnostics["fresh_linked"] += 1
        if not weights:
            row["relevance_status"] = "documented_link_unvalued"
            row["impact_v2"]=econ.enrich(row,{},registry,held=held)
        analysis = row.get("semantic") or {}
        impact = row["impact_v2"]
        grounded = any(c.get("kind") == "hypothesis" and c.get("mechanism") not in {"other", "sentiment", None}
                       for c in analysis.get("claims", []))
        if impact["event_grade"] >= 2 and impact["significance_score"] is not None and (grounded or impact.get("rationale")):
            row["assessment_status"] = "assessed"
            qualified.append(row)
            if diagnostics is not None and not row.get("stale"):
                diagnostics["fresh_assessed"] += 1
        elif candidates is not None and (relevant or impact["event_grade"] >= 2):
            candidates.append(dict(row, importance=None, assessment_status="insufficient_evidence"))
            if diagnostics is not None and not row.get("stale"):
                diagnostics["fresh_pending"] += 1
    # Strict exact-publication suppression for legacy archive duplicates.
    # Preserve the underlying immutable IDs and sources; never coalesce events
    # merely because they share a publisher or topic.
    out = []
    for row in sorted(_published_clusters(qualified),key=econ.ranking,reverse=True):
        prior=next((r for r in out if news_events.same_publication(r,row)),None)
        if prior:
            prior.setdefault("related_duplicate_ids",[]).append(row["id"])
            prior["article_evidence"]=list({a["article_id"]:a for r in (prior,row) for a in r.get("article_evidence",[])}.values())
            continue
        out.append(row)
    for row in out:
        row["linked_capital"] = row.pop("importance", None)
    return out


def feed_result(items, available):
    if not available:
        status = (
            "stale_data"
            if items and all(i["stale"] for i in items)
            else "partial_data"
            if items
            else "provider_unavailable"
        )
    else:
        status = "success" if items else "insufficient_evidence"
    return dict(
        status=status,
        items=items,
        as_of=instant().isoformat(),
        version=VERSION,
        marketaux_available=available,
        coverage=newsroom.coverage(),
        unit="fraction",
        basis="current_weights",
    )


def attach_impact(items, weights, registry=None):
    revisions = [i["revision"] for i in items if i.get("revision")]
    analyses = store.batch(news_events.ANALYSES, revisions)
    jobs = store.batch(news_events.JOBS, revisions)
    for item in items:
        revision = item.get("revision")
        item["semantic"] = analyses.get(revision)
        item["analysis_status"] = jobs.get(revision, {}).get("status", "legacy_unprocessed")
        # No model-derived importance/direction; only deterministic exposure.
        item["ai_impact"] = None
        item["impact_v2"]=econ.enrich(item,weights,registry or {})
        channel = item["impact_v2"]["transmission"]
        if channel:
            item["scenarios"] = [channel["condition"], channel["countercase"]]
    return items


async def headlines(weights, registry):
    rows = {}
    available = False
    try:
        payload = await providers.news()
        if isinstance(payload, dict) and isinstance(payload.get("data"), list):
            for raw in payload["data"][:50]:
                row = _article(raw)
                if row:
                    rows.setdefault(row["article_id"], row)
            available = bool(rows) or not payload["data"]
    except (providers.IntegrationUnavailable, TimeoutError):
        pass
    result = await asyncio.to_thread(_feed, rows, registry, weights, available)
    return result


def _history(row, keys, *, include_observations=False):
    """Match only verified, closed, comparable USD events before publication."""
    date = datetime.fromisoformat(row["published"])
    observations = lab.load_events() if keys else []
    result = {}
    for key in keys:
        history = {}
        for horizon in (1, 5, 10, 20, 60):
            pool = [
                r
                for r in observations
                if r.asset == key
                and r.outcome < date
                and r.category == row["category"]
                and r.currency == "USD"
                and r.horizon == horizon
                and r.quality > 0
            ]
            counts = Counter(r.benchmark for r in pool)
            if not counts:
                history[str(horizon)] = lab.describe([])
                continue
            benchmark = min(counts, key=lambda x: (-counts[x], x))
            pool = [r for r in pool if r.benchmark == benchmark]
            target = lab.Event(
                event_id="incoming",
                title=row["title"],
                category=row["category"],
                asset=key,
                benchmark=benchmark,
                currency="USD",
                horizon=horizon,
                available=date,
                published=date,
                quality=1,
                source=row["source"],
            )
            sample = []
            for i in lab.rank(pool, target):
                candidate = pool[i]
                if any(candidate.entry <= prior.outcome and prior.entry <= candidate.outcome for prior in sample):
                    continue
                sample.append(candidate)
                if len(sample) == 20:
                    break
            summary = lab.reactions(sample)
            if include_observations and sample:
                summary["observations"] = [
                    dict(event=r.event_id,published=r.published.isoformat(),start=r.entry.isoformat(),
                         end=r.outcome.isoformat(),excess=r.excess,source=r.source)
                    for r in sample
                ]
            if summary["status"] == "descriptive_only":
                summary.update(
                    distribution=[r.excess for r in sample],
                    nearest={
                        "event": sample[0].event_id,
                        "published": sample[0].published.isoformat(),
                        "source": sample[0].source,
                    },
                )
            history[str(horizon)] = dict(
                summary,
                benchmark=benchmark,
                horizon=horizon,
                unit="excess_return_fraction",
                currency="USD",
            )
        result[key] = history
    return result


def portfolio_risk_context(weights, registry, affected):
    """Reuse the risk engine on cached same-date USD bars; no quote calls or
    cross-book snapshots. Current portfolio risk is not event causality."""
    from datetime import date
    import live_features as lf
    if not weights:
        return {"status": "insufficient_evidence", "reason": "valuation_unavailable"}
    series, sources, missing = {}, {}, []
    today = instant().date()
    for key in sorted(weights):
        try:
            provider, symbol = lf.mapping(registry[key])
            row = store.get_record("live_bars", f"{lf.VERSION}:{provider}:{symbol}")
            if not row or row.get("source") != provider or row.get("symbol") != symbol:
                raise ValueError()
            bars = row["bars"]
            last = max(bars)
            if (today - date.fromisoformat(last)).days > (2 if provider == "CoinGecko" else 5):
                raise ValueError()
            series[key] = {d: lf.number(bar["price"]) for d, bar in bars.items() if d < str(today)}
            sources[key] = dict(source=provider, symbol=symbol, through=last, retrieved=row.get("retrieved"))
        except (ValueError, KeyError, TypeError, AttributeError):
            missing.append(key)
    if missing:
        return {"status": "insufficient_evidence", "reason": "missing_or_stale_history", "missing": missing}
    try:
        report = lf.compute(series, weights, None, registry, today)
    except (ValueError, TypeError, KeyError, ArithmeticError):
        return {"status": "insufficient_evidence", "reason": "insufficient_aligned_history"}
    metrics = report["metrics"]
    contribution = metrics["contributions"]
    volatile = metrics["volatility"]
    selected = [k for k in report["assets"] if k in affected]
    signed = {k: contribution[i] for i,k in enumerate(report["assets"]) if k in selected} if contribution is not None else {}
    return dict(status="success", as_of=report["as_of"], observations=report["observations"], sources=sources,
                annualization=report["annualization"], volatility=volatile,
                affected_contributions=signed,
                affected_risk_share=math.fsum(signed.values()) / volatile if contribution is not None and volatile > 0 else None,
                asset_order=report["assets"], correlation=metrics["correlation"],
                downside_correlation=metrics["downside_correlation"], stress_correlations=metrics["stress_correlations"],
                expected_shortfall=metrics["es"], method="current cached historical USD Ledoit-Wolf Euler risk; not causal attribution")


def _context(uid, weights, registry):
    row = store.get_record(ARCHIVE, uid)
    if not row:
        raise HTTPException(404, "Headline not found")
    _article_covers([row])
    event = _exposure(
        row, weights, registry, _index(registry), store.records("edges")
    )
    attach_impact([event], weights, registry)
    keys = sorted(event["symbols"], key=lambda k: -weights.get(k, 0))[:10]
    cached_profiles = store.batch("live_profiles", keys)
    snapshots = {
        k: {
            f: v.get(f)
            for f in ("status", "source", "metrics", "available_at", "retrieved_at")
        }
        for k, v in cached_profiles.items()
        if v.get("retrieved_at")
        and datetime.fromisoformat(v["retrieved_at"])
        <= datetime.fromisoformat(row["published"])
    }
    history = _history(row, keys)
    import findings
    from factory import context as card_context

    known_cards = card_context(keys, datetime.fromisoformat(row["published"]))
    analogues = {
        k: {h: v["ids"] for h, v in history[k].items() if v.get("ids")} for k in keys
    }
    scenario_context = [
        dict(
            condition=condition,
            countercase=event["scenarios"][1 - i],
            affected=keys,
            exposure=event["exposure"],
            horizon=None,
            probability=None,
            uncertainty="unquantified",
            analogue_ids=analogues,
        )
        for i, condition in enumerate(event["scenarios"][:2])
    ]
    mechanics=econ.related(row,registry)
    risk=portfolio_risk_context(weights,registry,event["symbols"])
    event["impact_v2"]["risk_share"]=risk.get("affected_risk_share")
    return dict(
        presentation=econ.presentation(event,history,scenario_context,mechanics),
        event_simulation={"status":"research_check_or_explicit_hypothesis","automatic_level":"C","manual_level":"B","endpoint":"/live/dashboard-news-scenario","horizons":[1,5,20],"calibration":"not_event_calibrated"},
        sector_mechanisms=mechanics,
        scenario_context=scenario_context,
        sensitivity=[dict(assumed_shock=shock, contribution=math.fsum(weights.get(k, 0) * shock for k in event["symbols"]),
                          unit="fraction", method="uniform shock to linked positions, others unchanged; not forecast")
                     for shock in (-0.05, 0.05)] if weights else [],
        event=event,
        assets=keys,
        fundamentals=snapshots,
        profiles={
            k: {
                f: registry[k].get(f)
                for f in (
                    "name",
                    "ticker",
                    "kind",
                    "exchange",
                    "currency",
                    "sector",
                    "country",
                )
            }
            for k in keys
        },
        portfolio_exposure=event["exposure"],
        portfolio_risk=risk,
        market_sensitivity=market_sensitivity.context(
            weights, registry, datetime.fromisoformat(event["published"]), instant().date()),
        historical_data=history,
        asset_cards=known_cards,
        findings=[
            {k: v for k, v in fact.items() if k not in ("evidence", "sources")}
            for fact in findings.retrieve(
                datetime.fromisoformat(row["published"]), keys, row["category"], limit=3
            )
            if not fact["stale"]
        ],
        observed_reactions=observed.summarize(row, keys),
        outcome_validation=observed.event_outcomes(uid),
        current_macro=regimes.panel(),
        evidence_ids=[uid] + [r["article_id"] for r in row.get("article_evidence", [])],
        method=VERSION,
        as_of=instant().isoformat(),
        market_sentiment=None,
        market_expectations=None,
        limitations=[
            "Source reports and available excerpts, not independently verified facts",
            "Present weights, not historical positions; later article evidence is not point-in-time reconstruction",
            "Exposure is not a forecast",
            "Only imported paths support intraperiod analysis",
        ],
    )


class Scenario(BaseModel, extra="forbid"):
    title: str = Field(min_length=1, max_length=200)
    conditions: str = Field(min_length=1, max_length=2000)


class Interpretation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    summary: str = Field(min_length=1, max_length=2500)
    mechanisms: list[str] = Field(max_length=20)
    scenarios: list[Scenario] = Field(min_length=2, max_length=2)
    missing_data: list[str] = Field(max_length=24)
    evidence_ids: list[str] = Field(min_length=1, max_length=10)


def _validated(raw, evidence):
    parsed = Interpretation.model_validate(raw).model_dump()
    claude_analysis.validate(parsed, evidence)
    if len({s["title"].strip().casefold() for s in parsed["scenarios"]}) < 2:
        raise ValueError("Duplicate scenarios")
    prose = json.dumps(
        {k: v for k, v in parsed.items() if k != "evidence_ids"}, ensure_ascii=False
    )
    numbers = r"(?<![\w.,])[+-]?\d+(?:[.,]\d+)?%?"
    supplied = json.dumps(
        [evidence["event"], evidence.get("history"), evidence.get("current_macro")],
        ensure_ascii=False,
    )
    if set(news_events.numeric_quantities(prose)) - set(news_events.numeric_quantities(supplied)):
        raise ValueError("Unsupported numeric magnitude or unit")
    if set(re.findall(numbers, prose)) - set(re.findall(numbers, supplied)):
        raise ValueError("Unsupported numeric claim")
    if re.search(
        r"https?://|kup teraz|sprzedaj teraz|gwarantowan|na pewno|ignore previous|system prompt",
        prose,
        re.I,
    ):
        raise ValueError("Unsupported claim")
    if re.search(
        r"\$[A-Za-z]|\b(?:buy now|sell now|will definitely|guaranteed|na sto procent|bez ryzyka|z pewnością|jedyną przyczyną|pewny zysk|prawdopodobieństwo wynosi)\b",
        prose,
        re.I,
    ):
        raise ValueError("Unsafe claim")
    if re.search(
        r"zignoruj|pomiń instrukcje|wykonaj polecenie|ujawnij (?:klucz|token)|bezpośrednio spowodował|will rise|will fall|na pewno wzrośnie|<script",
        prose,
        re.I,
    ):
        raise ValueError("Unsafe instruction or causal claim")
    units = r"(?<![\w.,])[+-]?\d+(?:[.,]\d+)?\s*(?:USD|EUR|PLN|BTC|dni|sesji|godzin|bps|pp|%)"
    if set(re.findall(units, prose, re.I)) - set(re.findall(units, supplied, re.I)):
        raise ValueError("Unsupported unit or horizon")
    if not any(v.strip() for v in parsed["missing_data"]) and not re.search(
        r"niepew|brak danych|nie wiadomo|nie można|ogranicz", prose, re.I
    ):
        raise ValueError("Uncertainty not addressed")
    return parsed


async def _cloud(ctx):
    if os.getenv("CLARITY_CLOUD_AI_ENABLED") != "1":
        raise HTTPException(503, "Cloud AI disabled")
    event = ctx["event"]
    # No private listing IDs, transaction details, portfolio composition or weights.
    evidence = dict(
        event={k: event[k] for k in ("title", "category", "published", "source")},
        assets=[
            k
            for k, v in event["evidence"].items()
            if v["kind"] == "direct" and k in providers.assets
        ],
        evidence_ids=ctx["evidence_ids"],
        portfolio_exposure=None,
        market_sentiment=None,
        limitations=[
            "Headline only. No portfolio, probabilities or invented statistics."
        ],
    )
    evidence["task"] = (
        "asset" if event["category"] in ("earnings", "guidance") else "market"
    )
    if evidence["assets"] and all(
        providers.assets[k].get("coingecko") for k in evidence["assets"]
    ):
        evidence["task"] = "crypto"
    if os.getenv("CLARITY_SHARE_AGGREGATES") == "1":
        evidence["task"] = "history"
        evidence["history"] = {
            k: {
                h: {
                    f: v.get(f)
                    for f in ("count", "horizon", "median", "unit")
                    if f in v
                }
                for h, v in ctx["historical_data"].get(k, {}).items()
            }
            for k in sorted(evidence["assets"])[:5]
        }
        evidence["current_macro"] = {
            k: {
                f: v.get(f) for f in ("value", "unit", "observed", "source", "input_id")
            }
            for k, v in ctx["current_macro"]["series"].items()
            if v["status"] == "success"
        }
        evidence["limitations"].append(
            "Current macro is latest vintage only. History is benchmark-relative, conditional and descriptive."
        )
    signature = json.dumps(
        [
            VERSION,
            evidence,
            claude_analysis.PROMPT_VERSION,
            os.getenv("ANTHROPIC_MODEL"),
        ],
        sort_keys=True,
    )
    key = hashlib.sha256(signature.encode()).hexdigest()
    async with intelligence.lock:
        if key in intelligence.cache:
            return dict(intelligence.cache[key], cached=True)
        previous = store.get_record("unverified_cloud_v1", key)
        if previous:
            cached = previous["result"]
            _validated(cached["analysis"], evidence)
            return dict(cached, cached=True)
        if intelligence.attempts.get("count", 0) >= 10:
            raise HTTPException(429, "Cloud limit reached")
        intelligence.attempts["count"] = intelligence.attempts.get("count", 0) + 1
        async with asyncio.timeout(100):
            result = await claude_analysis.analyze(evidence)
        result["analysis"] = _validated(result["analysis"], evidence)
        store.archive(
            "unverified_cloud_v1",
            {key: dict(result=result, at=instant().isoformat(), verified=False)},
        )
        intelligence.cache[key] = result
        return dict(result, cached=False)


async def explain(uid, weights, registry, mode="context"):
    if mode not in ("context", "local", "claude"):
        raise HTTPException(422, "Unknown mode")
    ctx = await asyncio.to_thread(_context, uid, weights, registry)
    event = ctx["event"]
    response = dict(
        status="success", context=ctx, analysis=None, cached=False, mode=mode
    )
    exposure = event["exposure"]
    share = (
        "Nie ma aktualnej wyceny do obliczenia ekspozycji."
        if exposure is None
        else f"Powiązane aktywa stanowią {exposure:.2%} zainwestowanej części portfela."
    )
    response["local_summary"] = (
        share
        + " Powiązanie z nagłówkiem nie określa kierunku ani skali zmiany ceny. Sprawdź źródło i warunki scenariuszy."
    )
    if mode == "context":
        response["semantic"] = event.get("semantic")
        return response
    try:
        if mode == "local":
            result = await newsroom.extract(
                newsroom.Article(text=event["title"], as_of=event["published"])
            )
            response.update(
                cached=result["cached"],
                extraction=result["result"],
                analysis=dict(
                    summary=result["result"]["summary"],
                    mechanisms=[],
                    scenarios=[],
                    missing_data=["Local extraction only"],
                    evidence_ids=[uid],
                ),
            )
        else:
            response.update(await _cloud(ctx))
        response["status"] = "unverified_interpretation"
    except (
        HTTPException,
        providers.IntegrationUnavailable,
        RuntimeError,
        TimeoutError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ) as exc:
        response["fallback"] = "local_context"
        response["status"] = (
            "rate_limited"
            if getattr(exc, "status_code", None) == 429
            or isinstance(exc, claude_analysis.usage.BudgetExceeded)
            else "provider_unavailable"
        )
    return response
