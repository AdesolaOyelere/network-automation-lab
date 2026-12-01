"""Cross-device VLAN definition consistency checks."""

from collections import defaultdict


def audit_vlans(inventory: dict, expected: list[dict]) -> dict:
    expected_by_id = {item["id"]: item["name"] for item in expected}
    if len(expected_by_id) != len(expected):
        raise ValueError("expected VLAN IDs must be unique")
    findings = []
    observed_names: dict[int, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for device in inventory["devices"]:
        hostname = device["hostname"]
        vlans = {item["id"]: item["name"] for item in device["vlans"]}
        if len(vlans) != len(device["vlans"]):
            raise ValueError(f"{hostname}: duplicate VLAN ID")
        for vlan_id, expected_name in expected_by_id.items():
            if vlan_id not in vlans:
                findings.append({"type": "missing", "hostname": hostname, "vlan_id": vlan_id,
                                 "expected": expected_name})
            elif vlans[vlan_id] != expected_name:
                findings.append({"type": "name_mismatch", "hostname": hostname,
                                 "vlan_id": vlan_id, "expected": expected_name,
                                 "actual": vlans[vlan_id]})
        for vlan_id, name in vlans.items():
            observed_names[vlan_id][name].append(hostname)
            if vlan_id not in expected_by_id:
                findings.append({"type": "unexpected", "hostname": hostname,
                                 "vlan_id": vlan_id, "actual": name})
    conflicts = [
        {"vlan_id": vlan_id, "names": dict(sorted(names.items()))}
        for vlan_id, names in observed_names.items()
        if len(names) > 1
    ]
    findings.sort(key=lambda item: (item["hostname"], item["vlan_id"], item["type"]))
    conflicts.sort(key=lambda item: item["vlan_id"])
    counts = {kind: sum(item["type"] == kind for item in findings)
              for kind in ("missing", "name_mismatch", "unexpected")}
    return {"consistent": not findings, "devices_checked": len(inventory["devices"]),
            "summary": counts, "findings": findings, "cross_device_conflicts": conflicts}
