import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from ledger import router

at = "2024-01-01T00:00:00.000Z"
cash = dict(id="CASH", kind="cash", at=at, quantity=500, currency="PLN")
buy = dict(
    id="NVDA",
    kind="trade",
    at=at,
    quantity=1,
    currency="USD",
    fx=4,
    price=100,
    fee=1,
    funding="cash",
)


@pytest.fixture
def book(monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "ledger.sqlite3"))
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_separate_backups(book):
    records = {
        "trades": [
            cash,
            buy,
            dict(buy, kind="trade", quantity=1, price=10),
            dict(id="NVDA", kind="dividend", quantity=10, at=at, currency="EUR", fx=4),
        ]
    }
    assert book.post("/snapshots?book=one", json=records).is_success
    assert book.get("/snapshots?book=one").json() == records
    assert book.get("/snapshots").json()["trades"] is None
    assert book.get("/snapshots?book=two").json()["trades"] is None
    assert book.get("/snapshots?book=bad?").status_code == 422


@pytest.mark.parametrize(
    "record",
    [
        dict(buy, quantity=-1),
        dict(buy, quantity=2),
        dict(buy, at="2024-03-31"),
        dict(buy, at="2025-02-31T00:00:00.000Z"),
        dict(buy, fee=-1),
        dict(buy, quantity=0.0000001),
        dict(buy, price=None),
        dict(cash, quantity=-550),
    ],
)
def test_bad_entry_no_partial_write(book, record):
    assert book.post("/snapshots", json={"trades": [cash, record]}).status_code == 422
    assert book.get("/snapshots").json()["trades"] is None
