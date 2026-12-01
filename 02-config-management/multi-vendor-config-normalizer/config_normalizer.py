"""Normalize IOS, EOS, and Junos interface configuration."""

import shlex
from ipaddress import ip_interface


def normalize_config(vendor: str, config: str) -> dict:
    vendor = vendor.lower()
    if vendor in {"ios", "eos"}:
        return _normalize_ios_like(vendor, config)
    if vendor == "junos":
        return _normalize_junos(config)
    raise ValueError(f"unsupported vendor: {vendor}")


def _normalize_ios_like(vendor: str, config: str) -> dict:
    hostname = None
    interfaces: dict[str, dict] = {}
    current: dict | None = None
    for raw in config.splitlines():
        line = raw.strip()
        if line.startswith("hostname "):
            hostname = line.split(maxsplit=1)[1]
            current = None
        elif line.startswith("interface "):
            name = line.split(maxsplit=1)[1]
            current = interfaces.setdefault(name, _interface(name))
        elif raw[:1].isspace() and current is not None:
            if line.startswith("description "):
                current["description"] = line.split(maxsplit=1)[1]
            elif line.startswith("ip address "):
                parts = line.split()
                current["ipv4"].append(str(ip_interface(f"{parts[2]}/{parts[3]}")))
            elif line == "shutdown":
                current["enabled"] = False
            elif line == "no shutdown":
                current["enabled"] = True
        elif line and line != "!":
            current = None
    if not hostname:
        raise ValueError("hostname is required")
    return {"vendor": vendor, "hostname": hostname,
            "interfaces": sorted(interfaces.values(), key=lambda item: item["name"])}


def _normalize_junos(config: str) -> dict:
    hostname = None
    interfaces: dict[str, dict] = {}
    for number, raw in enumerate(config.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = shlex.split(raw)
        if parts[:3] == ["set", "system", "host-name"] and len(parts) == 4:
            hostname = parts[3]
        elif parts[:2] == ["set", "interfaces"] and len(parts) >= 4:
            name = parts[2]
            interface = interfaces.setdefault(name, _interface(name))
            tail = parts[3:]
            if tail[:1] == ["description"] and len(tail) == 2:
                interface["description"] = tail[1]
            elif tail == ["disable"]:
                interface["enabled"] = False
            elif len(tail) == 6 and tail[:5] == ["unit", "0", "family", "inet", "address"]:
                interface["ipv4"].append(str(ip_interface(tail[5])))
        else:
            raise ValueError(f"line {number}: unsupported Junos statement")
    if not hostname:
        raise ValueError("hostname is required")
    return {"vendor": "junos", "hostname": hostname,
            "interfaces": sorted(interfaces.values(), key=lambda item: item["name"])}


def _interface(name: str) -> dict:
    return {"name": name, "description": None, "enabled": True, "ipv4": []}


def normalize_inventory(devices: list[dict]) -> dict:
    normalized = [normalize_config(device["vendor"], device["config"]) for device in devices]
    return {"devices": normalized, "summary": {
        "devices": len(normalized),
        "interfaces": sum(len(device["interfaces"]) for device in normalized),
        "addresses": sum(len(interface["ipv4"]) for device in normalized
                         for interface in device["interfaces"]),
    }}
