"""Bounded public Fed archive index, date-only evidence (NOT live event timestamps).
Preserve exact source title, URL, source date and retrieval separately.
No price history, extrapolated time or model-generated metadata.
"""
from collections import defaultdict, deque
from datetime import datetime, timezone
from html.parser import HTMLParser
import re
from urllib.parse import urljoin

import providers
import news_events

ROOT = "https://www.federalreserve.gov"
VERSION = "fed-public-index-v1"


class FedIndex(HTMLParser):
    def __init__(self, year):
        super().__init__(convert_charrefs=True)
        self.year = year
        self.date = None
        self.mode = None
        self.buffer = []
        self.href = None
        self.rows = []
        self.category = False
        self.pending = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "time":
            self.mode, self.buffer = "date", []
        elif tag == "a" and self.date and re.fullmatch(r"/newsevents/pressreleases/[a-z]+\d{8}[a-z0-9]*\.htm", attrs.get("href", "")):
            self.mode, self.buffer, self.href = "title", [], attrs["href"]
        elif tag == "p" and "eventlist__press" in attrs.get("class", "").split():
            self.mode, self.buffer = "category", []

    def handle_data(self, data):
        if self.mode:
            self.buffer.append(data)

    def handle_endtag(self, tag):
        if self.mode == "date" and tag == "time":
            try:
                self.date = datetime.strptime("".join(self.buffer).strip(), "%m/%d/%Y").date()
                if self.date.year != self.year:
                    self.date = None
            except ValueError:
                self.date = None
            self.mode = None
        elif self.mode == "title" and tag == "a":
            title = " ".join("".join(self.buffer).split())
            # URL includes the release date; verify against index date.
            if title and self.date and self.date.strftime("%Y%m%d") in self.href:
                self.pending = dict(title=title, url=urljoin(ROOT, self.href), publication_date=self.date.isoformat(),
                                    publication_precision="date", source="Fed", source_status="recognized_official_channel",
                                    content_status="headline_only")
            else:
                self.pending = None
            self.mode = None
        elif self.mode == "category" and tag == "p":
            if self.pending:
                self.pending["source_category"] = " ".join("".join(self.buffer).split())
                self.rows.append(self.pending)
                self.pending = None
            self.mode = None


def parse_index(raw, year):
    parser = FedIndex(year)
    parser.feed(raw.decode("utf-8-sig"))
    rows = {r["url"]: r for r in parser.rows}
    if not rows:
        raise ValueError("Fed archive index contains no recognized releases")
    return sorted(rows.values(),key=lambda r:(r["publication_date"],r["url"]))


async def fetch_index(year):
    if not 2015 <= year < datetime.now(timezone.utc).year:
        raise ValueError("Only completed archive years")
    url=f"{ROOT}/newsevents/pressreleases/{year}-press.htm"
    raw=await providers.fetch(url,{},raw=True)
    retrieved=datetime.now(timezone.utc).isoformat()
    rows=parse_index(raw,year)
    for r in rows:
        r.update(index_url=url,retrieved_at=retrieved)
    return rows


def stratified(rows, limit=60):
    # Deterministic round-robin over source categories, evenly spread across
    # their date ranges, without looking at algorithm or model outcomes.
    groups=defaultdict(list)
    for r in rows:
        groups[r["source_category"]].append(r)
    ordered={}
    for k,items in groups.items():
        items=sorted(items,key=lambda r: (r["publication_date"],r["url"]))
        # Reproducible, source-independent hash permutation over index IDs.
        ordered[k]=deque(sorted(items,key=lambda r:news_events.digest(r["url"])))
    chosen=[]
    while len(chosen)<limit and any(ordered.values()):
        for k in sorted(ordered):
            if len(chosen)>=limit:
                break
            if ordered[k]:
                chosen.append(ordered[k].popleft())
    return sorted(chosen,key=lambda r:(r["publication_date"],r["url"]))


async def collect_frozen():
    """Five capped public requests, no private or keyed providers."""
    years={2021:"development",2022:"development",2023:"regression",2024:"calibration",2025:"holdout"}
    records, reports = [], []
    for year, split in years.items():
        try:
            rows=await fetch_index(year)
            subset=stratified(rows)
            reports.append(dict(year=year, fetched=len(rows),selected=len(subset),status="success"))
            records.extend(dict(r,split=split,id=news_events.digest(r["url"])) for r in subset)
        except (ValueError,TypeError,providers.IntegrationUnavailable):
            reports.append(dict(year=year,status="unavailable",fetched=0,selected=0))
    return dict(version=VERSION,scope="official-date-only-headlines; no timestamp, market reaction or independent labels",
                years=reports,records=records,sha256=news_events.digest(records))


def frozen():
    import json
    from pathlib import Path
    data=json.loads(Path(__file__).with_name("news_historical_corpus.json").read_text(encoding="utf-8"))
    if data["version"]!=VERSION or news_events.digest(data["records"])!=data["sha256"]:
        raise ValueError("Frozen public corpus hash mismatch")
    return data


def parse_detail(raw, row):
    """Use the declared release time only, never infer midnight or market close."""
    from html import unescape
    from datetime import timedelta
    text=raw.decode("utf-8-sig")
    match=re.search(r'<p\s+class=["\x27]article__time["\x27][^>]*>([^<]+)',text,re.I)
    release=re.search(r'<p\s+class=["\x27]releaseTime["\x27][^>]*>([^<]+)',text,re.I)
    if not match or not release:
        return None
    date=datetime.strptime(unescape(match[1]).strip(),"%B %d, %Y").date()
    if date.isoformat()!=row["publication_date"]:
        return None
    label=" ".join(unescape(release[1]).split())
    stamp=re.fullmatch(r"For release at (\d{1,2}):(\d{2})\s*([ap])\.?m\.?\s+(EST|EDT)",label,re.I)
    if not stamp:
        return None
    h,m=int(stamp[1]),int(stamp[2])
    if not 1<=h<=12 or not 0<=m<=59:
        return None
    zone=timezone(timedelta(hours=-5 if stamp[4].upper()=="EST" else -4))
    published=datetime.combine(date,datetime.min.time(),zone).replace(hour=h%12+(12 if stamp[3].lower()=="p" else 0),minute=m)
    # Metadata description is explicitly a source excerpt, not full text.
    class Meta(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.data={}
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if tag=="meta" and a.get("property") in ("og:url","og:title","og:description"):
                self.data[a["property"]]=a.get("content","")
    parser=Meta()
    parser.feed(text)
    if parser.data.get("og:url")!=row["url"] or not parser.data.get("og:title"):
        return None
    title=" ".join(parser.data["og:title"].split())
    return dict(title=title,url=row["url"],source="Fed",published_at=published.astimezone(timezone.utc).isoformat(),
                description=" ".join(parser.data.get("og:description","").split())[:800],
                corpus_id=row["id"],publication_precision="minute_declared_release",release_time_evidence=label,
                detail_retrieved_at=datetime.now(timezone.utc).isoformat(),scope="retrospective_source_replay")


async def enrich_holdout(limit=30, *, offset=0):
    """Explicit, bounded owner-run request. No keys, no production ingestion."""
    import asyncio
    if not 1<=limit<=60 or not 0<=offset<60 or offset+limit>60:
        raise ValueError("Historical detail window must fit 60 holdout items")
    rows=[r for r in frozen()["records"] if r["split"]=="holdout"][offset:offset+limit]
    async def one(row):
        try:
            raw=await providers.fetch(row["url"],{},raw=True)
            result=parse_detail(raw,row)
            return result, "accepted" if result else "missing_or_unverified_release_time"
        except (providers.IntegrationUnavailable,ValueError,TypeError):
            return None,"unavailable"
    # Gateway pool and persisted provider counters still apply. Pace bounded
    # batches to avoid using all request slots in one burst.
    outcomes=[]
    for i in range(0,len(rows),3):
        outcomes.extend(await asyncio.gather(*(one(r) for r in rows[i:i+3])))
    from collections import Counter
    accepted=[r for r,status in outcomes if r]
    return accepted,dict(requested=len(rows),actual_counts=dict(Counter(status for _,status in outcomes)),
                         accepted=len(accepted),scope="official announced minute, retrospective excerpt; no return labels")


def frozen_details():
    import json
    from pathlib import Path
    data=json.loads(Path(__file__).with_name("news_historical_details.json").read_text(encoding="utf-8"))
    lookup={r["id"]:r for r in frozen()["records"] if r["split"]=="holdout"}
    if news_events.digest(data["records"])!=data["sha256"]:
        raise ValueError("Frozen detail digest mismatch")
    if any(r["corpus_id"] not in lookup or r["url"]!=lookup[r["corpus_id"]]["url"]
           or r["publication_precision"]!="minute_declared_release" for r in data["records"]):
        raise ValueError("Unbound historical detail")
    return data
