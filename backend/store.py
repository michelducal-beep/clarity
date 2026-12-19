"""Transactional SQLite / PostgreSQL storage, schema v3.

The old app created snapshots and archive without migration metadata.
Keep the original payloads and migrate those tables in place.
"""

import json
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone

VERSION = 3


# Separate index columns are materialized from normalized UTC timestamps.
# No timestamp is invented for incomplete or historical legacy records.
PUBLIC_TIME_KINDS = {"news", "news_articles_v1", "live_headlines_v1", "news_event_revisions_v1"}

def _utc_stamp(value):
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is not None:
            return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")
    except (ValueError,TypeError):
        pass
    return None

def _public_times(kind, record):
    if kind not in PUBLIC_TIME_KINDS or not isinstance(record,dict):
        return None,None
    pub=record.get("last_published",record.get("published")) if kind=="live_headlines_v1" else record.get("published")
    # For revised heads, acquisition of the latest material matters, not
    # the date of the first article. Articles keep their own acquisition.
    available=record.get("last_seen",record.get("acquired")) if kind in ("live_headlines_v1","news_event_revisions_v1") else record.get("acquired")
    return _utc_stamp(pub),_utc_stamp(available)


def _migrate(conn, pg):
    exists = conn.execute(
        "SELECT to_regclass('clarity_schema')"
        if pg
        else "SELECT name FROM sqlite_master WHERE type='table' AND name='clarity_schema'"
    ).fetchone()
    if exists and exists[0]:
        row = conn.execute("SELECT MAX(version) FROM clarity_schema").fetchone()
        if row[0] == VERSION:
            return
        if row[0] and row[0] > VERSION:
            raise RuntimeError("Newer Clarity database; update the application")
    if pg:
        conn.execute("SELECT pg_advisory_xact_lock(737218829)")
    else:
        conn.execute("BEGIN IMMEDIATE")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS clarity_schema(version INTEGER PRIMARY KEY, applied TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
    )
    version = conn.execute("SELECT MAX(version) FROM clarity_schema").fetchone()[0] or 0
    serial = "BIGSERIAL" if pg else "INTEGER"
    if version < 1:
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS snapshots(id {serial} PRIMARY KEY, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, payload TEXT NOT NULL)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS archive(kind TEXT NOT NULL, uid TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(kind,uid))"
        )
        conn.execute("INSERT INTO clarity_schema(version) VALUES (1)")
    if version < 2:
        conn.execute("ALTER TABLE snapshots ADD COLUMN book TEXT NOT NULL DEFAULT ''")
        conn.execute("CREATE INDEX snapshots_by_book ON snapshots(book,id DESC)")
        # Do not backfill a false acquisition date for historical imports.
        conn.execute("ALTER TABLE archive ADD COLUMN updated TEXT")
        conn.execute(
            "CREATE INDEX archive_recency ON archive(kind,updated DESC,uid DESC)"
        )
        conn.execute(
            f"CREATE TABLE archive_history(id {serial} PRIMARY KEY, kind TEXT NOT NULL, uid TEXT NOT NULL, payload TEXT NOT NULL, superseded TEXT NOT NULL)"
        )
        conn.execute(
            "CREATE INDEX archive_revisions ON archive_history(kind,uid,id DESC)"
        )
        conn.execute("CREATE INDEX archive_retention ON archive_history(superseded)")
        if pg:
            conn.execute("""CREATE FUNCTION clarity_history() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                INSERT INTO archive_history(kind,uid,payload,superseded) VALUES(OLD.kind,OLD.uid,OLD.payload,NEW.updated);
                RETURN NEW;
                END; $$""")
            conn.execute("""CREATE TRIGGER archive_changed AFTER UPDATE OF payload ON archive
                FOR EACH ROW WHEN (OLD.payload IS DISTINCT FROM NEW.payload)
                EXECUTE FUNCTION clarity_history()""")
        else:
            conn.execute("""CREATE TRIGGER archive_changed AFTER UPDATE OF payload ON archive
                WHEN OLD.payload IS NOT NEW.payload
                BEGIN
                INSERT INTO archive_history(kind,uid,payload,superseded) VALUES(OLD.kind,OLD.uid,OLD.payload,NEW.updated);
                END""")
        conn.execute("INSERT INTO clarity_schema(version) VALUES (2)")

    if version < 3:
        conn.execute("ALTER TABLE archive ADD COLUMN public_published TEXT")
        conn.execute("ALTER TABLE archive ADD COLUMN public_available TEXT")
        mark="%s" if pg else "?"
        for kind,uid,payload in conn.execute("SELECT kind,uid,payload FROM archive WHERE kind IN ('news','news_articles_v1','live_headlines_v1','news_event_revisions_v1')").fetchall():
            published,available=_public_times(kind,json.loads(payload))
            conn.execute(f"UPDATE archive SET public_published={mark},public_available={mark} WHERE kind={mark} AND uid={mark}",(published,available,kind,uid))
        conn.execute("CREATE INDEX archive_publication ON archive(kind,public_published,uid)")
        conn.execute("CREATE INDEX archive_public_available ON archive(kind,public_available)")
        conn.execute("INSERT INTO clarity_schema(version) VALUES (3)")


@contextmanager
def database(*, serialized=False):
    url = os.getenv("DATABASE_URL")
    if url:
        import psycopg

        conn = psycopg.connect(url, connect_timeout=4)
    else:
        conn = sqlite3.connect(os.getenv("CLARITY_DB", "clarity.sqlite3"), timeout=6)
        conn.execute("PRAGMA foreign_keys=ON")
    with closing(conn), conn:
        _migrate(conn, bool(url))
        # Optional serialization for a read/compute/write revision sequence.
        # PostgreSQL callers share a transaction-scoped lock; SQLite begins
        # a write transaction before reading the current revision heads.
        if serialized:
            if url:
                conn.execute("SELECT pg_advisory_xact_lock(737218830)")
            elif not conn.in_transaction:
                conn.execute("BEGIN IMMEDIATE")

        def execute(sql, params=(), *, many=False):
            statement = sql.replace("?", "%s") if url else sql
            if many:
                with closing(conn.cursor()) as cursor:
                    cursor.executemany(statement, params)
            else:
                return conn.execute(statement, params)

        yield execute


def _encode(data):
    return json.dumps(
        data, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
    )


def save(trades, book=""):
    with database() as sql:
        return sql(
            "INSERT INTO snapshots(payload,book) VALUES (?,?) RETURNING id",
            (_encode(trades), book),
        ).fetchone()[0]


def latest(book=""):
    with database() as sql:
        row = sql(
            "SELECT payload FROM snapshots WHERE book=? ORDER BY id DESC LIMIT 1",
            (book,),
        ).fetchone()
        return json.loads(row[0]) if row else None


def archive(kind, records):
    if records:
        with database() as sql:
            archive_in(sql, kind, records)


def archive_in(sql, kind, records):
    if not records:
        return
    if not isinstance(kind, str) or not kind.strip():
        raise ValueError("Missing data category")
    now = datetime.now(timezone.utc).isoformat()
    rows = [(kind, str(uid), _encode(record), now, *_public_times(kind,record)) for uid, record in records.items()]
    if any(uid is None or not str(uid).strip() for uid in records):
        raise ValueError("Missing record identifier")
    sql(
        """INSERT INTO archive(kind,uid,payload,updated,public_published,public_available) VALUES (?,?,?,?,?,?)
        ON CONFLICT(kind,uid) DO UPDATE SET payload=excluded.payload,updated=excluded.updated,public_published=excluded.public_published,public_available=excluded.public_available
        WHERE archive.payload<>excluded.payload""",
        rows,
        many=True,
    )


def get_record(kind, uid):
    with database() as sql:
        row = sql(
            "SELECT payload FROM archive WHERE kind=? AND uid=?", (kind, str(uid))
        ).fetchone()
        return json.loads(row[0]) if row else None


def records(kind, limit=None):
    query = "SELECT payload FROM archive WHERE kind=?"
    params = (kind,)
    if limit is not None:
        if not isinstance(limit, int) or limit < 0:
            raise ValueError("Invalid limit")
        query += " ORDER BY updated DESC NULLS LAST,uid DESC LIMIT ?"
        params += (limit,)
    with database() as sql:
        return [json.loads(row[0]) for row in sql(query, params)]


def prune_revisions(before, *, apply=False):
    """Retention is opt-in. Never discard active data or portfolio snapshots."""
    if before.tzinfo is None or before >= datetime.now(timezone.utc):
        raise ValueError("Use a past, timezone-aware cutoff")
    cutoff = before.astimezone(timezone.utc).isoformat()
    with database() as sql:
        if apply:
            return sql(
                "DELETE FROM archive_history WHERE superseded<?", (cutoff,)
            ).rowcount
        return sql(
            "SELECT COUNT(*) FROM archive_history WHERE superseded<?", (cutoff,)
        ).fetchone()[0]


def batch(kind, keys):
    """Bound SELECT count even when an upstream response contains many events."""
    result = {}
    keys = list(dict.fromkeys(keys))
    if not keys:
        return result
    with database() as sql:
        for i in range(0, len(keys), 400):
            page = keys[i : i + 400]
            placeholders = ",".join("?" for _ in page)
            for uid, payload in sql(
                "SELECT uid,payload FROM archive WHERE kind=? AND uid IN ("
                + placeholders
                + ")",
                (kind, *page),
            ):
                result[uid] = json.loads(payload)
    return result

def public_records(kind, *, start=None, end=None, available_by=None, terms=None, include_undated=False):
    """Indexed UTC interval; no arbitrary latest-N scan. Terms only narrow
    candidates, final ranking/point-in-time checks are in the consumer."""
    if kind not in PUBLIC_TIME_KINDS:
        raise ValueError("Unsupported public archive")
    legacy=include_undated and kind=="news" and available_by is None and start is None
    query="SELECT payload FROM archive WHERE kind=?" + ("" if legacy else " AND public_published IS NOT NULL")
    params=[kind]
    for field,operator,value in (("public_published",">=",start),("public_published","<=",end),("public_available","<=",available_by)):
        if value is not None:
            stamp=_utc_stamp(value.isoformat())
            if stamp is None:
                raise ValueError("Timezone-aware cutoff required")
            query+=(f" AND ({field}{operator}? OR {field} IS NULL)" if legacy and field=="public_published" else f" AND {field}{operator}?")
            params.append(stamp)
    safe=[t.casefold() for t in (terms or []) if t.isalnum() and len(t)>=4][:24]
    if safe:
        query+=" AND ("+" OR ".join("LOWER(payload) LIKE ?" for _ in safe)+")"
        params.extend("%"+t+"%" for t in safe)
    query+=" ORDER BY public_published DESC,uid ASC"
    with database() as sql:
        return [json.loads(row[0]) for row in sql(query,tuple(params))]
