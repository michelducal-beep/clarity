import json
import os
import sqlite3
from contextlib import closing, contextmanager


@contextmanager
def database():
    url = os.getenv("DATABASE_URL")
    if url:
        import psycopg

        conn = psycopg.connect(url, connect_timeout=4)
    else:
        conn = sqlite3.connect(os.getenv("CLARITY_DB", "clarity.sqlite3"))
    with closing(conn), conn:

        def execute(sql, params=()):
            return conn.execute(sql.replace("?", "%s") if url else sql, params)

        # Shared idempotent migrations for both storage engines.
        serial = "BIGSERIAL" if url else "INTEGER"
        execute(
            f"CREATE TABLE IF NOT EXISTS snapshots(id {serial} PRIMARY KEY, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, payload TEXT NOT NULL)"
        )
        execute(
            "CREATE TABLE IF NOT EXISTS archive(kind TEXT, uid TEXT, payload TEXT NOT NULL, PRIMARY KEY(kind,uid))"
        )
        yield execute


def save(trades):
    with database() as sql:
        return sql(
            "INSERT INTO snapshots(payload) VALUES (?) RETURNING id",
            (json.dumps(trades),),
        ).fetchone()[0]


def latest():
    with database() as sql:
        row = sql("SELECT payload FROM snapshots ORDER BY id DESC LIMIT 1").fetchone()
        return json.loads(row[0]) if row else None


def archive(kind, records):
    with database() as sql:
        for uid, record in records.items():
            sql(
                "INSERT INTO archive VALUES (?,?,?) ON CONFLICT(kind,uid) DO UPDATE SET payload=excluded.payload",
                (kind, uid, json.dumps(record)),
            )


def records(kind):
    with database() as sql:
        return [
            json.loads(r[0])
            for r in sql("SELECT payload FROM archive WHERE kind=?", (kind,))
        ]
