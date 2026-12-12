"""Deterministic remediation planning derived from explained drift findings."""

from __future__ import annotations

import hashlib
import hmac

from netops.config.drift import compare_configs
from netops.models import Vendor


def build_remediation_plan(vendor: str | Vendor, golden: str, running: str) -> dict:
    selected = vendor.value if isinstance(vendor, Vendor) else vendor.lower()
    drift = compare_configs(selected, golden, running)
    actions = [_action(selected, index, finding.to_dict())
               for index, finding in enumerate(drift.findings, 1)]
    manual = sum(not action["automatable"] for action in actions)
    return {
        "schema": "netops-remediation-v1",
        "vendor": selected,
        "status": "compliant" if not actions else "manual-review" if manual else "approval-required",
        "preconditions": {
            "running_sha256": _sha256(running),
            "golden_sha256": _sha256(golden),
            "require_running_hash_match": True,
        },
        "summary": {
            "actions": len(actions),
            "automatable": len(actions) - manual,
            "manual_review": manual,
        },
        "actions": actions,
        "verification": {
            "method": "collect-and-recompare",
            "success_condition": "zero drift findings against the same golden SHA-256",
        },
    }


def verify_remediation_plan(plan: dict, planned_running: str, current_running: str, golden: str) -> dict:
    """Verify plan integrity and reject stale running or golden configuration."""
    vendor = plan.get("vendor", "")
    expected = build_remediation_plan(vendor, golden, planned_running)
    preconditions = plan.get("preconditions", {})
    checks = {
        "schema_supported": plan.get("schema") == "netops-remediation-v1",
        "plan_untampered": hmac.compare_digest(_canonical(plan), _canonical(expected)),
        "running_state_current": hmac.compare_digest(
            str(preconditions.get("running_sha256", "")), _sha256(current_running)
        ),
        "golden_baseline_current": hmac.compare_digest(
            str(preconditions.get("golden_sha256", "")), _sha256(golden)
        ),
    }
    return {
        "valid": all(checks.values()),
        "checks": checks,
        "plan_status": plan.get("status"),
        "actions": len(plan.get("actions", [])),
    }


def _action(vendor: str, index: int, finding: dict) -> dict:
    rule = finding["rule"]
    details = finding["details"]
    explanation = details["explanation"]
    risk = explanation["risk"]
    context = finding["context"]
    commands: list[str] = []
    operation = "manual"
    if rule == "config-missing":
        operation = "add"
        commands = [details["command"]]
    elif rule == "config-unexpected":
        operation = "remove"
        commands = [_remove_command(vendor, details["command"])]
    elif rule == "config-changed":
        operation = "replace"
        commands = _replace_commands(vendor, details["actual"], details["expected"])
    elif rule == "config-order-changed":
        commands = list(details["expected"])
    automatable = rule != "config-order-changed" and risk in {"low", "medium"}
    return {
        "id": f"R{index:03d}",
        "operation": operation,
        "context": context,
        "commands": commands,
        "risk": risk,
        "category": explanation["category"],
        "impact": explanation["impact"],
        "automatable": automatable,
        "approval_required": True,
        "reason": (
            "Order-sensitive or high-impact changes require an operator-authored procedure."
            if not automatable else "Command is proposed only; an operator must approve execution."
        ),
        "source_rule": rule,
    }


def _remove_command(vendor: str, command: str) -> str:
    if vendor == Vendor.JUNOS.value and command.startswith("set "):
        return f"delete {command[4:]}"
    return command[3:] if command.startswith("no ") else f"no {command}"


def _replace_commands(vendor: str, actual: str, expected: str) -> list[str]:
    if vendor == Vendor.JUNOS.value:
        return [_remove_command(vendor, actual), expected]
    return [expected]


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _canonical(value: dict) -> bytes:
    import json

    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
