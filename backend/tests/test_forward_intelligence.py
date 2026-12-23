import asyncio
from datetime import UTC, datetime, timedelta

import forward_intelligence as forward
import news_events
import pytest


def test_forward_excludes_completed_and_preserves_known_implementation(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL","")
    monkeypatch.setenv("CLARITY_DB",str(tmp_path/"forward.sqlite"))
    now=datetime(2026,12,22,10,tzinfo=UTC)
    event=dict(id="ecb",title="Monetary policy decisions",quality="official",source="ECB",
               published="2026-12-17T13:15:00+00:00",acquired="2026-12-17T14:00:00+00:00",
               url="https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~abcd.en.html",
               excerpt="The rate will increase with effect from 23 December 2026.")
    forward.store.archive(forward.live_context.ARCHIVE,{"ecb":event})
    def release(uid,when):
        return dict(id=uid,title="Personal Income and Outlays, November 2026",source="BEA",
                    scheduled_at=when.isoformat(),schedule_status="confirmed",retrieved_at=now.isoformat())
    calendars=[dict(status="success",items=[release("past",now-timedelta(hours=1)),release("next",now+timedelta(days=1)),
              release("late",now+timedelta(days=15))])]
    reg={"NVDA":dict(ticker="NVDA",kind="equity",mic="XNAS",sector="Technology")}
    outcome=forward._entries(now,calendars,{},{"NVDA":1},{"NVDA":2},reg)
    assert {row["id"] for row in outcome}=={"implementation:ecb","next"}
    implementation=outcome[0]
    assert implementation["event_status"]=="implementation_scheduled"
    assert implementation["scheduled_date"]=="2026-12-23"
    assert implementation["article_published_at"]=="2026-12-17T13:15:00+00:00"
    assert implementation["scheduled_at"] is None and implementation["event_occurred_at"] is None
    pce=outcome[1]
    assert pce["impact"]["significance_score"]==50 and pce["impact"]["portfolio_score"] is None
    assert pce["qualitative_assets"][0]["asset_id"]=="NVDA" and pce["consensus"] is None
    assert pce["documented_capital"] is None and pce["sector_capital"]==1
    assert implementation["holdings"]==[]


def test_vendor_earnings_remains_unconfirmed_and_uses_actual_exposure(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL","")
    monkeypatch.setenv("CLARITY_DB",str(tmp_path/"forward.sqlite"))
    now=datetime(2026,12,22,10,tzinfo=UTC)
    earnings=dict(items=[dict(asset_id="AAPL",title="Raport wyników AAPL",source="EODHD",scheduled_date="2027-01-02")],
                  retrieved_at=now.isoformat())
    reg={"AAPL":dict(ticker="AAPL",name="Apple",kind="equity",mic="XNAS")}
    row,=forward._entries(now,[],earnings,{"AAPL":.5},{"AAPL":1},reg)
    assert row["event_status"]=="vendor_schedule_unconfirmed"
    assert row["event_scheduled_at"] is None
    assert row["impact"]["significance_score"]==50 and row["impact"]["portfolio_score"]==25
    assert row["impact"]["confidence"]=="vendor_schedule_unconfirmed"
    assert row["documented_capital"]==.5 and row["sector_capital"] is None
    assert row["holdings"][0]["relationship"]=="direct"
    revised,=forward._entries(now,[],earnings,{"AAPL":.25},{"AAPL":1},reg)
    assert revised["revision"]==row["revision"]
    assert revised["impact"]["significance_score"]==row["impact"]["significance_score"]
    assert revised["impact"]["portfolio_score"]<row["impact"]["portfolio_score"]


def test_official_excerpt_retains_effective_date_beyond_lead():
    paragraphs="<p>"+("Long market discussion without a schedule. "*25)+"</p>"
    effective="The official decision raises the relevant interest rates with effect from 23 December 2026."
    raw=("<main>"+paragraphs*8+"<p>"+effective+"</p></main>").encode()
    assert effective in news_events.official_excerpt(raw,prefer_effective_date=True)


def test_forward_details_and_scenario_use_resolved_event_and_same_portfolio(monkeypatch, tmp_path):
    import live

    monkeypatch.setenv("DATABASE_URL","")
    monkeypatch.setenv("CLARITY_DB",str(tmp_path/"forward.sqlite"))
    now=datetime.now(UTC)
    release=dict(id="pce",title="Personal Income and Outlays, November 2026",source="BEA",
                 scheduled_at=(now+timedelta(days=1)).isoformat(),schedule_status="confirmed")
    registry={"NVDA":dict(ticker="NVDA",kind="equity",mic="XNAS",sector="Technology")}
    holdings={"NVDA":1}
    weights={"NVDA":1.0}
    snapshot="a"*64
    async def projection(weights, positions, registry, *, now):
        return dict(items=forward._entries(now,[dict(status="success",items=[release])],
                                          {},weights,positions,registry))
    async def valuation(_):
        return registry,dict(weights=weights,total_usd=1000,snapshot_id=snapshot,missing=[])
    monkeypatch.setattr(forward,"project",projection)
    monkeypatch.setattr(live,"browser_snapshot",valuation)
    resolved,=asyncio.run(projection(weights,holdings,registry,now=now))["items"]
    revision=resolved["revision"]
    detail=asyncio.run(live.browser_news(live.BrowserNews(include_forward=True,event_id="pce",
                      event_revision=revision,visible_positions=holdings)))
    assert detail["snapshot_id"]==snapshot
    assert detail["simulation"]["eligible_assets"]==["NVDA"]
    assert detail["simulation"]["automatic_level"]=="C"
    assert [scenario["id"] for scenario in detail["scenarios"]]==["positive","neutral","negative"]
    assert detail["observed_reactions"]==[]
    monkeypatch.setattr(live,"cached_event_panel",lambda *_:dict(status="success",assets=["NVDA"],
        sources={"NVDA":{"data_hash":"test"}},dates=["2026-03-20"]*100,returns=[[.01]]*100,quality={}))
    params=dict(forward_event=True,event_id="pce",revision=revision,visible_positions=holdings,
                expected_snapshot_id=snapshot,shocks={"NVDA":-.1},assumption_note="Controlled manual hypothetical assumption")
    actual=asyncio.run(live.browser_news_scenario(live.BrowserEventScenario(**params)))
    assert actual["asset_returns"]["NVDA"]["conditional"]["p50"]==pytest.approx(.9*1.01**5-1)
    assert actual["paired_difference"]["usd_changes"]["p50"]==pytest.approx(-.1*1.01**5*1000)
    assert actual["scenario_level"]=="B"
    for bad,status in ((dict(expected_snapshot_id="b"*64),409),(dict(revision="old"),409),
                       (dict(event_id="completed"),404),(dict(shocks={"AAPL":.1}),422)):
        with pytest.raises(live.HTTPException) as exc:
            asyncio.run(live.browser_news_scenario(live.BrowserEventScenario(**(params|bad))))
        assert exc.value.status_code==status


def test_monitored_history_requires_authentic_receipt_and_reports_closed_windows(monkeypatch):
    import observed

    provenance=dict(currency="USD",series={"source":"controlled"})
    event=dict(id="next",category="inflation",published="2026-12-23T12:00:00+00:00")
    row=dict(uid="one",event="prior",asset="NVDA",symbol="NVDA.US",benchmark="SPY.US",category="inflation",
             closed="2026-12-20T12:00:00+00:00",start="2026-12-17",end="2026-12-18",horizon=1,
             excess=.02,asset_return=.03,benchmark_return=.01,source="EODHD",review_eligible=True,
             price_receipt=provenance,price_receipt_hash=news_events.digest(provenance))
    rows=[row,dict(row,uid="overlap",end="2026-12-19"),
          dict(row,uid="no_receipt",start="2026-12-10",end="2026-12-11",price_receipt_hash="bad"),
          dict(row,uid="lookahead",closed="2026-12-25T12:00:00+00:00")]
    monkeypatch.setattr(observed.store,"records",lambda *_args,**_kwargs:rows)
    summary,=observed.summarize(event,["NVDA"],include_observations=True)
    assert summary["count"]==1 and summary["median"] is None
    assert summary["observations"][0]["end"]=="2026-12-18"


def test_study_details_keep_an_observed_reaction_below_the_aggregate_threshold(monkeypatch):
    lab=forward.live_context.lab
    released=datetime(2026,1,12,13,30,tzinfo=UTC)
    closed=released+timedelta(days=2)
    row=lab.Observation(event_id="controlled",title="Prior inflation release",category="inflation",
        asset="NVDA",benchmark="SPY",currency="USD",horizon=1,published=released,available=released,
        entry=released+timedelta(days=1),outcome=closed,asset_return=.02,benchmark_return=.01,quality=1.,
        source="Controlled study",verified=True)
    monkeypatch.setattr(lab,"load_events",lambda:[row])
    target=dict(id="next",title="PCE",published=(closed+timedelta(days=1)).isoformat(),category="inflation",source="BEA")
    history=forward.live_context._history(target,["NVDA"],include_observations=True)["NVDA"]["1"]
    assert history["benchmark"]=="SPY" and "median" not in history
    assert history["observations"][0]["excess"]==pytest.approx(.01)
    assert history["observations"][0]["end"]==closed.isoformat()
