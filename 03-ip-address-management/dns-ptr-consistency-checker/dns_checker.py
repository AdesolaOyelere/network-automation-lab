"""Audit consistency between synthetic forward and reverse DNS records."""

from collections import defaultdict
from ipaddress import IPv4Network, ip_address, ip_network


def normalize_name(name: str) -> str:
    normalized = name.strip().rstrip(".").lower()
    if not normalized or any(not label for label in normalized.split(".")):
        raise ValueError(f"invalid DNS name: {name!r}")
    return normalized


def audit_dns(subnet_cidr: str, forward_records: list[dict], ptr_records: list[dict]) -> dict:
    subnet = ip_network(subnet_cidr)
    if not isinstance(subnet, IPv4Network):
        raise ValueError("only IPv4 subnets are supported")

    forward_by_ip: dict[str, set[str]] = defaultdict(set)
    addresses_by_name: dict[str, set[str]] = defaultdict(set)
    skipped_forward = 0
    for record in forward_records:
        name = normalize_name(record["name"])
        for raw_address in record["addresses"]:
            address = ip_address(raw_address)
            if address not in subnet:
                skipped_forward += 1
                continue
            key = str(address)
            forward_by_ip[key].add(name)
            addresses_by_name[name].add(key)

    ptr_by_ip: dict[str, set[str]] = defaultdict(set)
    skipped_ptr = 0
    for record in ptr_records:
        address = ip_address(record["address"])
        if address not in subnet:
            skipped_ptr += 1
            continue
        ptr_by_ip[str(address)].add(normalize_name(record["name"]))

    findings = []
    for address, names in sorted(forward_by_ip.items(), key=lambda item: int(ip_address(item[0]))):
        targets = ptr_by_ip.get(address, set())
        if len(names) > 1:
            findings.append({"type": "ambiguous_forward", "address": address, "names": sorted(names)})
        if not targets:
            findings.append({"type": "missing_ptr", "address": address, "forward_names": sorted(names)})
        elif len(targets) > 1:
            findings.append({"type": "ambiguous_ptr", "address": address, "ptr_names": sorted(targets)})
        elif not targets.issubset(names):
            findings.append({"type": "ptr_mismatch", "address": address,
                             "forward_names": sorted(names), "ptr_name": next(iter(targets))})

    for address, targets in sorted(ptr_by_ip.items(), key=lambda item: int(ip_address(item[0]))):
        if address not in forward_by_ip:
            findings.append({"type": "orphan_ptr", "address": address, "ptr_names": sorted(targets)})
        for target in targets:
            if target in addresses_by_name and address not in addresses_by_name[target]:
                findings.append({"type": "reverse_points_to_wrong_address", "address": address,
                                 "ptr_name": target,
                                 "forward_addresses": sorted(addresses_by_name[target], key=ip_address)})

    finding_types = ("missing_ptr", "orphan_ptr", "ptr_mismatch", "ambiguous_forward",
                     "ambiguous_ptr", "reverse_points_to_wrong_address")
    findings.sort(key=lambda item: (int(ip_address(item["address"])), item["type"]))
    summary = {kind: sum(item["type"] == kind for item in findings) for kind in finding_types}
    return {
        "subnet": str(subnet),
        "consistent": not findings,
        "forward_addresses_audited": len(forward_by_ip),
        "ptr_addresses_audited": len(ptr_by_ip),
        "skipped_out_of_scope": {"forward_addresses": skipped_forward, "ptr_records": skipped_ptr},
        "summary": summary,
        "findings": findings,
    }
