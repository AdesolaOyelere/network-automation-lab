"""Context-aware configuration drift detection for IOS, EOS, and Junos."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from netops.models import AnalysisResult, Finding, Severity, ValidationError, Vendor

VOLATILE_PREFIXES = ("! Last configuration change", "Building configuration", "Current configuration")
SECTION_PREFIXES = ("interface ", "router ", "line ", "ip access-list ", "route-map ")
ORDERED_CONTEXT_PREFIXES = ("ip access-list ", "route-map ")


@dataclass(frozen=True)
class Statement:
    context: str
    command: str
    key: str


def explain_change(context: str, *commands: str) -> dict[str, str]:
    """Classify a drift item by operational domain and remediation risk."""
    text = " ".join((context, *commands)).lower()
    if context.startswith(("ip access-list ", "route-map ")) or "access-list" in text:
        return {
            "category": "traffic-policy",
            "impact": "Packet filtering or policy evaluation may change.",
            "rationale": "Policy statements are order-sensitive and can alter which traffic is permitted.",
            "risk": "critical",
        }
    if any(token in text for token in ("shutdown", "disable", " enable")):
        return {
            "category": "availability",
            "impact": "An interface may become reachable or unreachable.",
            "rationale": "Administrative state directly controls traffic forwarding.",
            "risk": "critical",
        }
    if context.startswith("router ") or any(token in text for token in (" router-id", " route ", "bgp", "ospf")):
        return {
            "category": "routing",
            "impact": "Control-plane behavior or path selection may differ.",
            "rationale": "Routing changes can propagate beyond this device.",
            "risk": "high",
        }
    if context.startswith("interface "):
        return {
            "category": "interface",
            "impact": "Interface behavior or operator context may differ.",
            "rationale": "The statement belongs to a specific network interface.",
            "risk": "medium",
        }
    if any(token in text for token in ("ntp ", "logging ", "snmp", "aaa ", "tacacs", "radius")):
        return {
            "category": "management-plane",
            "impact": "Monitoring, time, or administrative access may differ.",
            "rationale": "The statement supports management-plane operation and auditability.",
            "risk": "medium",
        }
    if "hostname" in text:
        return {
            "category": "identity",
            "impact": "Device identity may be inconsistent across operational systems.",
            "rationale": "Stable device identity is required for inventory and audit correlation.",
            "risk": "low",
        }
    return {
        "category": "configuration",
        "impact": "Runtime behavior may differ from the approved baseline.",
        "rationale": "The running and golden configurations do not agree.",
        "risk": "medium",
    }


def _details(context: str, **values) -> dict:
    commands = tuple(str(value) for value in values.values() if isinstance(value, str))
    return {**values, "explanation": explain_change(context, *commands)}


def compare_configs(vendor: str | Vendor, golden: str, running: str) -> AnalysisResult:
    selected = vendor.value if isinstance(vendor, Vendor) else vendor.lower()
    if selected not in {item.value for item in Vendor}:
        raise ValidationError(f"unsupported vendor: {vendor}")
    expected = _statements(selected, golden)
    actual = _statements(selected, running)
    findings = _ordered_context_findings(expected, actual)
    expected = [item for item in expected if not item.context.startswith(ORDERED_CONTEXT_PREFIXES)]
    actual = [item for item in actual if not item.context.startswith(ORDERED_CONTEXT_PREFIXES)]
    expected_by_key = {(item.context, item.key): item for item in expected}
    actual_by_key = {(item.context, item.key): item for item in actual}
    for identity in sorted(expected_by_key.keys() & actual_by_key.keys()):
        before, after = expected_by_key[identity], actual_by_key[identity]
        if before.command != after.command:
            findings.append(Finding("config-changed", Severity.ERROR,
                                    "configuration value differs from golden baseline", before.context,
                                    details=_details(before.context, expected=before.command, actual=after.command)))
    for identity in sorted(expected_by_key.keys() - actual_by_key.keys()):
        item = expected_by_key[identity]
        findings.append(Finding("config-missing", Severity.ERROR,
                                "golden configuration statement is missing", item.context,
                                details=_details(item.context, command=item.command)))
    for identity in sorted(actual_by_key.keys() - expected_by_key.keys()):
        item = actual_by_key[identity]
        findings.append(Finding("config-unexpected", Severity.WARNING,
                                "running configuration contains an unexpected statement", item.context,
                                details=_details(item.context, command=item.command)))
    summary = {rule: sum(item.rule == rule for item in findings)
               for rule in ("config-changed", "config-missing", "config-unexpected", "config-order-changed")}
    return AnalysisResult("drift", not findings, summary, tuple(findings))


def _ordered_context_findings(expected: list[Statement], actual: list[Statement]) -> list[Finding]:
    expected_by_context: dict[str, list[str]] = defaultdict(list)
    actual_by_context: dict[str, list[str]] = defaultdict(list)
    for statement in expected:
        if statement.context.startswith(ORDERED_CONTEXT_PREFIXES):
            expected_by_context[statement.context].append(statement.command)
    for statement in actual:
        if statement.context.startswith(ORDERED_CONTEXT_PREFIXES):
            actual_by_context[statement.context].append(statement.command)
    findings = []
    for context in sorted(expected_by_context.keys() | actual_by_context.keys()):
        before, after = expected_by_context[context], actual_by_context[context]
        if before == after:
            continue
        if Counter(before) == Counter(after):
            findings.append(Finding("config-order-changed", Severity.ERROR,
                                    "order-sensitive configuration statements were reordered", context,
                                    details={"expected": before, "actual": after,
                                             "explanation": explain_change(context, *before, *after)}))
            continue
        for command, count in (Counter(before) - Counter(after)).items():
            for _ in range(count):
                findings.append(Finding("config-missing", Severity.ERROR,
                                        "golden configuration statement is missing", context,
                                        details=_details(context, command=command)))
        for command, count in (Counter(after) - Counter(before)).items():
            for _ in range(count):
                findings.append(Finding("config-unexpected", Severity.WARNING,
                                        "running configuration contains an unexpected statement", context,
                                        details=_details(context, command=command)))
    return findings


def _statements(vendor: str, config: str) -> list[Statement]:
    if vendor == Vendor.JUNOS.value:
        commands = sorted({" ".join(line.split()) for line in config.splitlines()
                           if line.strip().startswith("set ")})
        return [Statement(_junos_context(command), command, _junos_key(command)) for command in commands]
    statements = []
    context = "global"
    seen = set()
    for raw in config.splitlines():
        stripped = raw.strip()
        if not stripped or stripped == "!" or stripped.startswith(VOLATILE_PREFIXES):
            continue
        indented = raw[:1].isspace()
        if not indented:
            context = stripped if stripped.startswith(SECTION_PREFIXES) else "global"
        statement_context = context if indented else "global"
        statement = Statement(statement_context, stripped, _ios_key(statement_context, stripped))
        identity = (statement.context, statement.command)
        if identity not in seen:
            statements.append(statement)
            seen.add(identity)
    return statements


def _ios_key(context: str, command: str) -> str:
    words = command.split()
    if context.startswith("interface "):
        if words[:1] == ["description"]:
            return "description"
        if command in {"shutdown", "no shutdown"}:
            return "admin-state"
    if words[:1] == ["hostname"]:
        return "hostname"
    if words[:1] == ["router-id"]:
        return "router-id"
    return command


def _junos_context(command: str) -> str:
    words = command.split()
    return f"interface {words[2]}" if words[:2] == ["set", "interfaces"] and len(words) > 2 else "global"


def _junos_key(command: str) -> str:
    words = command.split()
    if words[:3] == ["set", "system", "host-name"]:
        return "hostname"
    if len(words) > 3 and words[:2] == ["set", "interfaces"]:
        if words[3:4] == ["description"]:
            return f"interface {words[2]} description"
        if words[3:] in (["disable"], ["enable"]):
            return f"interface {words[2]} admin-state"
    return command
