"""Vendor-neutral lint rules evaluated against normalized configuration."""

from collections import defaultdict
from ipaddress import ip_interface

from netops.config.normalize import normalize_config
from netops.models import AnalysisResult, Finding, Severity, Vendor


def lint_config(vendor: str | Vendor, config: str) -> AnalysisResult:
    normalized = normalize_config(vendor, config)
    findings = []
    addresses: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for interface in normalized["interfaces"]:
        if not interface["description"]:
            findings.append(Finding("interface-description", Severity.WARNING,
                                    "interface has no description", interface["name"],
                                    interface["source_line"]))
        for item in interface["ipv4"]:
            address = str(ip_interface(item["address"]).ip)
            addresses[address].append((interface["name"], item["source_line"]))
    for address, uses in addresses.items():
        if len(uses) < 2:
            continue
        for interface, line in uses:
            findings.append(Finding("duplicate-ip", Severity.ERROR,
                                    f"IPv4 address {address} is assigned to multiple interfaces",
                                    interface, line,
                                    {"address": address, "interfaces": sorted(item[0] for item in uses)}))
    selected = vendor.value if isinstance(vendor, Vendor) else vendor.lower()
    if selected in {Vendor.IOS.value, Vendor.EOS.value}:
        for number, raw in enumerate(config.splitlines(), 1):
            if raw.strip() == "ip http server":
                findings.append(Finding("insecure-http", Severity.ERROR,
                                        "plaintext HTTP management is enabled", line=number))
    severity_order = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}
    findings.sort(key=lambda finding: (severity_order[finding.severity], finding.line or 0,
                                       finding.context, finding.rule))
    summary = {severity.value: sum(item.severity == severity for item in findings) for severity in Severity}
    return AnalysisResult("lint", not findings, summary, tuple(findings),
                          {"normalized": normalized})
