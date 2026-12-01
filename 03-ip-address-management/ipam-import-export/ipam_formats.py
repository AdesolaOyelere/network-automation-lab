"""Strict IPAM record normalization across CSV, JSON, and simple YAML."""

import csv
import io
import json
from ipaddress import ip_network

FIELDS = ("prefix", "status", "site", "description")
STATUSES = {"available", "allocated", "reserved"}


def load_records(text: str, format_name: str) -> list[dict]:
    format_name = format_name.lower()
    if format_name == "json":
        raw = json.loads(text)
    elif format_name == "csv":
        raw = list(csv.DictReader(io.StringIO(text)))
    elif format_name in {"yaml", "yml"}:
        raw = _load_yaml(text)
    else:
        raise ValueError(f"unsupported format: {format_name}")
    if not isinstance(raw, list):
        raise ValueError("IPAM input must contain a list of records")
    return normalize_records(raw)


def normalize_records(records: list[dict]) -> list[dict]:
    normalized = []
    seen = set()
    for index, item in enumerate(records, 1):
        if not isinstance(item, dict) or set(item) != set(FIELDS):
            raise ValueError(f"record {index}: fields must be {', '.join(FIELDS)}")
        try:
            network = ip_network(str(item["prefix"]), strict=True)
        except ValueError as exc:
            raise ValueError(f"record {index}: invalid aligned prefix") from exc
        prefix = str(network)
        if prefix in seen:
            raise ValueError(f"record {index}: duplicate prefix {prefix}")
        seen.add(prefix)
        status = str(item["status"]).lower()
        if status not in STATUSES:
            raise ValueError(f"record {index}: invalid status {status}")
        normalized.append({"prefix": prefix, "status": status,
                           "site": str(item["site"]).strip(),
                           "description": str(item["description"]).strip()})
    return sorted(normalized, key=lambda item: (ip_network(item["prefix"]).version,
                                                int(ip_network(item["prefix"]).network_address),
                                                ip_network(item["prefix"]).prefixlen))


def dump_records(records: list[dict], format_name: str) -> str:
    records = normalize_records(records)
    format_name = format_name.lower()
    if format_name == "json":
        return json.dumps(records, indent=2) + "\n"
    if format_name == "csv":
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
        return output.getvalue()
    if format_name in {"yaml", "yml"}:
        lines = []
        for item in records:
            lines.append(f"- prefix: {_quote(item['prefix'])}")
            lines.extend(f"  {field}: {_quote(item[field])}" for field in FIELDS[1:])
        return "\n".join(lines) + "\n"
    raise ValueError(f"unsupported format: {format_name}")


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _load_yaml(text: str) -> list[dict]:
    records = []
    current = None
    for number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        line = raw.strip()
        if line.startswith("- "):
            current = {}
            records.append(current)
            line = line[2:]
        if current is None or ":" not in line:
            raise ValueError(f"line {number}: invalid YAML record")
        key, value = line.split(":", 1)
        key = key.strip()
        if key in current:
            raise ValueError(f"line {number}: duplicate YAML field {key}")
        try:
            current[key] = json.loads(value.strip())
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {number}: values must be quoted") from exc
    return records
