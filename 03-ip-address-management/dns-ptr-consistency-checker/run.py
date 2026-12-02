#!/usr/bin/env python3
"""Audit committed synthetic forward and reverse DNS records."""

import argparse
import json
from pathlib import Path

from dns_checker import audit_dns

HERE = Path(__file__).parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "dns_records.json")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    result = audit_dns(data["subnet"], data["forward_records"], data["ptr_records"])
    output = HERE / "results"
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if args.report:
        lines = ["# DNS/PTR Consistency Results", "", f"- Subnet: **{result['subnet']}**",
                 f"- Consistent: **{result['consistent']}**", "", "| Finding | Count |", "|---|---:|",
                 *(f"| {kind} | {count} |" for kind, count in result["summary"].items()), ""]
        (output / "results.md").write_text("\n".join(lines), encoding="utf-8")
    for kind, count in result["summary"].items():
        print(f"{kind}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
