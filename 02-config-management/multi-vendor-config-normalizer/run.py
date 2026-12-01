#!/usr/bin/env python3
"""Normalize committed synthetic multi-vendor configurations."""

import argparse
import json
from pathlib import Path

from config_normalizer import normalize_inventory

HERE = Path(__file__).parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=HERE / "devices.json")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    result = normalize_inventory(json.loads(args.inventory.read_text()))
    output = HERE / "results"
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    if args.report:
        summary = result["summary"]
        lines = ["# Multi-Vendor Normalization Results", "",
                 f"- Devices: **{summary['devices']}**", f"- Interfaces: **{summary['interfaces']}**",
                 f"- IPv4 addresses: **{summary['addresses']}**", "",
                 "| Device | Vendor | Interfaces |", "|---|---|---:|",
                 *(f"| {device['hostname']} | {device['vendor']} | {len(device['interfaces'])} |"
                   for device in result["devices"]), ""]
        (output / "results.md").write_text("\n".join(lines))
    for key, value in result["summary"].items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
