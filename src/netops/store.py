"""SQLite persistence for immutable configuration snapshots."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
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


LATEST_SCHEMA_VERSION = 3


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

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
