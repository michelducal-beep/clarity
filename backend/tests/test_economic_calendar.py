from datetime import datetime, timezone
import economic_calendar as ec
import store
import pytest
UTC=timezone.utc


def ics(*rows):
    return ("BEGIN:VCALENDAR\nPRODID:-//Department of Labor//Bureau of Labor Statistics//EN\n"+"\n".join("BEGIN:VEVENT\nUID:"+uid+"\nDTSTART;TZID=US-Eastern:"+date+"\nSUMMARY:Employment Situation\nSEQUENCE:"+str(seq)+"\nSTATUS:"+status+"\nEND:VEVENT" for uid,date,seq,status in rows)+"\nEND:VCALENDAR\n").encode()


def test_dst_and_unknown_time_rejected():
    now=datetime(2026,1,1,tzinfo=UTC)
    items,invalid=ec.parse_bls(ics(("winter","20260109T083000",1,"CONFIRMED"),("summer","20260703T083000",1,"CONFIRMED"),("ambiguous","20261101T013000",1,"CONFIRMED")),now)
    assert invalid==1
    assert [r["scheduled_at"] for r in items]==["2026-01-09T13:30:00+00:00","2026-07-03T12:30:00+00:00"]


def test_revision_and_cancellation(tmp_path,monkeypatch):
    monkeypatch.setenv("CLARITY_DB",str(tmp_path/"calendar.sqlite"))
    monkeypatch.setenv("DATABASE_URL","")
    now=datetime(2026,1,1,tzinfo=UTC)
    rows,invalid=ec.parse_bls(ics(("release","20260109T083000",1,"CONFIRMED"),("tentative","20260108T083000",1,"TENTATIVE")),now)
    ec._persist(rows,invalid,now)
    assert len(ec.upcoming(now)["items"])==1
    rows2,invalid=ec.parse_bls(ics(("release","20260112T083000",2,"CONFIRMED")),now)
    ec._persist(rows2,invalid,now)
    assert ec.upcoming(now)["items"][0]["scheduled_at"].startswith("2026-01-12")
    assert rows[0]["id"]==rows2[0]["id"] and rows[0]["revision"]!=rows2[0]["revision"]
    assert store.get_record(ec.REVISIONS,rows[0]["revision"])
    cancelled,invalid=ec.parse_bls(ics(("release","20260112T083000",3,"CANCELLED")),now)
    ec._persist(cancelled,invalid,now)
    assert not ec.upcoming(now)["items"]


def test_unchanged_revision_retains_first_acquisition(tmp_path,monkeypatch):
    from datetime import timedelta
    monkeypatch.setenv("CLARITY_DB",str(tmp_path/"calendar.sqlite"));monkeypatch.setenv("DATABASE_URL","")
    now=datetime(2026,1,1,tzinfo=UTC)
    raw=ics(("release","20260109T083000",1,"CONFIRMED"))
    rows,err=ec.parse_bls(raw,now);ec._persist(rows,err,now)
    later=now+timedelta(hours=6);rows2,err=ec.parse_bls(raw,later);ec._persist(rows2,err,later)
    assert store.get_record(ec.REVISIONS,rows[0]["revision"])["retrieved_at"]==now.isoformat()


def test_fomc_date_only_never_invent_confirmed_time():
    raw=b'''<p>Each meeting date is tentative until confirmed at the meeting immediately preceding it.</p><div class="panel-heading"><h4><a id="a">2026 FOMC Meetings</a></h4></div><div class="fomc-meeting__month x"><strong>January</strong></div><div class="fomc-meeting__date x">27-28*</div>'''
    rows,err=ec.parse_fomc(raw,datetime(2026,1,1,tzinfo=UTC))
    assert err==0 and rows[0]["scheduled_date"]=="2026-01-27"
    assert rows[0]["schedule_status"]=="tentative" and "scheduled_at" not in rows[0]
