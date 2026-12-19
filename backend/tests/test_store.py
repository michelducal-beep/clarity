import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

import maintenance
import store


@pytest.fixture
def local(tmp_path, monkeypatch):
    target = tmp_path / "local.db"
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("CLARITY_DB", str(target))
    return target


def test_upgrade_backup_and_restore(local, monkeypatch):
    db = sqlite3.connect(local)
    db.executescript("""
    CREATE TABLE snapshots(id INTEGER PRIMARY KEY, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, payload TEXT NOT NULL);
    CREATE TABLE archive(kind TEXT, uid TEXT, payload TEXT NOT NULL, PRIMARY KEY(kind,uid));
    INSERT INTO snapshots(payload) VALUES ('[1]');
    INSERT INTO archive VALUES ('legacy','k','5');
    """)
    db.commit()
    db.close()
    assert store.latest() == [1]
    assert store.records("legacy") == [5]
    store.save([2], "named")
    assert store.latest("named") == [2]
    backup = local.with_suffix(".backup")
    restored = local.with_name("restored.db")
    maintenance.sqlite_copy(local, backup)
    with pytest.raises(FileExistsError):
        maintenance.sqlite_copy(local, backup)
    store.save([3])
    maintenance.sqlite_copy(backup, restored)
    monkeypatch.setenv("CLARITY_DB", str(restored))
    assert store.latest() == [1]
    assert store.latest("named") == [2]
    assert store.get_record("legacy", "k") == 5


def test_rollback_dedup_and_retention(local):
    store.archive("news", {"A": {"x": 1, "y": 2}})
    store.archive("news", {"A": {"y": 2, "x": 1}})
    store.archive("news", {"A": {"x": 2}})
    with pytest.raises(RuntimeError):
        with store.database() as sql:
            sql("DELETE FROM archive")
            raise RuntimeError("cancel")
    assert store.records("news", limit=1) == [{"x": 2}]
    # Make the revision older than the cutoff explicitly. Consecutive wall
    # clock reads may be equal (notably on Windows).
    now = datetime.now(timezone.utc) - timedelta(days=1)
    with store.database() as sql:
        sql("UPDATE archive_history SET superseded=?", ((now-timedelta(days=1)).isoformat(),))
    assert store.prune_revisions(now) == 1
    assert store.prune_revisions(now, apply=True) == 1
    assert store.get_record("news", "A") == {"x": 2}
    assert store.prune_revisions(now) == 0
    with pytest.raises(ValueError):
        store.prune_revisions(now + timedelta(days=2), apply=True)
    with pytest.raises(ValueError):
        store.archive("news", {"x": float("nan")})
    with pytest.raises(ValueError):
        store.records("news", limit=-1)


def test_failed_backup_is_clean(local, tmp_path):
    local.write_bytes(b"bad")
    out = tmp_path / "failed.db"
    with pytest.raises(sqlite3.DatabaseError):
        maintenance.sqlite_copy(local, out)
    assert not out.exists()
    with pytest.raises(ValueError):
        maintenance.pg_restore(out, "clarity")


def test_db_unavailable(local, monkeypatch):
    monkeypatch.setenv("CLARITY_DB", str(local / "missing" / "db"))
    with pytest.raises(sqlite3.OperationalError):
        store.latest()
