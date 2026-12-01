"""Audit DHCP scope boundaries, overlap, exclusions, and utilization."""

from ipaddress import IPv4Address, IPv4Network, ip_address, ip_network


def audit_scopes(scopes: list[dict], exhaustion_threshold: float = 0.8) -> dict:
    if not 0 < exhaustion_threshold <= 1:
        raise ValueError("threshold must be between 0 and 1")
    parsed = [_parse_scope(scope) for scope in scopes]
    findings = []
    scope_results = []
    for scope, network, start, end, exclusions, leases in parsed:
        invalid_exclusions = sorted(str(item) for item in exclusions if not start <= item <= end)
        for address in invalid_exclusions:
            findings.append({"type": "invalid_exclusion", "scope": scope["name"], "address": address})
        usable_exclusions = {item for item in exclusions if start <= item <= end}
        capacity = int(end) - int(start) + 1 - len(usable_exclusions)
        active = {item for item in leases if start <= item <= end and item not in usable_exclusions}
        utilization = len(active) / capacity if capacity else 1.0
        if len(leases) != len(set(leases)):
            findings.append({"type": "duplicate_lease", "scope": scope["name"]})
        if utilization >= exhaustion_threshold:
            findings.append({"type": "exhaustion_risk", "scope": scope["name"],
                             "utilization_percent": round(utilization * 100, 1)})
        scope_results.append({"name": scope["name"], "network": str(network),
                              "pool": f"{start}-{end}", "capacity": capacity,
                              "active_leases": len(active),
                              "utilization_percent": round(utilization * 100, 1)})
    for index, left in enumerate(parsed):
        for right in parsed[index + 1 :]:
            if int(left[2]) <= int(right[3]) and int(right[2]) <= int(left[3]):
                overlap_start = max(left[2], right[2])
                overlap_end = min(left[3], right[3])
                findings.append({"type": "pool_overlap", "scopes": [left[0]["name"], right[0]["name"]],
                                 "range": f"{overlap_start}-{overlap_end}"})
    findings.sort(key=lambda item: (item["type"], str(item.get("scope", item.get("scopes")))))
    counts = {kind: sum(item["type"] == kind for item in findings)
              for kind in ("pool_overlap", "exhaustion_risk", "invalid_exclusion", "duplicate_lease")}
    return {"healthy": not findings, "threshold_percent": exhaustion_threshold * 100,
            "summary": counts, "scopes": scope_results, "findings": findings}


def _parse_scope(scope: dict) -> tuple[dict, IPv4Network, IPv4Address, IPv4Address, set, list]:
    network = ip_network(scope["network"])
    start, end = ip_address(scope["pool_start"]), ip_address(scope["pool_end"])
    if start > end or start not in network or end not in network:
        raise ValueError(f"{scope['name']}: pool must be ordered and inside its network")
    if start in {network.network_address, network.broadcast_address} or end in {
        network.network_address, network.broadcast_address
    }:
        raise ValueError(f"{scope['name']}: pool includes a reserved network address")
    exclusions = {ip_address(item) for item in scope.get("exclusions", [])}
    leases = [ip_address(item) for item in scope.get("active_leases", [])]
    return scope, network, start, end, exclusions, leases
