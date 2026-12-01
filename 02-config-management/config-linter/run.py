#!/usr/bin/env python3
"""Lint a committed synthetic IOS-style configuration."""

import argparse
import json
from pathlib import Path

from config_linter import lint_config

HERE = Path(__file__).parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", nargs="?", type=Path, default=HERE / "sample_config.txt")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    result = lint_config(args.config.read_text())
    output = HERE / "results"
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    if args.report:
        lines = ["# Configuration Lint Results", "", f"- Passed: **{result['passed']}**", "",
                 "| Severity | Count |", "|---|---:|",
                 *(f"| {kind} | {count} |" for kind, count in result["summary"].items()), "",
                 *[f"- `{item['severity']}` line {item['line']} `{item['context']}`: {item['message']}"
                   for item in result["findings"]], ""]
        (output / "results.md").write_text("\n".join(lines))
    for kind, count in result["summary"].items():
        print(f"{kind}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
