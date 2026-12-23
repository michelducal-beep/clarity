"""One-time, local configuration repair. Never prints credential values."""
import argparse
from decimal import Decimal
from pathlib import Path
import tempfile
import os
import re

from dotenv import dotenv_values, set_key
from setup_demo import ROOT

RATES = {
    "CLARITY_CLAUDE_USD_INPUT_PER_MILLION": "Cena wejścia USD / milion tokenów (cennik Twojego modelu)",
    "CLARITY_CLAUDE_USD_OUTPUT_PER_MILLION": "Cena wyjścia USD / milion tokenów (cennik Twojego modelu)",
    "CLARITY_CLAUDE_USD_DAY": "Zatwierdzony dzienny budżet USD",
    "CLARITY_CLAUDE_USD_MONTH": "Zatwierdzony miesięczny budżet USD",
    "CLARITY_CLAUDE_DAY_LIMIT": "Zatwierdzony dzienny limit wywołań",
    "CLARITY_CLAUDE_MONTH_LIMIT": "Zatwierdzony miesięczny limit wywołań",
}
IMPORT = ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "OLLAMA_MODEL", "OLLAMA_URL",
          "EODHD_API_KEY", "TWELVE_DATA_API_KEY", "COINGECKO_API_KEY",
          "MARKETAUX_API_KEY", "SEC_USER_AGENT", "FRED_API_KEY", *RATES)


def valid(name, value):
    if name.endswith("_LIMIT"):
        return bool(re.fullmatch(r"[0-9]{1,9}", value))
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,9})?", value):
        return False
    return Decimal(value) > 0 if name.endswith("_PER_MILLION") else True



def repair(target, source=None, ask=input):
    if target.is_symlink() or source and source.is_symlink():
        raise ValueError("Use regular .env files")
    if source and not source.is_file():
        raise ValueError("Source .env not found; no changes made")
    existing = dotenv_values(target, interpolate=False, encoding="utf-8-sig") if target.exists() else {}
    previous = dotenv_values(source, interpolate=False, encoding="utf-8-sig") if source else {}
    updates = {k: previous[k] for k in IMPORT if not existing.get(k) and previous.get(k)}
    combined = {**existing, **updates}
    missing = [k for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "OLLAMA_MODEL") if not combined.get(k)]
    if missing:
        raise ValueError("Missing local settings: " + ", ".join(missing) + ". No changes made.")
    for name, title in RATES.items():
        value = combined.get(name)
        if not value:
            value = ask(title + ": ").strip()
            if not valid(name, value):
                raise ValueError("Invalid budget: " + name + ". No changes made.")
            updates[name] = value
        elif not valid(name, value):
            raise ValueError("Invalid existing budget: " + name + ". No changes made.")
    updates.update(CLARITY_CHAT_PROVIDER="anthropic", CLARITY_CLOUD_AI_ENABLED="1",
                   NEWS_INTERVAL_MINUTES="30")
    # Write atomically only after all inputs validate; keep all other settings,
    # including DB path, auth token and all existing nonempty credentials.
    fd, filename = tempfile.mkstemp(dir=target.parent, prefix=".intelligence-")
    os.close(fd)
    temp = Path(filename)
    try:
        if target.exists():
            temp.write_text(target.read_text(encoding="utf-8-sig"), encoding="utf-8")
        for key, value in updates.items():
            set_key(str(temp), key, value)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return dict(imported_or_configured=sorted(updates), preserved_database=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    try:
        print(repair(ROOT / "backend" / ".env", args.source))
        print("Saved locally. Run live.ps1 -Mode Probe to verify connections, then live.ps1.")
    except (ValueError, OSError, EOFError) as exc:
        # Never include file content or secret values in output.
        print(str(exc) if isinstance(exc, ValueError) else "Configuration was not completed.")
        raise SystemExit(1)
