#!/usr/bin/env python3
"""Normalize a committed IPAM dataset into CSV, JSON, and YAML."""

import argparse
import json
from pathlib import Path

from ipam_formats import dump_records, load_records

HERE = Path(__file__).parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "records.csv")
    parser.add_argument("--format", choices=("csv", "json", "yaml"), default="csv")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    records = load_records(args.input.read_text(), args.format)
    output = HERE / "results"
    output.mkdir(exist_ok=True)
    for format_name in ("csv", "json", "yaml"):
        (output / f"normalized.{format_name}").write_text(dump_records(records, format_name))
    summary = {"records": len(records),
               "ipv4": sum(":" not in item["prefix"] for item in records),
               "ipv6": sum(":" in item["prefix"] for item in records),
               "statuses": {status: sum(item["status"] == status for item in records)
                            for status in ("allocated", "available", "reserved")}}
    (output / "results.json").write_text(json.dumps(summary, indent=2) + "\n")
    if args.report:
        lines = ["# IPAM Import/Export Results", "", f"- Records: **{summary['records']}**",
                 f"- IPv4: **{summary['ipv4']}**", f"- IPv6: **{summary['ipv6']}**", "",
                 "Outputs: `normalized.csv`, `normalized.json`, and `normalized.yaml`.", ""]
        (output / "results.md").write_text("\n".join(lines))
    print(f"normalized records: {summary['records']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
