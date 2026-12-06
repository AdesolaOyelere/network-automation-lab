"""Safe snapshot-based configuration rollback planning and execution."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from difflib import unified_diff
from typing import Any

from netops.models import Device, ValidationError
from netops.store import Snapshot, SnapshotStore
from netops.transports.base import ConfigReplaceTransport, TransportFactory


@dataclass(frozen=True)
class RollbackPlan:
    current_snapshot_id: int
    target_snapshot_id: int
    hostname: str
    changes_required: bool
    added: int
    removed: int
    diff: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "current_snapshot_id": self.current_snapshot_id,
            "target_snapshot_id": self.target_snapshot_id,
            "hostname": self.hostname,
            "changes_required": self.changes_required,
            "added": self.added,
            "removed": self.removed,
            "diff": list(self.diff),
        }


def normalize_config_text(config: str) -> str:
    return "\n".join(line.rstrip() for line in config.splitlines()).strip() + "\n"


def build_rollback_plan(current: Snapshot, target: Snapshot) -> RollbackPlan:
    if current.hostname != target.hostname:
        raise ValidationError("rollback snapshots must belong to the same device")
    before = normalize_config_text(current.config).splitlines()
    after = normalize_config_text(target.config).splitlines()
    diff = tuple(unified_diff(before, after, fromfile=f"snapshot-{current.id}",
                              tofile=f"snapshot-{target.id}", lineterm=""))
    added = sum(line.startswith("+") and not line.startswith("+++") for line in diff)
    removed = sum(line.startswith("-") and not line.startswith("---") for line in diff)
    return RollbackPlan(current.id, target.id, current.hostname, bool(diff), added, removed, diff)


def execute_rollback(
    store: SnapshotStore,
    current: Snapshot,
    target: Snapshot,
    device: Device,
    factory: TransportFactory,
) -> dict[str, Any]:
    if device.hostname != current.hostname:
        raise ValidationError("inventory device does not match rollback snapshot")
    transport: ConfigReplaceTransport = factory.create(device)  # type: ignore[assignment]
    live_before = normalize_config_text(transport.get_running_config())
    expected_before = normalize_config_text(current.config)
    if _digest(live_before) != _digest(expected_before):
        raise ValidationError("live configuration changed since the current snapshot; rollback refused")
    target_config = normalize_config_text(target.config)
    transport.replace_running_config(target_config)
    live_after = normalize_config_text(transport.get_running_config())
    verified = _digest(live_after) == _digest(target_config)
    result = {"applied": True, "verified": verified, "result_snapshot_id": None}
    if verified:
        snapshot = store.save(device.hostname, live_after, vendor=device.vendor.value, platform=device.platform)
        result["result_snapshot_id"] = snapshot.id
    return result


def _digest(config: str) -> str:
    return hashlib.sha256(config.encode()).hexdigest()
