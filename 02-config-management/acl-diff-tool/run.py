#!/usr/bin/env python3
"""Compare committed baseline and candidate ACL files."""

import argparse
import json
from pathlib import Path

from acl_diff import compare_acls

HERE = Path(__file__).parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, default=HERE / "baseline.acl")
    parser.add_argument("--after", type=Path, default=HERE / "candidate.acl")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    result = compare_acls(args.before.read_text(), args.after.read_text())
    output = HERE / "results"
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    if args.report:
        lines = ["# ACL Diff Results", "", f"- In sync: **{result['in_sync']}**", "",
                 "| Change | Count |", "|---|---:|",
                 *(f"| {kind} | {count} |" for kind, count in result["summary"].items()), ""]
        (output / "results.md").write_text("\n".join(lines))
    for kind, count in result["summary"].items():
        print(f"{kind}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
