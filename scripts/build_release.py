#!/usr/bin/env python3
"""Verify built archives and write a release manifest plus SHA256SUMS."""

import argparse
import json
from pathlib import Path

from netops.release import build_release_manifest, write_release_files

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    parser.add_argument("--project", type=Path, default=ROOT / "pyproject.toml")
    parser.add_argument("--tag", help="require an exact v<project-version> tag")
    args = parser.parse_args()
    manifest = build_release_manifest(args.dist, args.project, tag=args.tag)
    manifest_path, checksums_path = write_release_files(manifest, args.dist)
    print(json.dumps({"manifest": str(manifest_path), "checksums": str(checksums_path),
                      "version": manifest["version"], "artifacts": len(manifest["artifacts"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
