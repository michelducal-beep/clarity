import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import live_doctor


@pytest.mark.parametrize(
    "status,expected",
    [(200, "metadata_verified"), (429, "rate_limited"), (401, "unverified")],
)
def test_metadata_only(monkeypatch, status, expected):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(
            status, json={"type": "model", "id": "test", "note": "nonpublic"}
        )

    async def probe():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            return await live_doctor.claude_metadata(client)

    monkeypatch.setenv("ANTHROPIC_MODEL", "test")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "nonpublic")
    monkeypatch.setenv("CLARITY_CLOUD_AI_ENABLED", "0")
    assert asyncio.run(probe()) == "disabled"
    assert not calls
    monkeypatch.setenv("CLARITY_CLOUD_AI_ENABLED", "1")
    assert asyncio.run(probe()) == expected
    assert len(calls) == 1
    assert calls[0].method == "GET" and not calls[0].content
    assert str(calls[0].url) == "https://api.anthropic.com/v1/models/test"


def test_api_sanitized_offline_smoke(monkeypatch, tmp_path):
    import main
    from fastapi import FastAPI, Response
    from fastapi.responses import JSONResponse

    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/version.json")
    def version():
        return Response("ok")

    @app.get("/")
    def index():
        return Response('<script src="/app.js"></script>', media_type="text/html")


    from fastapi import Request

    @app.get("/status")
    def status(request: Request):
        if request.headers.get("Authorization") == "Bearer " + "X" * 40:
            return JSONResponse({"storage": "SQLite", "secret": "nonpublic"})
        return Response(status_code=401)

    monkeypatch.setenv("CLARITY_TOKEN", "X" * 40)
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "nonpublic")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "test.sqlite3"))
    result = asyncio.run(live_doctor.smoke(app, False))
    assert result["providers"]["Twelve Data"] == {
        "configured": True,
        "check": "not_tested",
    }
    assert "nonpublic" not in json.dumps(result)
    assert "X" * 40 not in json.dumps(result)
    assert main.status()["storage"] == "SQLite"


def test_no_traceback_in_report(monkeypatch, tmp_path, capsys):
    def failed(_):
        raise RuntimeError("nonpublic")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(live_doctor, "ROOT", tmp_path)
    monkeypatch.setattr(live_doctor, "build", failed)
    assert (
        asyncio.run(
            live_doctor.launch(
                SimpleNamespace(probe=False, refresh=False, check_only=True)
            )
        )
        == 1
    )
    data = (tmp_path / ".venv/live-diagnostic.json").read_text()
    assert "nonpublic" not in data + capsys.readouterr().out
    assert json.loads(data)["failed_stage"] == "frontend"


@pytest.mark.parametrize("code,page", [(307,""),(200,"Zaloguj się do Clarity")])
def test_local_diagnostic_rejects_missing_app_entry(code,page):
    from fastapi import FastAPI, Response
    app=FastAPI()

    @app.get("/health")
    def health():
        return {"status":"ok"}

    @app.get("/status")
    def status():
        return Response(status_code=401)

    @app.get("/version.json")
    def version():
        return Response("ok")

    @app.get("/")
    def index():
        return Response(page,status_code=code)

    with pytest.raises(RuntimeError,match="frontend_entry"):
        asyncio.run(live_doctor.smoke(app,False))
