"""Order-aware structural comparison for IOS-style extended ACLs."""

import re
from dataclasses import asdict, dataclass

RULE_RE = re.compile(r"^(\d+)\s+(permit|deny)\s+(\S+)\s+(.+?)\s+(.+?)(?:\s+eq\s+(\S+))?$")


@dataclass(frozen=True)
class Rule:
    sequence: int
    action: str
    protocol: str
    source: str
    destination: str
    port: str | None = None

    @property
    def fingerprint(self) -> tuple[str, ...]:
        return (self.action, self.protocol, self.source, self.destination, self.port or "")


def parse_acl(text: str) -> list[Rule]:
    rules: list[Rule] = []
    sequences: set[int] = set()
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("!"):
            continue
        match = RULE_RE.fullmatch(line)
        if not match:
            raise ValueError(f"line {number}: invalid ACL rule")
        sequence = int(match.group(1))
        if sequence in sequences:
            raise ValueError(f"line {number}: duplicate sequence {sequence}")
        sequences.add(sequence)
        rules.append(Rule(sequence, *match.groups()[1:]))
    return sorted(rules, key=lambda rule: rule.sequence)


def compare_acls(before_text: str, after_text: str) -> dict:
    before = parse_acl(before_text)
    after = parse_acl(after_text)
    before_seq = {rule.sequence: rule for rule in before}
    after_seq = {rule.sequence: rule for rule in after}
    modified = []
    matched_before: set[int] = set()
    matched_after: set[int] = set()
    for sequence in before_seq.keys() & after_seq.keys():
        old, new = before_seq[sequence], after_seq[sequence]
        if old.fingerprint == new.fingerprint:
            matched_before.add(sequence)
            matched_after.add(sequence)
        else:
            modified.append({"sequence": sequence, "before": asdict(old), "after": asdict(new)})
            matched_before.add(sequence)
            matched_after.add(sequence)
    remaining_before = [rule for rule in before if rule.sequence not in matched_before]
    remaining_after = [rule for rule in after if rule.sequence not in matched_after]
    moved = []
    for old in list(remaining_before):
        match = next((new for new in remaining_after if new.fingerprint == old.fingerprint), None)
        if match:
            moved.append({"from": old.sequence, "to": match.sequence, "rule": asdict(old)})
            remaining_before.remove(old)
            remaining_after.remove(match)
    result = {
        "in_sync": not (modified or moved or remaining_before or remaining_after),
        "summary": {"modified": len(modified), "moved": len(moved),
                    "removed": len(remaining_before), "added": len(remaining_after)},
        "modified": sorted(modified, key=lambda item: item["sequence"]),
        "moved": sorted(moved, key=lambda item: item["from"]),
        "removed": [asdict(rule) for rule in remaining_before],
        "added": [asdict(rule) for rule in remaining_after],
    }
    return result
