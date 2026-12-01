#!/usr/bin/env python3
"""Build a VLSM plan around committed reserved blocks."""

import argparse
import json
from pathlib import Path

from vlsm_planner import plan_vlsm

HERE = Path(__file__).parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "plan.json")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    data = json.loads(args.input.read_text())
    result = plan_vlsm(data["parent"], data["requirements"], data["reserved"])
    output = HERE / "results"
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    if args.report:
        lines = ["# VLSM Plan", "", f"- Parent: **{result['parent']}**",
                 f"- Requirements: **{result['summary']['requirements']}**", "",
                 "| Name | Requested | Allocation | Usable |", "|---|---:|---|---:|",
                 *(f"| {item['name']} | {item['requested_hosts']} | {item['cidr']} | {item['usable_hosts']} |"
                   for item in result["allocations"]), ""]
        (output / "results.md").write_text("\n".join(lines))
    for item in result["allocations"]:
        print(f"{item['name']}: {item['cidr']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
