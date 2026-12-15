"""Private, local Clarity launch and redacted diagnostics. Run from repository root."""

import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from setup_demo import ROOT, configure, port_free


def save_report(report, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix="doctor-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def build(refresh=False):
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise RuntimeError("npm")
    marker = ROOT / "node_modules" / ".clarity-lock"
    digest = sha256((ROOT / "package-lock.json").read_bytes()).hexdigest()
    commands = []
    if refresh or not marker.is_file() or marker.read_text() != digest:
        commands.append(["ci", "--no-audit", "--no-fund"])
    commands += [["run", "check"], ["run", "build"]]
    for args in commands:
        subprocess.run(
            [npm, *args],
            cwd=ROOT,
            timeout=1200,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if args[0] == "ci":
            marker.write_text(digest)


async def claude_metadata(client):
    """Model availability only. No prompts, portfolio data or text generation."""
    model = os.getenv("ANTHROPIC_MODEL", "")
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key or not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", model):
        return "missing_or_invalid"
    if os.getenv("CLARITY_CLOUD_AI_ENABLED") != "1":
        return "disabled"
    try:
        response = await client.get(
            "https://api.anthropic.com/v1/models/" + model,
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        )
        if response.status_code == 429:
            return "rate_limited"
        if response.status_code != 200:
            return "unverified"
        body = response.json()
        return (
            "metadata_verified"
            if body.get("type") == "model" and body.get("id")
            else "unverified"
        )
    except Exception:
        return "unverified"


async def smoke(app, probe):
    import httpx
    import connections

    # No outgoing network requests or startup schedulers in the smoke test.
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://127.0.0.1",
        trust_env=False,
        follow_redirects=False,
    ) as client:
        if (await client.get("/health")).json().get("status") != "ok":
            raise RuntimeError("health")
        if (await client.get("/status")).status_code != 401:
            raise RuntimeError("authentication")
        if (await client.get("/version.json")).status_code != 200:
            raise RuntimeError("frontend")
        client.headers["Authorization"] = "Bearer " + os.environ["CLARITY_TOKEN"]
        response = await client.get("/status")
        if response.status_code != 200 or response.json().get("storage") not in (
            "SQLite",
            "PostgreSQL",
        ):
            raise RuntimeError("database")
        configured = {
            k: bool(connections.configured(k)) if field else None
            for k, field in connections.fields.items()
        }
        configured["Claude"] = bool(
            os.getenv("ANTHROPIC_API_KEY") and os.getenv("ANTHROPIC_MODEL")
        )
        rows = {
            name: {"configured": flag, "check": "not_tested"}
            for name, flag in configured.items()
        }
        if probe:
            result = await client.post("/integrations/test/all")
            result.raise_for_status()
            for item in result.json():
                name = item["name"]
                if name not in connections.fields:
                    continue
                rows[name]["check"] = (
                    "not_configured"
                    if configured[name] is False
                    else "metadata_verified"
                    if name == "Ollama" and item.get("validated")
                    else "sample_verified"
                    if item.get("validated")
                    else "rate_limited"
                    if item.get("http") == 429
                    else "unverified"
                )
            async with httpx.AsyncClient(
                trust_env=False, follow_redirects=False, timeout=10
            ) as cloud:
                rows["Claude"]["check"] = await claude_metadata(cloud)
        return {
            "database": response.json()["storage"],
            "local_api_with_auth": "verified",
            "providers": rows,
        }


async def serve(server):
    stop = ROOT / ".venv" / "stop-request"
    stop.unlink(missing_ok=True)

    async def watch():
        while not stop.exists():
            await asyncio.sleep(0.5)
        stop.unlink(missing_ok=True)
        server.should_exit = True

    watcher = asyncio.create_task(watch())
    try:
        await server.serve()
    finally:
        watcher.cancel()
        await asyncio.gather(watcher, return_exceptions=True)


def maintenance(args):
    from dotenv import load_dotenv

    load_dotenv(ROOT / "backend" / ".env")
    sys.path.insert(0, str(ROOT / "backend"))
    import recovery

    result = recovery.backup() if args.backup else recovery.restore(args.restore)
    print("OK", result)
    return 0


async def launch(args):
    os.chdir(ROOT)
    report = {"utc": datetime.now(timezone.utc).isoformat(), "probe": args.probe}
    stage = "frontend"
    try:
        build(args.refresh)
        report["frontend"] = "built"
        stage = "configuration"
        configure()
        sys.path.insert(0, str(ROOT / "backend"))
        from main import app
        import store

        import recovery

        stage = "backup"
        if (
            not os.getenv("DATABASE_URL")
            and recovery.source().is_file()
            and recovery.source().stat().st_size
        ):
            recovery.backup(True)
            report["sqlite_backup"] = "verified"
        stage = "schema"
        with store.database() as sql:
            version = sql("SELECT MAX(version) FROM clarity_schema").fetchone()[0]
            if version != store.VERSION:
                raise RuntimeError("version")
            report["schema"] = version
        stage = "smoke"
        report.update(await smoke(app, args.probe))
        report["port_available"] = port_free()
        if not args.check_only and not report["port_available"]:
            stage = "port_8000"
            raise RuntimeError("port")
        report["local_status"] = "ok"
    except Exception:
        report["failed_stage"] = stage
        report["local_status"] = "failed"
    save_report(report, ROOT / ".venv" / "live-diagnostic.json")
    print(json.dumps(report, indent=2), flush=True)
    if report["local_status"] != "ok":
        return 1
    if not args.check_only:
        import uvicorn

        print("Clarity http://127.0.0.1:8000/#live  |  Ctrl+C", flush=True)
        config = uvicorn.Config(
            app, host="127.0.0.1", port=8000, access_log=False, log_level="warning"
        )
        task = (
            asyncio.create_task(recovery.automatic())
            if not os.getenv("DATABASE_URL")
            else None
        )
        try:
            await serve(uvicorn.Server(config))
        finally:
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--probe",
        action="store_true",
        help="Opt in to provider reads using local quotas.",
    )
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    try:
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--backup", action="store_true")
        mode.add_argument("--restore", type=Path)
        args = parser.parse_args()
        sys.exit(
            maintenance(args)
            if args.backup or args.restore
            else asyncio.run(launch(args))
        )
    except Exception:
        sys.exit("Local setup failed. See docs/live-setup.md.")
