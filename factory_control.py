"""Private loopback client for an existing single Clarity worker."""

import argparse
import os, json, sys
from pathlib import Path
import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent


def run(args, client):
    if (
        client.get("/health", timeout=3).raise_for_status().json().get("api_version")
        != 1
    ):
        return 1
    if args.mode == "Health":
        return 0
    key = os.environ["CLARITY_TOKEN"]
    if len(key) < 32:
        return 1

    def request(path, data=None):
        response = client.request(
            "GET" if data is None else "POST",
            "/live/factory/" + path,
            json=data,
            headers={"Authorization": "Bearer " + key},
        )
        return response.raise_for_status().json()

    if args.mode in ("Plan", "Initialize"):
        scope = vars(args).copy()
        del scope["mode"]
        plan = request("plan", scope)
        print(json.dumps(plan, ensure_ascii=True, indent=2))
        if args.mode == "Plan":
            return 0
        if (
            input("Approve this scope and request limit? Type START: ").strip()
            != "START"
        ):
            return 0
        result = request(
            "start", dict(plan["scope"], approved=True, digest=plan["digest"])
        )
    elif args.mode == "Validate":
        result = request("validate", {})
    elif args.mode in ("Status", "Report"):
        result = request("status")
        if args.mode == "Report":
            dest = ROOT / ".venv" / "intelligence-report.json"
            dest.write_text(json.dumps(result, indent=2), encoding="utf-8")
    else:
        result = request("control/" + args.mode.lower(), {})
    print(json.dumps(result, indent=2))
    return 0


def parse(argv):
    p = argparse.ArgumentParser()
    p.add_argument(
        "mode",
        choices="Health Plan Initialize Status Report Pause Resume Validate Cancel".split(),
    )
    for name, value in (("limit", 10), ("budget", 0), ("years", 1)):
        p.add_argument("--" + name, type=int, default=value)
    p.add_argument("--cycles", type=int, default=1)
    p.add_argument("--interval-hours", type=int, default=24)
    for name in ("seed", "macro", "news", "events"):
        p.add_argument("--" + name, action="store_true")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = parse(sys.argv[1:])
    load_dotenv(ROOT / "backend" / ".env", encoding="utf-8-sig")
    try:
        with httpx.Client(
            base_url="http://127.0.0.1:8000",
            trust_env=False,
            follow_redirects=False,
            timeout=180,
        ) as client:
            sys.exit(run(args, client))
    except (httpx.HTTPError, ValueError, KeyError, OSError, EOFError):
        if args.mode != "Health":
            print("Check local API, token, active plan and requested operation.")
        sys.exit(1)
