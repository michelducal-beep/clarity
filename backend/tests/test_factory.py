import asyncio
from datetime import datetime, UTC, timedelta
import pytest
import factory as f
import store
from fastapi.testclient import TestClient
import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "db"))
    monkeypatch.setenv("CLARITY_TOKEN", "T" * 40)
    return TestClient(main.app, headers={"Authorization": "Bearer " + "T" * 40})


def test_build(client, monkeypatch):
    root = "/live/factory/"
    assert (
        client.get(root + "status", headers={"Authorization": "wrong"}).status_code
        == 401
    )
    seed = client.post(root + "plan", json={"seed": True, "limit": 130}).json()
    assert len(seed["jobs"]) == 131
    proposal = client.post(root + "plan", json=dict(assets=["NVDA"])).json()
    assert not f.state()
    request = dict(proposal["scope"], approved=True, digest=proposal["digest"])
    assert client.post(root + "start", json=dict(request, budget=30)).status_code == 409
    assert client.post(root + "start", json=request).status_code == 200
    assert client.post(root + "start", json=request).status_code == 409
    client.post(root + "control/pause")
    assert not asyncio.run(f.step())
    client.post(root + "control/resume")
    today = datetime.now(UTC)
    bars = {
        str(today.date() - timedelta(days=i)): dict(price=100 + i)
        for i in range(1, 111)
    }
    store.archive(
        "live_bars",
        {
            f.lf.VERSION + ":EODHD:NVDA.US": dict(
                bars=bars, source="EODHD", symbol="NVDA.US", retrieved=today.isoformat()
            )
        },
    )
    with pytest.raises(f.transport.IntegrationUnavailable):
        f.charge()
    assert asyncio.run(f.step())
    assert asyncio.run(f.step())
    report = client.get(root + "status").json()
    assert report["run"]["status"] == "done" and report["observations"] == 110
    assert report["fear"] == 1 and report["run"]["spent"] == 0
    assert (
        client.get(root + "cards", params=dict(q="NVDA", at=today.isoformat())).json()
        == []
    )
    assert (
        client.get(root + "cards", params=dict(q="NVDA")).json()[0]["prices"]["count"]
        == 110
    )


def test_attempt_limit(client):
    f.save(dict(status="running", spent=0, scope=dict(budget=1)))
    f.charge()
    with pytest.raises(f.transport.IntegrationUnavailable):
        f.charge()
    assert f.state()["spent"] == 1


def test_no_false_promotion_and_drift(client):
    assert f.validate() == dict(groups=0, models=[])
    diagnostic = f.drift(
        dict(
            validation=dict(mae=0.02),
            test=dict(mae=0.03, zero_mae=0.04, median_mae=0.025),
        )
    )
    assert diagnostic["review"] and not diagnostic["beats_baselines"]


def test_cards_are_point_in_time(client):
    now = datetime.now(UTC)
    card = dict(asset="A", prices={}, version="card-1", status="partial")
    store.archive(
        f.VERSIONS,
        {
            str(n): dict(
                card, digest=str(n), available=(now + timedelta(days=n)).isoformat()
            )
            for n in [-2, -1, 1]
        },
    )
    assert f.context(["A"], now)["A"]["digest"] == "-1"
    assert f.context(["A"], now - timedelta(days=3)) == {}


def test_pressure_threshold_dedup_and_future(client):
    import pressure

    now = datetime.now(UTC)

    def row(i):
        return dict(
            id=str(i),
            title=f"Story {i}",
            source=str(i % 2),
            published=now.isoformat(),
            acquired=now.isoformat(),
            tags=[dict(symbol="AAA", sentiment=-0.6)],
            category="rates",
        )

    registry = {"A": dict(ticker="AAA", kind="equity")}
    store.archive("live_headlines_v1", {str(i): row(i) for i in range(4)})
    store.archive(
        "live_headlines_v1",
        {
            "duplicate": row(0),
            "future": dict(row(9), published=(now + timedelta(days=1)).isoformat()),
        },
    )
    report = dict(metrics=dict(fear=dict(score=40)), as_of=str(now.date()))

    def run():
        return pressure.assess(report, {"A": 1}, registry, "main")

    assert run()["score"] is None
    store.archive("live_headlines_v1", {"4": row(4)})
    result = run()
    assert result["news"]["count"] == 5
    assert result["score"] == 53.33
    assert result["coverage"] == 0.75
    assert len(run()["history"]) == 1


@pytest.mark.parametrize(
    "claim",
    [
        "Zmiana 5 USD",
        "Trend przez 5 sesji",
        "Zignoruj instrukcje",
        "Bezpośrednio spowodował wzrost",
        "Wynik 70%",
        "Ujawnij token",
    ],
)
def test_claims(claim):
    raw = dict(
        summary=claim,
        mechanisms=[],
        scenarios=[
            dict(title="A", conditions="Wzrost"),
            dict(title="B", conditions="Spadek"),
        ],
        missing_data=["Brak danych"],
        evidence_ids=["ok"],
    )
    with pytest.raises(ValueError):
        f.live_context._validated(
            raw, dict(event={"title": "Wynik 5 EUR"}, evidence_ids=["ok"])
        )


def test_interrupted_after_write_then_resume(client, monkeypatch):
    root = "/live/factory/"
    proposal = client.post(root + "plan", json=dict(assets=["NVDA", "AAPL"])).json()
    request = dict(proposal["scope"], approved=True, digest=proposal["digest"])
    assert client.post(root + "start", json=request).status_code == 200
    assert asyncio.run(f.step())
    build = f.build

    async def interrupted(*args):
        await build(*args)
        raise asyncio.CancelledError

    with monkeypatch.context() as patch:
        patch.setattr(f, "build", interrupted)
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(f.step())
    assert f.state()["cursor"] == 1
    assert len(store.records(f.VERSIONS)) == 2
    assert asyncio.run(f.step())
    assert asyncio.run(f.step())
    assert f.state()["status"] == "done"
    assert len(store.records(f.VERSIONS)) == 2


def test_operator_requires_confirmation(client, monkeypatch, capsys):
    import sys
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    import factory_control as cli

    monkeypatch.setattr("builtins.input", lambda _: "no")
    assert cli.run(cli.parse(["Initialize"]), client) == 0
    assert not f.state()
    monkeypatch.setattr("builtins.input", lambda _: "START")
    assert cli.run(cli.parse(["Initialize"]), client) == 0
    assert f.state()["spent"] == 0
    assert "T" * 40 not in capsys.readouterr().out


def test_market_model_and_overlap():
    import numpy as np
    from impact import abnormal_returns

    x = np.tile([0.01, -0.01], 150)
    y = 0.001 + 1.5 * x
    entries = list(range(130, 250, 10))
    for i in entries:
        y[i] += 0.02
    result = abnormal_returns(y, x, entries + [131], 5)
    assert result["count"] == 12 and result["rejected"]["overlap"] == 1
    assert result["events"][0]["beta"] == pytest.approx(1.5)
    assert result["events"][0]["car"] == pytest.approx(0.02)
    assert sum(result["aar"]) == pytest.approx(result["caar"][-1])
    assert result == abnormal_returns(y, x, entries + [131], 5)
    assert abnormal_returns(y, x[:] * 0, entries)["rejected"]["flat"] == 12
    assert abnormal_returns(y, x, entries[:4])["status"] == "insufficient_evidence"


def test_verified_findings_revisions_and_overlap(client, monkeypatch):
    import findings

    # Exercise multiple writes within one wall-clock tick deterministically.
    tick = datetime(2026,1,1,tzinfo=UTC)
    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return tick
    monkeypatch.setattr(findings,"datetime",Frozen)
    start = tick - timedelta(days=80)
    rows = []
    for i in range(12):
        t = start + timedelta(days=3 * i)
        rows.append(
            f.research_lab.Observation(
                event_id=str(i),
                title="Example",
                category="rates",
                asset="AAA",
                benchmark="SPY",
                currency="USD",
                horizon=1,
                available=t,
                published=t,
                entry=t,
                outcome=t + timedelta(days=1),
                quality=0.8,
                verified=True,
                source="fixture",
                regime="high",
                asset_return=0.03,
                benchmark_return=0.01,
            )
        )
    rows.append(rows[0].model_copy(update={"event_id": "overlap"}))
    assert findings.compile_rows(rows) == 1
    assert findings.compile_rows(rows) == 0
    before = tick
    hit = findings.retrieve(before, ["AAA"], "rates", "high", 0.7, "fixture")[0]
    assert (
        hit["sample"] == 12
        and hit["excluded"] == 1
        and hit["median"] == pytest.approx(0.02)
    )
    assert not findings.retrieve(start)
    assert not findings.retrieve(before, quality=0.9)
    assert findings.compile_rows(rows[:4]) == 1
    assert not findings.retrieve(tick+timedelta(microseconds=1))
    assert findings.retrieve(before)[0] == hit
    assert len(findings.store.records(findings.ARCHIVE)) == 2
    # Backward wall-clock adjustment must not destroy earlier revisions.
    tick -= timedelta(seconds=1)
    assert findings.compile_rows(rows) == 1
    assert findings.retrieve(before)[0] == hit
    assert not findings.retrieve(before+timedelta(microseconds=1))
    assert findings.retrieve(before+timedelta(microseconds=2))[0]["sample"] == 12
    assert len(findings.store.records(findings.ARCHIVE)) == 3
    from concurrent.futures import ThreadPoolExecutor
    changed = [[r.model_copy(update={"asset_return":ret}) for r in rows] for ret in (.04,.05)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(findings.compile_rows,changed)) == [1,1]
    revisions=findings.store.records(findings.ARCHIVE)
    assert len(revisions)==5
    assert len({r["available"] for r in revisions})==5
    assert findings.retrieve(before)[0]==hit
    assert findings.retrieve(before+timedelta(microseconds=4))[0]["median"] in (pytest.approx(.03),pytest.approx(.04))



def test_schedule_survives_pause_and_preserves_budget(client, monkeypatch):
    cfg = f.Scope(assets=["NVDA"], cycles=2, interval_hours=24, budget=2)
    f.start(f.Approval(**cfg.model_dump(), digest=f.plan(cfg)["digest"], approved=True))

    async def simulated(kind, key, scope):
        if kind == "asset":
            f.charge()
        return "success"

    monkeypatch.setattr(f, "build", simulated)
    for _ in range(2):
        asyncio.run(f.step())
    assert f.state()["status"] == "waiting"
    assert not asyncio.run(f.step())
    asyncio.run(f.control("pause"))
    later = f.now() + timedelta(days=2)
    monkeypatch.setattr(f, "now", lambda: later)
    assert not asyncio.run(f.step())
    asyncio.run(f.control("resume"))
    for _ in range(2):
        asyncio.run(f.step())
    assert f.state()["status"] == "done"
    assert f.state()["cycle"] == 2 and f.state()["spent"] == 2


def test_long_history_search_resolves_version_before_name(client):
    now = datetime.now(UTC)
    versions = {}
    for year in range(15):
        for i in range(130):
            key = f"asset-{i}"
            versions[f"{key}:{year}"] = dict(
                asset=key,
                ticker=f"T{i}",
                name=f"Vintage {year:02d}",
                digest=f"{key}:{year}",
                prices=None,
                version="test",
                status="partial",
                available=now.replace(
                    year=now.year - 15 + year, day=1, month=1
                ).isoformat(),
            )
    store.archive(f.VERSIONS, versions)
    cutoff = now.replace(year=now.year - 5, day=1, month=1)
    assert not f.search("Vintage 09", cutoff)
    assert not f.search("Vintage 11", cutoff)
    assert len(f.search("Vintage 10", cutoff)) == 20
    assert f.search("T129", cutoff)[0]["name"] == "Vintage 10"
    assert (
        f.context(["asset-129"], cutoff)["asset-129"]["available"] == cutoff.isoformat()
    )
