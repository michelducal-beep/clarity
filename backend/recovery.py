"""Online SQLite snapshots. Recovery always creates a new database."""

import asyncio
import hashlib
import os
import re
import secrets
from datetime import datetime, UTC
from pathlib import Path
from maintenance import sqlite_copy


def source():
    if os.getenv("DATABASE_URL"):
        raise ValueError("Use PostgreSQL backup tools")
    return Path(os.getenv("CLARITY_DB") or "clarity.sqlite3").resolve()


def directory():
    root = source().parent / ".clarity-backups"
    if root.is_symlink():
        raise ValueError("Unsafe location")
    root.mkdir(mode=0o700, exist_ok=True)
    return root


def signature(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def backup(auto=False):
    db = source()
    root = directory()
    prefix = hashlib.sha256(str(db).encode()).hexdigest()[:12] + (
        "-auto-" if auto else "-manual-"
    )
    now = datetime.now(UTC)
    existing = sorted(
        p
        for p in root.glob(prefix + "*.sqlite3")
        if not p.is_symlink()
        and re.fullmatch(prefix + r"[0-9]{14}-[a-f0-9]{8}\.sqlite3", p.name)
    )
    if auto and existing:
        latest = existing[-1]
        checksum = latest.with_suffix(".sha256")
        if (
            latest.name.startswith(prefix + now.strftime("%Y%m%d"))
            and checksum.exists()
            and checksum.read_text() == signature(latest)
        ):
            return latest
    target = root / (
        prefix + now.strftime("%Y%m%d%H%M%S") + "-" + secrets.token_hex(4) + ".sqlite3"
    )
    sqlite_copy(db, target)
    target.with_suffix(".sha256").write_text(signature(target))
    if auto:
        for old in existing[:-6]:
            old.unlink()
            old.with_suffix(".sha256").unlink(missing_ok=True)
    return target


def restore(path):
    path = Path(path)
    if (
        path.is_symlink()
        or path.suffix != ".sqlite3"
        or path.with_suffix(".sha256").read_text() != signature(path)
    ):
        raise ValueError("Checksum mismatch")
    target = source().parent / ("restored-" + secrets.token_hex(8) + ".sqlite3")
    sqlite_copy(path, target)
    return target


async def automatic():
    while True:
        try:
            await asyncio.to_thread(backup, True)
        except Exception:
            import logging

            logging.getLogger(__name__).warning("Clarity SQLite snapshot failed")
        await asyncio.sleep(3600)
