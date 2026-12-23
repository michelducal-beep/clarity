import asyncio
from datetime import datetime, timedelta, timezone

import pytest

import live_profiles as lp
import providers
import store

UTC = timezone.utc


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "live.db"))
    monkeypatch.setenv("COINGECKO_API_KEY", "fake-only")
    monkeypatch.setenv("SEC_USER_AGENT", "Example Test example@example.org")


def annual(year, val, **kw):
    return dict(
        dict(
            start=f"{year}-01-01",
            end=f"{year}-12-31",
            form="10-K",
            fp="FY",
            filed=f"{year + 1}-02-01",
            val=val,
        ),
        **kw,
    )


def facts():
    rows = {
        "Revenues": [
            annual(2021, 100),
            annual(2022, 120),
            annual(2022, 140, filed="2023-04-04", form="10-K/A"),
            annual(2022, 900, start="2022-10-01"),
        ],
        "NetIncomeLoss": [annual(2022, -12)],
        "NetCashProvidedByUsedInOperatingActivities": [annual(2022, 23)],
        "PaymentsToAcquirePropertyPlantAndEquipment": [annual(2022, 8)],
    }
    return {
        "cik": 1,
        "facts": {"us-gaap": {k: {"units": {"USD": v}} for k, v in rows.items()}},
    }


def test_point_in_time():
    get = lambda day: lp.sec_history(
        facts(), "0000000001", datetime.fromisoformat(day + "T18:00:00Z")
    )[-1]
    assert get("2023-02-01")["end"] == "2021-12-31"
    m = get("2023-04-04")["metrics"]
    assert m["net_margin"]["value"] == -0.1
    assert m["revenue_yoy"]["value"] == 0.2
    assert m["free_cash_flow"]["value"] == 15
    assert get("2023-04-05")["metrics"]["revenue"]["value"] == 140


def test_productive_asset_cash_flow_preserves_the_narrow_capex_definition():
    doc = facts()
    gaap = doc["facts"]["us-gaap"]
    filing = "0000000001-23-000001"
    gaap["NetCashProvidedByUsedInOperatingActivities"]["units"]["USD"][0]["accn"] = filing
    purchase = annual(2022, 10, accn=filing)
    gaap["PaymentsToAcquireProductiveAssets"] = {"units": {"USD": [purchase]}}
    as_of = datetime(2023, 5, 1, tzinfo=UTC)
    metrics = lp.sec_history(doc, "0000000001", as_of)[-1]["metrics"]
    assert metrics["cash_flow_after_productive_assets"]["value"] == 13
    assert metrics["free_cash_flow"]["value"] == 15
    purchase["accn"] = "0000000001-23-000002"
    assert "cash_flow_after_productive_assets" not in lp.sec_history(doc, "0000000001", as_of)[-1]["metrics"]


def test_conflicting_facts_and_zero_revenue():
    doc = facts()
    doc["facts"]["us-gaap"]["Revenues"]["units"]["USD"] = [
        annual(2021, 10),
        annual(2021, 20),
        annual(2022, 0),
    ]
    rows = lp.sec_history(doc, "0000000001", datetime(2024, 1, 1, tzinfo=UTC))
    assert len(rows) == 1
    assert "net_margin" not in rows[0]["metrics"]
    assert "revenue_yoy" not in rows[0]["metrics"]


def test_sec_identity_and_history(isolated, monkeypatch):
    async def fetch(url, params, headers):
        assert url.endswith("CIK0000000001.json")
        assert "User-Agent" in headers
        return facts()

    monkeypatch.setattr(providers, "fetch", fetch)
    asset = dict(
        id="SEC:1:Nasdaq:TEST", kind="unknown", ticker="TEST", providers={"sec": "1"}
    )
    result = asyncio.run(lp.profile(asset))
    assert result["status"] == "stale"
    assert result["history"][-1]["metrics"]["revenue"]["value"] == 140
    assert store.get_record("live_profiles", asset["id"]) == result
    assert (
        asyncio.run(lp.profile(dict(asset, providers={"sec": "../1"})))["status"]
        == "insufficient_evidence"
    )


def test_coin_and_fallback(isolated, monkeypatch):
    now = datetime.now(UTC)
    asset = dict(
        id="BTC", ticker="BTC", kind="crypto", providers={"coingecko": "bitcoin"}
    )
    doc = dict(
        id="bitcoin",
        symbol="btc",
        last_updated=now.isoformat(),
        market_data={
            "current_price": {"usd": 20},
            "market_cap": {"usd": 100},
            "total_volume": {"usd": 10},
            "circulating_supply": 5,
            "max_supply": 10,
            "total_supply": None,
        },
    )

    async def fetch(url, params, headers):
        assert url.endswith("/bitcoin")
        return doc

    monkeypatch.setattr(providers, "fetch", fetch)
    response = asyncio.run(lp.profile(asset))
    assert response["status"] == "partial"
    assert response["metrics"]["turnover_24h"]["value"] == 0.1
    assert response["metrics"]["circulating_fraction"]["value"] == 0.5
    assert "total_supply" in response["missing"]
    assert asyncio.run(lp.profile(asset)) == response
    doc["last_updated"] = (now - timedelta(minutes=5)).isoformat()
    assert asyncio.run(lp.profile(asset))["refresh_status"] == "out_of_order"
    assert store.get_record("live_profiles", "BTC") == response
    doc["last_updated"] = (now + timedelta(days=1)).isoformat()
    assert asyncio.run(lp.profile(asset))["status"] == "stale"

    async def down(*a):
        raise providers.IntegrationUnavailable("HTTP 429")

    monkeypatch.setattr(providers, "fetch", down)
    stale = asyncio.run(lp.profile(asset))
    assert stale["status"] == "stale" and stale["refresh_status"] == "rate_limited"
    assert stale["retrieved_at"] == response["retrieved_at"]
    changed = asyncio.run(lp.profile(dict(asset, providers={"coingecko": "another"})))
    assert not changed["metrics"] and changed["status"] == "rate_limited"


def test_extended_sec_annual_metrics_units_and_periods():
    doc=facts()
    gaap=doc["facts"]["us-gaap"]
    def add(tag,rows,unit="USD"):
        gaap[tag]={"units":{unit:rows}}
    def balance(y,v):
        row=annual(y,v); row.pop("start"); return row
    add("OperatingIncomeLoss",[annual(2022,20)])
    add("DepreciationDepletionAndAmortization",[annual(2022,5)])
    add("InterestExpense",[annual(2022,4)])
    add("Assets",[balance(2021,100),balance(2022,140)])
    add("StockholdersEquity",[balance(2021,40),balance(2022,60)])
    add("EarningsPerShareDiluted",[annual(2022,-.4)],"USD/shares")
    add("WeightedAverageNumberOfDilutedSharesOutstanding",[annual(2022,30)],"shares")
    add("CommonStockDividendsPerShareDeclared",[annual(2022,.1)],"USD/shares")
    m=lp.sec_history(doc,"0000000001",datetime(2024,1,1,tzinfo=UTC))[-1]["metrics"]
    assert m["ebitda_proxy"]["value"]==25
    assert m["interest_coverage"]["value"]==5
    assert m["roa"]["value"]==pytest.approx(-.1)
    assert m["roe"]["value"]==pytest.approx(-.24)
    assert m["eps_diluted"]["unit"]=="USD/shares"
    assert m["weighted_average_diluted_shares"]["unit"]=="shares"
    assert m["dividend_per_share"]["value"]==.1
    # A missing quarter, different start date or nonpositive denominator never synthesizes a ratio.
    add("InterestExpense",[annual(2022,0)])
    add("DepreciationDepletionAndAmortization",[annual(2022,5,start="2022-01-05")])
    add("StockholdersEquity",[balance(2021,-40),balance(2022,60)])
    m=lp.sec_history(doc,"0000000001",datetime(2024,1,1,tzinfo=UTC))[-1]["metrics"]
    assert not {"ebitda_proxy","interest_coverage","roe"} & m.keys()


def test_discrete_ttm_strict_periods_and_availability():
    from datetime import datetime, timezone
    def quarter(start,end,filed,value,accn,form="10-Q"):
        return dict(start=start,end=end,filed=filed,val=value,accn=accn,form=form)
    q=[quarter("2025-01-01","2025-03-31","2025-05-01",10,"0000001234-25-000001"),
       quarter("2025-04-01","2025-06-30","2025-08-01",20,"0000001234-25-000002"),
       quarter("2025-07-01","2025-09-30","2025-11-01",30,"0000001234-25-000003"),
       quarter("2025-10-01","2025-12-31","2026-02-01",40,"0000001234-26-000001","10-K"),
       quarter("2025-01-01","2025-09-30","2025-11-01",1000,"0000001234-25-000003"),
       quarter("2025-10-01","2025-12-31","2026-04-01",900,"0000001234-26-000002","10-K/A")]
    doc={"cik":1234,"facts":{"us-gaap":{"Revenues":{"units":{"USD":q,"EUR":q}},"Assets":{"units":{"USD":q}},"EarningsPerShareDiluted":{"units":{"USD/shares":q}}}}}
    result=lp.sec_discrete_ttm(doc,"0000001234",datetime(2026,3,1,tzinfo=timezone.utc))
    assert result["metrics"]["revenue"]["value"]==100
    assert len(result["metrics"]["revenue"]["quarters"])==4
    assert set(result["metrics"])=={"revenue"}
    # Missing a quarter cannot be papered over by overlapping YTD.
    q.pop(1)
    assert not lp.sec_discrete_ttm(doc,"0000001234",datetime(2026,3,1,tzinfo=timezone.utc))["metrics"]
