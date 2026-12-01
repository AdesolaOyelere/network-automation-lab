"""Static checks for common IOS-style configuration mistakes."""

from dataclasses import dataclass
from ipaddress import AddressValueError, IPv4Interface, NetmaskValueError


@dataclass
class InterfaceBlock:
    name: str
    line: int
    commands: list[tuple[int, str]]


def parse_interfaces(config: str) -> list[InterfaceBlock]:
    blocks: list[InterfaceBlock] = []
    current: InterfaceBlock | None = None
    for number, raw in enumerate(config.splitlines(), 1):
        line = raw.strip()
        if raw and not raw[0].isspace():
            current = (
                InterfaceBlock(line.removeprefix("interface "), number, [])
                if line.startswith("interface ")
                else None
            )
            if current:
                blocks.append(current)
        elif current and line and line != "!":
            current.commands.append((number, line))
    return blocks


def lint_config(config: str) -> dict:
    findings = []
    addresses: dict[str, tuple[str, int]] = {}
    lines = [line.strip() for line in config.splitlines()]
    for block in parse_interfaces(config):
        commands = [command for _, command in block.commands]
        if not any(command.startswith("description ") for command in commands):
            findings.append(_finding("missing-description", "warning", block.line, block.name,
                                     "interface has no description"))
        if "shutdown" not in commands and "no shutdown" not in commands:
            findings.append(_finding("implicit-state", "info", block.line, block.name,
                                     "interface relies on the platform default state"))
        for line_number, command in block.commands:
            if not command.startswith("ip address "):
                continue
            parts = command.split()
            try:
                interface = IPv4Interface(f"{parts[2]}/{parts[3]}")
            except (IndexError, AddressValueError, NetmaskValueError, ValueError):
                findings.append(_finding("invalid-ip", "error", line_number, block.name,
                                         "invalid IPv4 address or mask"))
                continue
            address = str(interface.ip)
            if address in addresses:
                other_name, other_line = addresses[address]
                findings.append(_finding("duplicate-ip", "error", line_number, block.name,
                                         f"address also used by {other_name} on line {other_line}"))
            else:
                addresses[address] = (block.name, line_number)
    for number, line in enumerate(lines, 1):
        if line == "ip http server":
            findings.append(_finding("insecure-http", "error", number, "global",
                                     "plaintext HTTP management is enabled"))
    severity_order = {"error": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda item: (severity_order[item["severity"]], item["line"], item["rule"]))
    summary = {severity: sum(item["severity"] == severity for item in findings)
               for severity in ("error", "warning", "info")}
    return {"passed": not summary["error"], "summary": summary, "findings": findings}


def _finding(rule: str, severity: str, line: int, context: str, message: str) -> dict:
    return {"rule": rule, "severity": severity, "line": line, "context": context, "message": message}
