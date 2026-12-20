"""Official BLS release schedule, separate from published news.

The supported feed is deliberately narrow; do not infer missing dates or treat a
withdrawn appointment as a published event. Public source, no position data.
"""
import asyncio
import hashlib
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import providers
import store

URL="https://www.bls.gov/schedule/news_release/bls.ics"
SOURCE="BLS"
CURRENT="economic_calendar_snapshot_v1"
REVISIONS="economic_calendar_revisions_v1"
UTC=timezone.utc


def _time(value, params):
    if value.endswith("Z"):
        return datetime.strptime(value,"%Y%m%dT%H%M%SZ").replace(tzinfo=UTC),"UTC"
    if params not in ("TZID=US-Eastern","TZID=America/New_York"):
        raise ValueError("unsupported or missing event timezone")
    local=datetime.strptime(value,"%Y%m%dT%H%M%S")
    zone=ZoneInfo("America/New_York")
    a,b=local.replace(tzinfo=zone,fold=0),local.replace(tzinfo=zone,fold=1)
    if a.utcoffset()!=b.utcoffset():
        raise ValueError("ambiguous or nonexistent local time")
    return a.astimezone(UTC),"America/New_York"


def parse_bls(raw, retrieved):
    if not isinstance(raw,bytes) or len(raw)>2_000_000 or retrieved.tzinfo is None:
        raise ValueError("invalid calendar payload")
    text=raw.decode("utf-8-sig",errors="strict")
    lines=re.sub(r"\r?\n[ \t]","",text).splitlines()
    if not lines or lines[0]!="BEGIN:VCALENDAR" or lines[-1]!="END:VCALENDAR" or not any("Bureau of Labor Statistics" in line for line in lines[:10]):
        raise ValueError("invalid calendar identity")
    rows={};invalid=0;fields=None
    for line in lines:
        if line=="BEGIN:VEVENT":
            if fields is not None: raise ValueError("nested VEVENT")
            fields={};continue
        if line=="END:VEVENT":
            if fields is None: raise ValueError("unmatched VEVENT")
            try:
                uid=fields["UID"][1];title=fields["SUMMARY"][1]
                if not 1<=len(uid)<=250 or not 1<=len(title)<=250 or any(ord(x)<32 for x in title): raise ValueError()
                if "RRULE" in fields or "RECURRENCE-ID" in fields: raise ValueError()
                params,value=fields["DTSTART"]
                when,tz=_time(value,params)
                state=fields.get("STATUS",("","CONFIRMED"))[1].upper()
                if state not in {"CONFIRMED","TENTATIVE","CANCELLED"}: raise ValueError()
                seq=int(fields.get("SEQUENCE",("","0"))[1])
                if seq<0: raise ValueError()
                identifier=hashlib.sha256((SOURCE+":"+uid).encode()).hexdigest()
                row=dict(id=identifier,title=title.replace("\\,",","), scheduled_at=when.isoformat(),
                         source=SOURCE,source_url=URL,original_time=value,timezone=tz,sequence=seq,
                         schedule_status=state.lower(),event_state="scheduled",kind="economic_release")
                revision=hashlib.sha256(repr(sorted(row.items())).encode()).hexdigest()
                row.update(revision=revision,retrieved_at=retrieved.isoformat())
                if identifier in rows:
                    prior=rows[identifier]
                    if prior["sequence"]>seq: pass
                    elif prior["sequence"]==seq and prior["revision"]!=revision: raise ValueError()
                    else: rows[identifier]=row
                else: rows[identifier]=row
            except (KeyError,ValueError,TypeError,OverflowError): invalid+=1
            fields=None;continue
        if fields is not None and ":" in line:
            name,value=line.split(":",1);key,_,params=name.partition(";")
            if key in {"UID","SUMMARY","DTSTART","STATUS","SEQUENCE","RRULE","RECURRENCE-ID"}:
                if key in fields: raise ValueError("duplicate event property")
                fields[key]=(params,value)
    if fields is not None or not rows: raise ValueError("missing events")
    return list(rows.values()),invalid


def _persist(rows, invalid, now):
    prior=store.get_record(CURRENT,SOURCE) or {}
    # Complete snapshot only: uncertain parse may not withdraw valid schedules.
    if invalid:
        store.archive(CURRENT,{SOURCE:dict(prior,status="partial_parse",attempted_at=now.isoformat(),invalid=invalid)})
        return dict(status="partial_parse",parsed=len(rows),invalid=invalid)
    with store.database(serialized=True) as sql:
        revisions={row["revision"]:row for row in rows if not sql("SELECT uid FROM archive WHERE kind=? AND uid=?",(REVISIONS,row["revision"])).fetchone()}
        # Preserve evidence that a previously scheduled upcoming entry
        # disappeared from the latest complete snapshot; disappearance is
        # not confirmation of cancellation.
        ids={r["id"] for r in rows}
        for old in prior.get("items",[]):
            if old["id"] not in ids and datetime.fromisoformat(old["scheduled_at"])>=now:
                withdrawal=hashlib.sha256((old["revision"]+":withdrawn").encode()).hexdigest()
                if not sql("SELECT uid FROM archive WHERE kind=? AND uid=?",(REVISIONS,withdrawal)).fetchone():
                    revisions[withdrawal]=dict(old,revision=withdrawal,schedule_status="withdrawn_unconfirmed",retrieved_at=now.isoformat())
        store.archive_in(sql,REVISIONS,revisions)
        store.archive_in(sql,CURRENT,{SOURCE:dict(status="success",source=SOURCE,source_url=URL,
                         attempted_at=now.isoformat(),last_success=now.isoformat(),items=rows,invalid=0)})
    return dict(status="success",parsed=len(rows),invalid=0)


async def refresh(now=None):
    now=now or datetime.now(UTC)
    prior=await asyncio.to_thread(store.get_record,CURRENT,SOURCE) or {}
    if prior.get("attempted_at"):
        elapsed=now-datetime.fromisoformat(prior["attempted_at"])
        if timedelta(0)<=elapsed<timedelta(hours=6 if prior.get("status")=="success" else .5):
            return dict(status=prior.get("status"),cached=True,parsed=len(prior.get("items",[])),invalid=prior.get("invalid"))
    try:
        raw=await providers.fetch(URL,{},raw=True)
        rows,invalid=await asyncio.to_thread(parse_bls,raw,now)
        return await asyncio.to_thread(_persist,rows,invalid,now)
    except (providers.IntegrationUnavailable,ValueError,UnicodeError,TypeError) as exc:
        prior=await asyncio.to_thread(store.get_record,CURRENT,SOURCE) or {}
        await asyncio.to_thread(store.archive,CURRENT,{SOURCE:dict(prior,status="provider_unavailable",attempted_at=now.isoformat(),error_type=type(exc).__name__)})
        return dict(status="provider_unavailable",error_type=type(exc).__name__)


def upcoming(now=None, days=14):
    now=now or datetime.now(UTC)
    row=store.get_record(CURRENT,SOURCE) or {}
    valid=row.get("status")=="success" and bool(row.get("last_success")) and timedelta(0)<=now-datetime.fromisoformat(row["last_success"])<=timedelta(days=2)
    items=[x for x in row.get("items",[]) if x.get("schedule_status")=="confirmed" and now<=datetime.fromisoformat(x["scheduled_at"])<=now+timedelta(days=days)] if valid else []
    return dict(status="success" if valid else "unavailable_or_stale",source=SOURCE,source_url=URL,
                last_success=row.get("last_success"),coverage="BLS official release calendar only; not a personalized impact ranking",days=days,
                items=sorted(items,key=lambda x:(x["scheduled_at"],x["id"])))
