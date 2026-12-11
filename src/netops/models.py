"""Validated domain models shared across NetOps services."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from ipaddress import IPv4Address, IPv6Address, ip_address
from typing import Any

HOSTNAME_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
HOSTNAME_RE = re.compile(rf"(?=.{{1,253}}\.?$){HOSTNAME_LABEL}(?:\.{HOSTNAME_LABEL})*\.?")
CREDENTIAL_REF_RE = re.compile(r"[a-z][a-z0-9_-]{0,63}")


class ValidationError(ValueError):
    """Raised when external data cannot form a valid domain model."""


class Vendor(StrEnum):
    IOS = "ios"
    EOS = "eos"
    JUNOS = "junos"


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True)
class Device:
    hostname: str
    address: IPv4Address | IPv6Address
    vendor: Vendor
    platform: str
    groups: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    credential_ref: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, index: int) -> Device:
        if not isinstance(data, dict):
            raise ValidationError(f"device {index}: entry must be an object")
        required = {"hostname", "address", "vendor", "platform"}
        allowed = required | {"groups", "tags", "credential_ref"}
        missing = required - data.keys()
        unknown = data.keys() - allowed
        if missing:
            raise ValidationError(f"device {index}: missing fields: {', '.join(sorted(missing))}")
        if unknown:
            raise ValidationError(f"device {index}: unknown fields: {', '.join(sorted(unknown))}")
        hostname = str(data["hostname"]).strip().lower()
        if not HOSTNAME_RE.fullmatch(hostname):
            raise ValidationError(f"device {index}: invalid hostname")
        try:
            address = ip_address(data["address"])
        except ValueError as exc:
            raise ValidationError(f"device {index}: invalid management address") from exc
        try:
            vendor = Vendor(str(data["vendor"]).lower())
        except ValueError as exc:
            choices = ", ".join(item.value for item in Vendor)
            raise ValidationError(f"device {index}: vendor must be one of: {choices}") from exc
        platform = str(data["platform"]).strip().lower()
        if not platform:
            raise ValidationError(f"device {index}: platform cannot be empty")
        credential_ref = data.get("credential_ref")
        if credential_ref is not None:
            credential_ref = str(credential_ref).strip().lower()
            if not CREDENTIAL_REF_RE.fullmatch(credential_ref):
                raise ValidationError(f"device {index}: invalid credential_ref")
        return cls(
            hostname=hostname,
            address=address,
            vendor=vendor,
            platform=platform,
            groups=_string_tuple(data.get("groups", []), index=index, field_name="groups"),
            tags=_string_tuple(data.get("tags", []), index=index, field_name="tags"),
            credential_ref=credential_ref,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "hostname": self.hostname,
            "address": str(self.address),
            "vendor": self.vendor.value,
            "platform": self.platform,
            "groups": list(self.groups),
            "tags": list(self.tags),
            "credential_ref": self.credential_ref,
        }


@dataclass(frozen=True)
class Inventory:
    devices: tuple[Device, ...]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Inventory:
        if not isinstance(data, dict) or set(data) != {"devices"}:
            raise ValidationError("inventory root must contain only a devices list")
        raw_devices = data["devices"]
        if not isinstance(raw_devices, list) or not raw_devices:
            raise ValidationError("inventory devices must be a non-empty list")
        devices = tuple(Device.from_dict(item, index=index) for index, item in enumerate(raw_devices, 1))
        hostnames = [device.hostname for device in devices]
        addresses = [device.address for device in devices]
        if len(hostnames) != len(set(hostnames)):
            raise ValidationError("inventory hostnames must be unique")
        if len(addresses) != len(set(addresses)):
            raise ValidationError("inventory management addresses must be unique")
        return cls(devices)

    def to_dict(self) -> dict[str, Any]:
        return {"devices": [device.to_dict() for device in self.devices]}


@dataclass(frozen=True)
class CollectionResult:
    hostname: str
    success: bool
    snapshot_id: int | None = None
    config_sha256: str | None = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "hostname": self.hostname,
            "success": self.success,
            "snapshot_id": self.snapshot_id,
            "config_sha256": self.config_sha256,
            "error": self.error,
            "metadata": self.metadata,
        }


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: Severity
    message: str
    context: str = "global"
    line: int | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "severity": self.severity.value,
            "message": self.message,
            "context": self.context,
            "line": self.line,
            "details": self.details,
        }


@dataclass(frozen=True)
class AnalysisResult:
    kind: str
    passed: bool
    summary: dict[str, int]
    findings: tuple[Finding, ...] = ()
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "passed": self.passed,
            "summary": self.summary,
            "findings": [finding.to_dict() for finding in self.findings],
            "data": self.data,
        }


def _string_tuple(value: Any, *, index: int, field_name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValidationError(f"device {index}: {field_name} must be a list of non-empty strings")
    normalized = tuple(dict.fromkeys(item.strip().lower() for item in value))
    return normalized
