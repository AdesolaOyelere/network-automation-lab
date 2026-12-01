"""Deterministic in-memory device used by the rollback workflow."""

import json
from pathlib import Path


class MockConfigDevice:
    def __init__(self, fixture: str | Path) -> None:
        data = json.loads(Path(fixture).read_text(encoding="utf-8"))
        self.hostname = data["hostname"]
        self.running_config = data["running_config"]
        self.snapshots: dict[str, str] = data["snapshots"]
        self.commands: list[str] = []

    def get_running_config(self) -> str:
        self.commands.append("show running-config")
        return self.running_config

    def get_snapshot(self, name: str) -> str:
        self.commands.append(f"load snapshot {name}")
        if name not in self.snapshots:
            raise KeyError(f"unknown snapshot: {name}")
        return self.snapshots[name]

    def replace_config(self, config: str) -> None:
        self.commands.append("configure replace")
        self.running_config = config
