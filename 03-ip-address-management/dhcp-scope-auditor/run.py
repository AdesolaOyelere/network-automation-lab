#!/usr/bin/env python3
"""Audit committed synthetic DHCP scopes."""

import argparse
import json
from pathlib import Path

from dhcp_auditor import audit_scopes

HERE = Path(__file__).parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "scopes.json")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    data = json.loads(args.input.read_text())
    result = audit_scopes(data["scopes"], data["exhaustion_threshold"])
    output = HERE / "results"
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    if args.report:
        lines = ["# DHCP Scope Audit", "", f"- Healthy: **{result['healthy']}**",
                 f"- Threshold: **{result['threshold_percent']}%**", "", "| Finding | Count |", "|---|---:|",
                 *(f"| {kind} | {count} |" for kind, count in result["summary"].items()), ""]
        (output / "results.md").write_text("\n".join(lines))
    for kind, count in result["summary"].items():
        print(f"{kind}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
