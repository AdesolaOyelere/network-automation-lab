"""Normalize IOS, EOS, and Junos interface configuration into one schema."""

from __future__ import annotations

import shlex
from dataclasses import dataclass, field
from ipaddress import ip_interface
from typing import Any

from netops.models import ValidationError, Vendor


@dataclass
class NormalizedInterface:
    name: str
    source_line: int
    description: str | None = None
    enabled: bool = True
    ipv4: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "source_line": self.source_line, "description": self.description,
                "enabled": self.enabled, "ipv4": self.ipv4}


def normalize_config(vendor: str | Vendor, config: str) -> dict[str, Any]:
    try:
        selected = vendor if isinstance(vendor, Vendor) else Vendor(vendor.lower())
    except ValueError as exc:
        raise ValidationError(f"unsupported vendor: {vendor}") from exc
    if selected in {Vendor.IOS, Vendor.EOS}:
        return _normalize_ios_like(selected, config)
    return _normalize_junos(config)


def _normalize_ios_like(vendor: Vendor, config: str) -> dict[str, Any]:
    hostname = None
    interfaces: dict[str, NormalizedInterface] = {}
    current: NormalizedInterface | None = None
    for number, raw in enumerate(config.splitlines(), 1):
        line = raw.strip()
        if not line or line == "!":
            continue
        if not raw[0].isspace():
            current = None
            if line.startswith("hostname "):
                hostname = line.split(maxsplit=1)[1]
            elif line.startswith("interface "):
                name = line.split(maxsplit=1)[1]
                current = interfaces.setdefault(name, NormalizedInterface(name, number))
            continue
        if current is None:
            continue
        if line.startswith("description "):
            current.description = line.split(maxsplit=1)[1]
        elif line.startswith("ip address "):
            parts = line.split()
            if len(parts) == 3 and "/" in parts[2]:
                value = parts[2]
            elif len(parts) >= 4:
                value = f"{parts[2]}/{parts[3]}"
            else:
                raise ValidationError(f"line {number}: invalid IPv4 address command")
            try:
                address = str(ip_interface(value))
            except ValueError as exc:
                raise ValidationError(f"line {number}: invalid IPv4 address or mask") from exc
            current.ipv4.append({"address": address, "source_line": number})
        elif line == "shutdown":
            current.enabled = False
        elif line == "no shutdown":
            current.enabled = True
    if not hostname:
        raise ValidationError("configuration hostname is required")
    return {"vendor": vendor.value, "hostname": hostname,
            "interfaces": [item.to_dict() for item in sorted(interfaces.values(), key=lambda item: item.name)]}


def _normalize_junos(config: str) -> dict[str, Any]:
    hostname = None
    interfaces: dict[str, NormalizedInterface] = {}
    for number, raw in enumerate(config.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            parts = shlex.split(raw)
        except ValueError as exc:
            raise ValidationError(f"line {number}: invalid Junos syntax") from exc
        if parts[:3] == ["set", "system", "host-name"] and len(parts) == 4:
            hostname = parts[3]
            continue
        if parts[:2] != ["set", "interfaces"] or len(parts) < 4:
            continue
        name = parts[2]
        interface = interfaces.setdefault(name, NormalizedInterface(name, number))
        tail = parts[3:]
        if tail[:1] == ["description"] and len(tail) == 2:
            interface.description = tail[1]
        elif tail == ["disable"]:
            interface.enabled = False
        elif len(tail) == 6 and tail[:5] == ["unit", "0", "family", "inet", "address"]:
            try:
                address = str(ip_interface(tail[5]))
            except ValueError as exc:
                raise ValidationError(f"line {number}: invalid IPv4 address") from exc
            if ":" not in address:
                interface.ipv4.append({"address": address, "source_line": number})
    if not hostname:
        raise ValidationError("configuration hostname is required")
    return {"vendor": Vendor.JUNOS.value, "hostname": hostname,
            "interfaces": [item.to_dict() for item in sorted(interfaces.values(), key=lambda item: item.name)]}
