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


def test_bea_schedule_year_time_and_scope():
    def row(month, title):
        return f'''<tr class="scheduled-releases-type-press">
        <td><div class="release-date">{month} 23</div><small>8:30 AM</small></td>
        <td class="release-title views-field">{title}</td></tr>'''

    raw=("<title>Release Schedule | U.S. Bureau of Economic Analysis</title><table><th>Year 2026</th>"
         +row("December","Personal Income and Outlays, November 2026")
         +row("June","GDP (Third Estimate), First Quarter 2026")
         +row("June","U.S. International Trade")+"</table>").encode()
    now=datetime(2026,1,1,tzinfo=UTC)
    rows,err=ec.parse_bea(raw,now,2026)
    assert err==0
    assert [item["scheduled_at"] for item in rows]==["2026-12-23T13:30:00+00:00","2026-06-23T12:30:00+00:00"]
    assert all(item["event_state"]=="scheduled" and item["source"]=="BEA" for item in rows)
    with pytest.raises(ValueError,match="schedule year"):
        ec.parse_bea(raw,now,2027)


def test_ecb_schedule_has_date_without_inferred_hour():
    raw=b"""<h1>Schedules for the meetings of the Governing Council and General Council of the ECB</h1>
    <dl><dt>03/02/2027</dt><dd>Governing Council of the ECB: monetary policy meeting (Day 1)</dd>
    <dt>04/02/2027</dt><dd>Governing Council of the ECB: monetary policy meeting (Day 2), followed by press conference</dd>
    <dt>24/02/2027</dt><dd>Governing Council of the ECB: non-monetary policy meeting (virtual)</dd></dl>"""
    rows,err=ec.parse_ecb(raw,datetime(2026,12,21,tzinfo=UTC))
    assert err==0 and len(rows)==1
    assert rows[0]["scheduled_date"]=="2027-02-04" and rows[0]["timezone"]=="Europe/Berlin"
    assert rows[0]["schedule_status"]=="confirmed" and "scheduled_at" not in rows[0]


def test_bls_refusal_preserves_schedule_until_successful_refresh(tmp_path, monkeypatch):
    import asyncio
    from datetime import timedelta

    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "calendar.sqlite"))
    monkeypatch.setenv("DATABASE_URL", "")
    now = datetime(2026,1,1,tzinfo=UTC)
    raw = ics(("release", "20260109T083000", 1, "CONFIRMED"))
    ec._persist(*ec.parse_bls(raw, now), now)

    async def refused(*args, **kwargs):
        raise ec.providers.IntegrationUnavailable("HTTP 403")

    monkeypatch.setattr(ec.providers, "fetch", refused)
    retry = now + timedelta(hours=8)
    result = asyncio.run(ec.refresh(retry))
    stale = ec.upcoming(retry)
    assert result["http_status"] == 403
    assert stale["status"] == "stale" and not stale["items"] and len(stale["last_verified_items"]) == 1

    async def available(*args, **kwargs):
        return raw

    monkeypatch.setattr(ec.providers, "fetch", available)
    later = retry + timedelta(hours=1)
    assert asyncio.run(ec.refresh(later))["status"] == "success"
    assert ec.upcoming(later)["items"][0]["scheduled_at"] == "2026-01-09T13:30:00+00:00"
