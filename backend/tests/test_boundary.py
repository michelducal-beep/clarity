import sqlite3

from fastapi.testclient import TestClient
from main import app
from boundary import Window
import store


def test_local_policy(monkeypatch):
    monkeypatch.setenv("CLARITY_TOKEN", "z" * 40)
    client = TestClient(app, headers={"Authorization": "Bearer " + "z" * 40})
    assert client.get("/health", headers={"Host": "invalid.example"}).status_code == 400
    assert (
        client.get(
            "/status", headers={"Origin": "https://unrelated.example"}
        ).status_code
        == 403
    )
    assert client.get("/health").headers["X-Frame-Options"] == "DENY"
    assert (
        client.post(
            "/risk", content="{}", headers={"content-length": "12000001"}
        ).status_code
        == 413
    )
    assert client.post("/risk", content=iter([b"A" * 6000001] * 2)).status_code == 413
    assert client.get("/health").headers.get("Access-Control-Allow-Origin") is None

    def unavailable():
        raise sqlite3.OperationalError("sensitive path")

    monkeypatch.setattr(store, "database", unavailable)
    r = client.get("/status")
    assert r.status_code == 503 and "sensitive" not in r.text


def test_rate_window(monkeypatch):
    window = Window()
    assert window.admit("a", 1)
    assert not window.admit("a", 1)
    assert window.admit("b", 1)
