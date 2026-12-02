import hashlib
import sqlite3

import pytest

from netops.store import SnapshotStore


def test_save_list_filter_and_get_snapshot(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    first = store.save("r1", "hostname r1\n", captured_at="2026-01-01T00:00:00+00:00")
    second = store.save("r2", "hostname r2\n", captured_at="2026-01-02T00:00:00+00:00")
    assert first.config_sha256 == hashlib.sha256(b"hostname r1\n").hexdigest()
    assert [item.id for item in store.list()] == [second.id, first.id]
    assert store.list(hostname="r1") == [first]
    assert store.get(first.id) == first
    assert store.get(999) is None


def test_empty_configuration_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        SnapshotStore(tmp_path / "netops.db").save("r1", "  \n")


def test_migrates_existing_snapshot_database_and_persists_analysis(tmp_path):
    database = tmp_path / "legacy.db"
    with sqlite3.connect(database) as connection:
        connection.execute(
            """CREATE TABLE snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT, hostname TEXT NOT NULL,
                captured_at TEXT NOT NULL, config_sha256 TEXT NOT NULL, config TEXT NOT NULL
            )"""
        )
    store = SnapshotStore(database)
    snapshot = store.save("r1", "hostname r1\n", vendor="ios", platform="iosxe")
    analysis = store.save_analysis(snapshot.id, "lint", True, {"passed": True})
    assert store.get(snapshot.id).vendor == "ios"
    assert store.list_analyses(snapshot_id=snapshot.id) == [analysis]
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == 3
