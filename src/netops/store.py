"""SQLite persistence for immutable configuration snapshots."""

from __future__ import annotations

import hashlib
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

    def to_dict(self, *, include_config: bool = False) -> dict:
        result = {"id": self.id, "hostname": self.hostname, "captured_at": self.captured_at,
                  "config_sha256": self.config_sha256}
        if include_config:
            result["config"] = self.config
        return result


class SnapshotStore:
    def __init__(self, database: str | Path) -> None:
        self.database = Path(database)

    def initialize(self) -> None:
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hostname TEXT NOT NULL,
                    captured_at TEXT NOT NULL,
                    config_sha256 TEXT NOT NULL,
                    config TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS snapshots_hostname_time ON snapshots(hostname, captured_at DESC)"
            )

    def save(self, hostname: str, config: str, *, captured_at: str | None = None) -> Snapshot:
        if not config.strip():
            raise ValueError("refusing to store an empty configuration")
        self.initialize()
        timestamp = captured_at or datetime.now(UTC).isoformat()
        digest = hashlib.sha256(config.encode()).hexdigest()
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO snapshots(hostname, captured_at, config_sha256, config) VALUES (?, ?, ?, ?)",
                (hostname, timestamp, digest, config),
            )
            snapshot_id = int(cursor.lastrowid)
        return Snapshot(snapshot_id, hostname, timestamp, digest, config)

    def list(self, *, hostname: str | None = None) -> list[Snapshot]:
        self.initialize()
        query = "SELECT id, hostname, captured_at, config_sha256, config FROM snapshots"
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
                "SELECT id, hostname, captured_at, config_sha256, config FROM snapshots WHERE id = ?",
                (snapshot_id,),
            ).fetchone()
        return Snapshot(*row) if row else None

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
