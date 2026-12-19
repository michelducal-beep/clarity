"""Private operator CLI. Backups are not encrypted; use protected storage."""

import argparse
import os
import re
import sqlite3
import subprocess
import sys
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import store

ROOT = Path(__file__).resolve().parents[1]
PG = ["docker", "compose", "--env-file", "backend/.env", "exec", "-T", "db"]


@contextmanager
def exclusive(target):
    descriptor = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as file:
            yield file
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def sqlite_copy(source, target):
    # The SQLite online backup API sees committed rows from the WAL too.
    if not source.is_file() or source.stat().st_size == 0:
        raise ValueError("Missing SQLite source")
    with (
        exclusive(target),
        closing(
            sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
        ) as src,
    ):
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Integrity check failed")
            if (
                dst.execute(
                    "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name IN ('archive','snapshots')"
                ).fetchone()[0]
                != 2
            ):
                raise ValueError("Not a Clarity database")


def pg_backup(target):
    with exclusive(target) as file:
        subprocess.run(
            PG + ["pg_dump", "-U", "clarity", "-Fc", "--no-owner", "clarity"],
            stdout=file,
            cwd=ROOT,
            check=True,
        )
        file.flush()
        with target.open("rb") as check:
            subprocess.run(
                PG + ["pg_restore", "--list"],
                stdin=check,
                stdout=subprocess.DEVNULL,
                cwd=ROOT,
                check=True,
            )


def pg_restore(source, name):
    if not re.fullmatch("clarity_restore_[a-z0-9_]{1,36}", name):
        raise ValueError("Choose a new clarity_restore_* database")
    with source.open("rb") as file:
        subprocess.run(PG + ["createdb", "-U", "clarity", name], cwd=ROOT, check=True)
        subprocess.run(
            PG
            + [
                "pg_restore",
                "-U",
                "clarity",
                "--no-owner",
                "--no-privileges",
                "--single-transaction",
                "-d",
                name,
            ],
            stdin=file,
            cwd=ROOT,
            check=True,
        )
        subprocess.run(
            PG
            + [
                "psql",
                "-U",
                "clarity",
                "-d",
                name,
                "-v",
                "ON_ERROR_STOP=1",
                "-c",
                "SELECT COUNT(*) FROM archive; SELECT COUNT(*) FROM snapshots;",
            ],
            cwd=ROOT,
            check=True,
        )


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="operation", required=True)
    for name in ("sqlite-copy", "pg-backup", "pg-restore"):
        cmd = sub.add_parser(name)
        if name != "pg-backup":
            cmd.add_argument("source", type=Path)
        cmd.add_argument("target", type=str if name == "pg-restore" else Path)
    prune = sub.add_parser("retention")
    prune.add_argument("--days", type=int, required=True)
    prune.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.operation == "sqlite-copy":
        sqlite_copy(args.source, args.target)
    if args.operation == "pg-backup":
        pg_backup(args.target)
    if args.operation == "pg-restore":
        pg_restore(args.source, args.target)
    if args.operation == "retention":
        if not 1 <= args.days <= 36500:
            raise ValueError("Invalid retention period")
        if (
            not os.getenv("DATABASE_URL")
            and not Path(os.getenv("CLARITY_DB", "clarity.sqlite3")).is_file()
        ):
            raise ValueError("No database")
        before = datetime.now(timezone.utc) - timedelta(days=args.days)
        print(
            "Usunięto" if args.apply else "Do usunięcia",
            store.prune_revisions(before, apply=args.apply),
        )
    print("OK")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(
            "Błąd operacji. Sprawdź źródło, prawa dostępu i wolną nazwę docelową. Nie nadpisuj działającej bazy."
        )
