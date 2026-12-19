import concurrent.futures
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

import live_book as book
import store


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "live.db"))


def trade(identifier, **fields):
    data = {
        "uid": identifier,
        "asset_id": "AAPL",
        "kind": "buy",
        "quantity": 2,
        "price": 100,
        "at": "2024-01-02T10:00:00Z",
    }
    return book.Trade(**{**data, **fields})


def calc(price=120, status="success"):
    return book.value(
        book.trades("main"), {"AAPL": {"price_usd": price, "status": status}}
    )


def test_partial_sales_with_fx_and_fees():
    book.append("main", trade("first", price=80, currency="EUR", fx_usd=1.25, fee=2))
    book.append("main", trade("second", price=150, nav_before_usd=300))
    book.append("main", trade("third", kind="sell", price=140, quantity=1, fee=1))
    book.append("main", trade("fourth", kind="dividend", price=None, quantity=5, fee=1))
    r = calc()
    assert book.positions(book.trades("main")) == {"AAPL": 3}
    assert r["realized_usd"] == 139 - 502.5 / 4
    assert r["cost_usd"] == 502.5 * 3 / 4
    assert r["unrealized_usd"] == 360 - r["cost_usd"]
    assert r["dividends_usd"] == 4 and r["fees_usd"] == 4.5
    assert r["total_usd"] == 503
    assert r["twr"] == pytest.approx((300 / 202.5) * (503 / 600) - 1)
    assert r["net_flows_usd"] == 502.5
    assert r["weights"] == {"AAPL": 1.0}


def test_deposit_sell_close_and_withdraw():
    book.append(
        "main", trade("fund", asset_id="CASH", kind="deposit", price=None, quantity=250)
    )
    book.append("main", trade("trade"))
    assert calc()["cash_usd"] == 50
    for v in [None, float("nan"), -1, True]:
        r = calc(v)
        assert (
            r["total_usd"] is None and r["weights"] == {} and r["status"] == "partial"
        )
    assert calc(status="stale")["status"] == "stale"
    assert calc(status="stale")["twr"] is None
    book.append("main", trade("sell", kind="sell", price=120))
    book.append(
        "main",
        trade("withdraw", asset_id="CASH", kind="withdraw", price=None, quantity=290),
    )
    assert calc()["total_usd"] == 0
    assert calc()["twr"] == pytest.approx(0.16)
    assert book.positions(book.trades("main")) == {}


def test_concurrent_idempotency_rollback_and_isolation():
    store.save([{"old": 1}], "main")
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda _: book.append("main", trade("key")), range(8)))
    assert store.latest("main") == [{"old": 1}]
    assert book.trades("other") == []
    with pytest.raises(HTTPException) as e:
        book.append("main", trade("key", price=125))
    assert e.value.status_code == 409
    with pytest.raises(HTTPException):
        book.append("main", trade("bad", kind="sell", quantity=3))
    with pytest.raises(HTTPException):
        book.append("main", trade("early", kind="sell", at="2024-01-01T10:00:00Z"))
    assert len(book.trades("main")) == 1


@pytest.mark.parametrize(
    "fields",
    [
        {"currency": "EUR"},
        {"quantity": -1},
        {"quantity": True},
        {"at": "2023-01-01"},
        {"at": "2099-12-01T00:00:00Z"},
        {"fx_usd": 2},
        {"price": 0},
        {"uid": ""},
        {"fee": "NaN"},
        {"price": "1e-5000000"},
        {"asset_id": "CASH"},
    ],
)
def test_bad_input(fields):
    with pytest.raises(ValidationError):
        trade("trade", **fields)


def test_xirr_and_absent_nav():
    now = datetime.now(UTC)
    assert book._xirr(
        [(now - timedelta(days=365), Decimal(100))], Decimal(110), now.date()
    ) == pytest.approx(0.1)
    assert book._xirr([(now, Decimal(100))], Decimal(110), now.date()) is None
    book.append("main", trade("a"))
    book.append("main", trade("b"))
    assert calc()["twr"] is None


def test_split_preserves_cost():
    book.append("main", trade("one", fee=2))
    book.append("main", trade("split", kind="split", quantity=4, price=None))
    holding = calc()["holdings"][0]
    assert holding["quantity"] == 8 and holding["average_cost_usd"] == 25.25
    book.append("main", trade("sell", kind="sell", quantity=4, price=30))
    book.append("main", trade("reverse", kind="split", quantity="0.5", price=None))
    assert calc()["realized_usd"] == 19 and calc()["cost_usd"] == 101
    with pytest.raises(HTTPException):
        book.append("other", trade("bad", kind="split", quantity=3, price=None))


def test_corrections_guard_replay_and_preserve_ids():
    buy = trade("buy")
    sell = trade("sell", kind="sell", quantity=2)
    for row in [buy, sell]:
        book.append("main", row)

    def change(old, new=None):
        book.correct(
            "main", book.Correction(before=old, replacement=new, reason="verified")
        )

    with pytest.raises(HTTPException):
        change(buy)
    assert len(book.trades("main")) == 2
    change(sell)
    with pytest.raises(HTTPException):
        book.append("main", sell)
    change(buy, trade("buy", quantity="0.000000000001"))
    with pytest.raises(HTTPException):
        change(buy)
    journal = book.audit("main", 10)
    assert len(journal["previous"]) == 2
    assert {row["state"] for row in journal["current"]} == {"active", "cancelled"}
    assert all(row["reason"] == "verified" for row in journal["current"])
    assert book.positions(book.trades("main"))["AAPL"] == 1e-12
    with store.database() as sql:
        assert sql("SELECT count(*) FROM archive_history").fetchone()[0] == 2


def test_history_uses_raw_prices_units_and_cash():
    from live_nav import reconstruct

    rows = [
        trade("one", quantity=1, currency="EUR", fx_usd="1.1"),
        trade("two", kind="split", quantity=2, price=None, at="2024-01-03T00:00:00Z"),
        trade(
            "three", kind="dividend", quantity=3, price=None, at="2024-01-04T00:00:00Z"
        ),
    ]
    result = reconstruct(
        [t.model_dump(mode="json") for t in rows],
        {"AAPL": {"2024-01-02": 110, "2024-01-03": 55, "2024-01-05": 56}},
        datetime(2024, 1, 6).date(),
    )
    assert result["missing"] == 1
    assert [p["value"] for p in result["points"]] == [110, 110, 115]
    assert result["points"][-1]["profit"] == 5
    assert result["points"][-1]["twr"] == pytest.approx(100 * 5 / 110)


def test_history_converts_native_close_only_with_same_day_fx(monkeypatch):
    import live_nav, asyncio

    today = datetime.now(UTC).date()
    d = str(today - timedelta(days=2))
    other = str(today - timedelta(days=1))

    async def history(source, symbol, day, span):
        assert span == 366
        if symbol == "EURUSD.FOREX":
            return dict(source=source,symbol=symbol,retrieved=str(today),bars={d: dict(close=1.2,price=1.2)}), False
        assert symbol == "ABC.XETRA"
        return dict(source=source,symbol=symbol,retrieved=str(today),bars={d: dict(close=100,price=90), other: dict(close=140,price=120)}), False

    monkeypatch.setattr(live_nav.features, "history", history)
    entry = trade("buy", asset_id="ABC", quantity=1, at=d + "T00:00:00Z")
    registry = {
        "ABC": dict(kind="equity", currency="EUR", providers={"eod": "ABC.XETRA"})
    }
    data = asyncio.run(live_nav.build([entry.model_dump(mode="json")], registry))
    assert data["missing"] == 1
    assert data["points"][0]["value"] == 120


def test_broker_actions_preserve_cost_and_replay():
    book.append("main", trade("initial"))

    def delivery(uid, kind, asset, share, ref):
        return trade(
            uid,
            kind=kind,
            asset_id=asset,
            quantity=3,
            price=None,
            parent_id="AAPL",
            broker_ref=ref,
            cost_percent=share,
        )

    spin = delivery("one", "spinoff", "B", 25, "ref1")
    book.append("main", spin)
    book.append("main", spin)
    with pytest.raises(HTTPException):
        book.append("main", delivery("other", "spinoff", "B", 25, "ref1"))
    exchange = delivery("two", "exchange", "C", 100, "ref2")
    book.append("main", exchange)

    def costs():
        result = book.value(book.trades("main"), {})
        assert result["net_flows_usd"] == 200
        assert result["realized_usd"] == 0
        return {r["asset_id"]: r["cost_usd"] for r in result["holdings"]}

    assert costs() == {"B": 50, "C": 150}
    book.correct(
        "main",
        book.Correction(
            before=spin,
            replacement=delivery("one", "spinoff", "B", 20, "ref1"),
            reason="broker revision",
        ),
    )
    assert costs() == {"B": 40, "C": 160}
    with pytest.raises(HTTPException):
        book.append("main", delivery("third", "exchange", "D", 100, "ref3"))
    with pytest.raises(ValidationError):
        delivery("partial", "exchange", "B", 50, "ref4")
