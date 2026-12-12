"""SQLite persistence for immutable configuration snapshots."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path


@dataclass(frozen=True)
class Snapshot:
    id: int
    hostname: str
    captured_at: str
    config_sha256: str
    config: str
    vendor: str | None = None
    platform: str | None = None

    def to_dict(self, *, include_config: bool = False) -> dict:
        result = {"id": self.id, "hostname": self.hostname, "captured_at": self.captured_at,
                  "config_sha256": self.config_sha256, "vendor": self.vendor, "platform": self.platform}
        if include_config:
            result["config"] = self.config
        return result


@dataclass(frozen=True)
class StoredAnalysis:
    id: int
    snapshot_id: int
    kind: str
    created_at: str
    passed: bool
    result: dict

    def to_dict(self) -> dict:
        return {"id": self.id, "snapshot_id": self.snapshot_id, "kind": self.kind,
                "created_at": self.created_at, "passed": self.passed, "result": self.result}


@dataclass(frozen=True)
class StoredExecution:
    id: int
    operation: str
    started_at: str
    completed_at: str | None
    status: str
    request: dict
    result: dict | None

    def to_dict(self) -> dict:
        return {"id": self.id, "operation": self.operation, "started_at": self.started_at,
                "completed_at": self.completed_at, "status": self.status,
                "request": self.request, "result": self.result}


LATEST_SCHEMA_VERSION = 4


class SnapshotStore:
    def __init__(self, database: str | Path) -> None:
        self.database = Path(database)

    def initialize(self) -> None:
        self.database.parent.mkdir(parents=True, exist_ok=True)
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
            applied = {row[0] for row in connection.execute("SELECT version FROM schema_migrations")}
            for version in range(1, LATEST_SCHEMA_VERSION + 1):
                if version in applied:
                    continue
                self._apply_migration(connection, version)
                connection.execute(
                    "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                    (version, datetime.now(UTC).isoformat()),
                )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _apply_migration(connection: sqlite3.Connection, version: int) -> None:
        if version == 1:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hostname TEXT NOT NULL,
                    captured_at TEXT NOT NULL,
                    config_sha256 TEXT NOT NULL,
                    config TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS snapshots_hostname_time ON snapshots(hostname, captured_at DESC)"
            )
        elif version == 2:
            columns = {row[1] for row in connection.execute("PRAGMA table_info(snapshots)")}
            if "vendor" not in columns:
                connection.execute("ALTER TABLE snapshots ADD COLUMN vendor TEXT")
            if "platform" not in columns:
                connection.execute("ALTER TABLE snapshots ADD COLUMN platform TEXT")
        elif version == 3:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
                    kind TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    passed INTEGER NOT NULL CHECK (passed IN (0, 1)),
                    result_json TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE INDEX IF NOT EXISTS analyses_snapshot_kind
                   ON analyses(snapshot_id, kind, created_at DESC)"""
            )
        elif version == 4:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS executions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    operation TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    status TEXT NOT NULL CHECK (status IN ('running', 'succeeded', 'partial', 'failed')),
                    request_json TEXT NOT NULL,
                    result_json TEXT
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS executions_started ON executions(started_at DESC)"
            )

    def save(
        self,
        hostname: str,
        config: str,
        *,
        captured_at: str | None = None,
        vendor: str | None = None,
        platform: str | None = None,
    ) -> Snapshot:
        if not config.strip():
            raise ValueError("refusing to store an empty configuration")
        self.initialize()
        timestamp = captured_at or datetime.now(UTC).isoformat()
        digest = hashlib.sha256(config.encode()).hexdigest()
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO snapshots(hostname, captured_at, config_sha256, config, vendor, platform)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (hostname, timestamp, digest, config, vendor, platform),
            )
            snapshot_id = int(cursor.lastrowid)
        return Snapshot(snapshot_id, hostname, timestamp, digest, config, vendor, platform)

    def list(self, *, hostname: str | None = None) -> list[Snapshot]:
        self.initialize()
        query = "SELECT id, hostname, captured_at, config_sha256, config, vendor, platform FROM snapshots"
        parameters: tuple[str, ...] = ()
        if hostname:
            query += " WHERE hostname = ?"
            parameters = (hostname,)
        query += " ORDER BY captured_at DESC, id DESC"
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [Snapshot(*row) for row in rows]

    def get(self, snapshot_id: int) -> Snapshot | None:
        self.initialize()
        with self._connect() as connection:
            row = connection.execute(
                """SELECT id, hostname, captured_at, config_sha256, config, vendor, platform
                   FROM snapshots WHERE id = ?""",
                (snapshot_id,),
            ).fetchone()
        return Snapshot(*row) if row else None

    def latest_by_hostname(self, hostnames: list[str] | tuple[str, ...]) -> dict[str, Snapshot]:
        wanted = set(hostnames)
        latest = {}
        for snapshot in self.list():
            if snapshot.hostname in wanted and snapshot.hostname not in latest:
                latest[snapshot.hostname] = snapshot
        return latest

    def plan_snapshot_retention(
        self,
        *,
        keep_per_device: int = 5,
        older_than_days: int = 90,
        now: datetime | None = None,
    ) -> dict:
        if keep_per_device < 1:
            raise ValueError("keep_per_device must be at least 1")
        if older_than_days < 1:
            raise ValueError("older_than_days must be at least 1")
        reference = now or datetime.now(UTC)
        if reference.tzinfo is None:
            reference = reference.replace(tzinfo=UTC)
        cutoff = reference - timedelta(days=older_than_days)
        snapshots = self.list()
        with self._connect() as connection:
            analyzed = {row[0] for row in connection.execute("SELECT DISTINCT snapshot_id FROM analyses")}
        per_device: dict[str, list[Snapshot]] = {}
        for snapshot in snapshots:
            per_device.setdefault(snapshot.hostname, []).append(snapshot)
        candidates = []
        protected_by_analysis = 0
        protected_by_minimum = 0
        for device_snapshots in per_device.values():
            for index, snapshot in enumerate(device_snapshots):
                if index < keep_per_device:
                    protected_by_minimum += 1
                    continue
                try:
                    captured = datetime.fromisoformat(snapshot.captured_at)
                    if captured.tzinfo is None:
                        captured = captured.replace(tzinfo=UTC)
                except ValueError:
                    continue
                if captured >= cutoff:
                    continue
                if snapshot.id in analyzed:
                    protected_by_analysis += 1
                    continue
                candidates.append(snapshot.to_dict())
        candidates.sort(key=lambda item: (item["hostname"], item["captured_at"], item["id"]))
        return {
            "policy": {"keep_per_device": keep_per_device, "older_than_days": older_than_days,
                       "cutoff": cutoff.isoformat()},
            "candidates": candidates,
            "summary": {"snapshots": len(snapshots), "candidates": len(candidates),
                        "protected_by_minimum": protected_by_minimum,
                        "protected_by_analysis": protected_by_analysis},
        }

    def apply_snapshot_retention(self, plan: dict) -> int:
        identifiers = [int(item["id"]) for item in plan.get("candidates", [])]
        if not identifiers:
            return 0
        self.initialize()
        placeholders = ",".join("?" for _ in identifiers)
        with self._connect() as connection:
            cursor = connection.execute(
                f"""DELETE FROM snapshots
                    WHERE id IN ({placeholders})
                    AND id NOT IN (SELECT DISTINCT snapshot_id FROM analyses)""",
                identifiers,
            )
        return cursor.rowcount

    def save_analysis(self, snapshot_id: int, kind: str, passed: bool, result: dict) -> StoredAnalysis:
        self.initialize()
        timestamp = datetime.now(UTC).isoformat()
        payload = json.dumps(result, sort_keys=True)
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO analyses(snapshot_id, kind, created_at, passed, result_json)
                   VALUES (?, ?, ?, ?, ?)""",
                (snapshot_id, kind, timestamp, int(passed), payload),
            )
            analysis_id = int(cursor.lastrowid)
        return StoredAnalysis(analysis_id, snapshot_id, kind, timestamp, passed, json.loads(payload))

    def list_analyses(self, *, snapshot_id: int | None = None) -> list[StoredAnalysis]:
        self.initialize()
        query = "SELECT id, snapshot_id, kind, created_at, passed, result_json FROM analyses"
        parameters: tuple[int, ...] = ()
        if snapshot_id is not None:
            query += " WHERE snapshot_id = ?"
            parameters = (snapshot_id,)
        query += " ORDER BY created_at DESC, id DESC"
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [StoredAnalysis(row[0], row[1], row[2], row[3], bool(row[4]), json.loads(row[5])) for row in rows]

    def get_analysis(self, analysis_id: int) -> StoredAnalysis | None:
        self.initialize()
        with self._connect() as connection:
            row = connection.execute(
                """SELECT id, snapshot_id, kind, created_at, passed, result_json
                   FROM analyses WHERE id = ?""",
                (analysis_id,),
            ).fetchone()
        if row is None:
            return None
        return StoredAnalysis(row[0], row[1], row[2], row[3], bool(row[4]), json.loads(row[5]))

    def start_execution(self, operation: str, request: dict) -> StoredExecution:
        self.initialize()
        timestamp = datetime.now(UTC).isoformat()
        request_json = json.dumps(request, sort_keys=True)
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO executions(operation, started_at, status, request_json)
                   VALUES (?, ?, 'running', ?)""",
                (operation, timestamp, request_json),
            )
            execution_id = int(cursor.lastrowid)
        return StoredExecution(execution_id, operation, timestamp, None, "running", json.loads(request_json), None)

    def finish_execution(self, execution_id: int, status: str, result: dict) -> StoredExecution:
        if status not in {"succeeded", "partial", "failed"}:
            raise ValueError(f"invalid execution status: {status}")
        self.initialize()
        timestamp = datetime.now(UTC).isoformat()
        result_json = json.dumps(result, sort_keys=True)
        with self._connect() as connection:
            cursor = connection.execute(
                """UPDATE executions SET completed_at = ?, status = ?, result_json = ?
                   WHERE id = ? AND status = 'running'""",
                (timestamp, status, result_json, execution_id),
            )
            if cursor.rowcount != 1:
                raise ValueError(f"execution {execution_id} is missing or already completed")
        execution = self.get_execution(execution_id)
        if execution is None:  # defensive: the completed row must still exist
            raise ValueError(f"execution {execution_id} disappeared after completion")
        return execution

    def get_execution(self, execution_id: int) -> StoredExecution | None:
        self.initialize()
        with self._connect() as connection:
            row = connection.execute(
                """SELECT id, operation, started_at, completed_at, status, request_json, result_json
                   FROM executions WHERE id = ?""",
                (execution_id,),
            ).fetchone()
        return self._execution_from_row(row) if row else None

    def list_executions(self) -> list[StoredExecution]:
        self.initialize()
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT id, operation, started_at, completed_at, status, request_json, result_json
                   FROM executions ORDER BY started_at DESC, id DESC"""
            ).fetchall()
        return [self._execution_from_row(row) for row in rows]

    def check_integrity(self) -> dict:
        self.initialize()
        with self._connect() as connection:
            quick_check = connection.execute("PRAGMA quick_check").fetchone()[0]
            foreign_key_violations = [list(row) for row in connection.execute("PRAGMA foreign_key_check")]
            schema_version = connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
            counts = {
                table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("snapshots", "analyses", "executions")
            }
        return {
            "healthy": quick_check == "ok" and not foreign_key_violations and schema_version == LATEST_SCHEMA_VERSION,
            "quick_check": quick_check,
            "foreign_key_violations": foreign_key_violations,
            "schema_version": schema_version,
            "latest_schema_version": LATEST_SCHEMA_VERSION,
            "counts": counts,
        }

    def backup(self, destination: str | Path, *, overwrite: bool = False) -> dict:
        self.initialize()
        target = Path(destination)
        if self.database.resolve() == target.resolve():
            raise ValueError("backup destination must differ from the source database")
        if target.exists() and not overwrite:
            raise FileExistsError(f"backup destination already exists: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        handle = tempfile.NamedTemporaryFile(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent, delete=False)
        temporary = Path(handle.name)
        handle.close()
        try:
            with self._connect() as source, sqlite3.connect(temporary) as backup:
                source.backup(backup)
                check = backup.execute("PRAGMA quick_check").fetchone()[0]
                if check != "ok":
                    raise sqlite3.DatabaseError(f"backup integrity check failed: {check}")
            os.replace(temporary, target)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
        return {"source": str(self.database), "destination": str(target), "bytes": target.stat().st_size,
                "integrity": "ok"}

    @staticmethod
    def _execution_from_row(row: tuple) -> StoredExecution:
        return StoredExecution(row[0], row[1], row[2], row[3], row[4], json.loads(row[5]),
                               json.loads(row[6]) if row[6] else None)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
