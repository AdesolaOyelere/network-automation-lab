#!/usr/bin/env python3
"""Audit synthetic switch VLAN definitions against the expected catalog."""

import argparse
import json
from pathlib import Path

from vlan_checker import audit_vlans

HERE = Path(__file__).parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=HERE / "inventory.json")
    parser.add_argument("--expected", type=Path, default=HERE / "expected_vlans.json")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    result = audit_vlans(json.loads(args.inventory.read_text()), json.loads(args.expected.read_text()))
    output = HERE / "results"
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    if args.report:
        lines = ["# VLAN Consistency Results", "", f"- Devices checked: **{result['devices_checked']}**",
                 f"- Consistent: **{result['consistent']}**", "", "| Finding | Count |", "|---|---:|",
                 *(f"| {kind} | {count} |" for kind, count in result["summary"].items()), ""]
        (output / "results.md").write_text("\n".join(lines))
    for kind, count in result["summary"].items():
        print(f"{kind}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
