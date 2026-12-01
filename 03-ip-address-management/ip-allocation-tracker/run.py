#!/usr/bin/env python3
"""Analyze committed synthetic subnet allocations."""

import argparse
import json
from pathlib import Path

from allocation_tracker import analyze_allocations

HERE = Path(__file__).parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "allocations.json")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    data = json.loads(args.input.read_text())
    result = analyze_allocations(data["parent"], data["allocations"])
    output = HERE / "results"
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    if args.report:
        summary = result["summary"]
        lines = ["# IP Allocation Results", "", f"- Parent: **{result['parent']}**",
                 f"- Allocations: **{result['allocations']}**",
                 f"- Overlap pairs: **{summary['overlap_pairs']}**",
                 f"- Free addresses: **{summary['free_addresses']}**", "", "## Free blocks", "",
                 *(f"- `{block}`" for block in result["free_blocks"]), ""]
        (output / "results.md").write_text("\n".join(lines))
    for key, value in result["summary"].items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
