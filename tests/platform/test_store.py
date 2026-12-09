import hashlib
import sqlite3
from datetime import UTC, datetime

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
        assert connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == 4


def test_recovers_from_partially_applied_column_migration(tmp_path):
    database = tmp_path / "partial.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
        connection.execute("INSERT INTO schema_migrations VALUES (1, 'earlier')")
        connection.execute(
            """CREATE TABLE snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT, hostname TEXT NOT NULL,
                captured_at TEXT NOT NULL, config_sha256 TEXT NOT NULL, config TEXT NOT NULL,
                vendor TEXT
            )"""
        )
    store = SnapshotStore(database)
    store.initialize()
    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(snapshots)")}
        assert {"vendor", "platform"}.issubset(columns)
        assert connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == 4


def test_execution_audit_lifecycle_is_single_completion(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    started = store.start_execution("config-collect", {"devices": ["r1"]})
    assert started.status == "running" and started.completed_at is None
    finished = store.finish_execution(started.id, "succeeded", {"succeeded": 1})
    assert finished.status == "succeeded" and finished.completed_at
    assert store.list_executions() == [finished]
    with pytest.raises(ValueError, match="already completed"):
        store.finish_execution(started.id, "failed", {"error": "late update"})


def test_integrity_check_and_validated_online_backup(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    snapshot = store.save("r1", "hostname r1\n", vendor="ios", platform="iosxe")
    store.save_analysis(snapshot.id, "lint", True, {"passed": True})
    store.start_execution("config-collect", {"devices": ["r1"]})
    check = store.check_integrity()
    assert check["healthy"]
    assert check["counts"] == {"snapshots": 1, "analyses": 1, "executions": 1}
    destination = tmp_path / "backups" / "netops.db"
    result = store.backup(destination)
    assert result["integrity"] == "ok" and result["bytes"] > 0
    copied = SnapshotStore(destination)
    assert copied.check_integrity()["healthy"]
    assert copied.get(snapshot.id).config == "hostname r1\n"


def test_backup_refuses_same_path_and_implicit_overwrite(tmp_path):
    database = tmp_path / "netops.db"
    store = SnapshotStore(database)
    store.initialize()
    with pytest.raises(ValueError, match="must differ"):
        store.backup(database)
    destination = tmp_path / "backup.db"
    destination.write_text("do not replace")
    with pytest.raises(FileExistsError, match="already exists"):
        store.backup(destination)
    store.backup(destination, overwrite=True)
    assert SnapshotStore(destination).check_integrity()["healthy"]


def test_latest_snapshots_are_selected_per_requested_hostname(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    old = store.save("r1", "hostname old\n", captured_at="2026-01-01T00:00:00+00:00")
    newest = store.save("r1", "hostname new\n", captured_at="2026-01-02T00:00:00+00:00")
    other = store.save("r2", "hostname r2\n", captured_at="2026-01-03T00:00:00+00:00")
    assert store.latest_by_hostname(("r1", "missing")) == {"r1": newest}
    assert old.id != newest.id != other.id


def test_retention_preserves_minimum_and_analyzed_snapshots_then_deletes_candidates(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    oldest = store.save("r1", "hostname oldest\n", captured_at="2025-01-01T00:00:00+00:00")
    analyzed = store.save("r1", "hostname analyzed\n", captured_at="2025-02-01T00:00:00+00:00")
    store.save("r1", "hostname retained-2\n", captured_at="2025-03-01T00:00:00+00:00")
    newest = store.save("r1", "hostname newest\n", captured_at="2025-04-01T00:00:00+00:00")
    store.save_analysis(analyzed.id, "lint", True, {"passed": True})
    plan = store.plan_snapshot_retention(
        keep_per_device=2,
        older_than_days=30,
        now=datetime(2026, 1, 1, tzinfo=UTC),
    )
    assert [item["id"] for item in plan["candidates"]] == [oldest.id]
    assert plan["summary"]["protected_by_analysis"] == 1
    assert store.apply_snapshot_retention(plan) == 1
    assert store.get(oldest.id) is None
    assert store.get(analyzed.id) and store.get(newest.id)


def test_retention_policy_validation_and_apply_race_protection(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    old = store.save("r1", "hostname old\n", captured_at="2025-01-01T00:00:00+00:00")
    store.save("r1", "hostname new\n", captured_at="2026-01-01T00:00:00+00:00")
    with pytest.raises(ValueError, match="at least 1"):
        store.plan_snapshot_retention(keep_per_device=0)
    plan = store.plan_snapshot_retention(
        keep_per_device=1, older_than_days=30, now=datetime(2026, 2, 1, tzinfo=UTC)
    )
    store.save_analysis(old.id, "lint", True, {"passed": True})
    assert store.apply_snapshot_retention(plan) == 0
    assert store.get(old.id)
