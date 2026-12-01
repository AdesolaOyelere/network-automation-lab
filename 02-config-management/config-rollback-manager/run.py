#!/usr/bin/env python3
"""Preview or safely apply a rollback on a deterministic mock device."""

import argparse
import json
from pathlib import Path

from rollback_manager import rollback
from transport import MockConfigDevice

HERE = Path(__file__).parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", default="pre-change")
    parser.add_argument("--apply", action="store_true", help="apply to the in-memory mock and verify")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    result = rollback(MockConfigDevice(HERE / "mock_device.json"), args.snapshot, apply=args.apply)
    output = HERE / "results"
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if args.report:
        lines = ["# Config Rollback Results", "", f"- Device: **{result['hostname']}**",
                 f"- Snapshot: **{result['snapshot']}**", f"- Applied: **{result['applied']}**",
                 f"- Verified: **{result['verified']}**", f"- Added: **{result['added']}**",
                 f"- Removed: **{result['removed']}**", "", "```diff", *result["diff"], "```", ""]
        (output / "results.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"changes: +{result['added']} -{result['removed']}")
    print(f"applied: {result['applied']} verified: {result['verified']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
