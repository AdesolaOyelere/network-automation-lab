"""Preview and verify an exact configuration rollback."""

from difflib import unified_diff
from typing import Protocol


class RollbackDevice(Protocol):
    hostname: str

    def get_running_config(self) -> str: ...

    def get_snapshot(self, name: str) -> str: ...

    def replace_config(self, config: str) -> None: ...


def normalize(config: str) -> str:
    """Normalize line endings and trailing whitespace without changing order."""
    return "\n".join(line.rstrip() for line in config.splitlines()).strip() + "\n"


def preview_rollback(current: str, target: str) -> dict:
    current_lines = normalize(current).splitlines()
    target_lines = normalize(target).splitlines()
    diff = list(
        unified_diff(current_lines, target_lines, fromfile="running", tofile="snapshot", lineterm="")
    )
    added = sum(line.startswith("+") and not line.startswith("+++") for line in diff)
    removed = sum(line.startswith("-") and not line.startswith("---") for line in diff)
    return {"changes_required": bool(diff), "added": added, "removed": removed, "diff": diff}


def rollback(device: RollbackDevice, snapshot: str, *, apply: bool = False) -> dict:
    current = device.get_running_config()
    target = device.get_snapshot(snapshot)
    preview = preview_rollback(current, target)
    applied = False
    verified = False
    if apply and preview["changes_required"]:
        device.replace_config(normalize(target))
        applied = True
        verified = normalize(device.get_running_config()) == normalize(target)
    return {
        "hostname": device.hostname,
        "snapshot": snapshot,
        **preview,
        "applied": applied,
        "verified": verified,
    }
