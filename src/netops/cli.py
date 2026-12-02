"""Command-line interface for the unified NetOps platform."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from netops import __version__
from netops.inventory import load_inventory
from netops.models import ValidationError
from netops.services import collect_configurations
from netops.store import SnapshotStore
from netops.transports import MockTransportFactory


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="netops", description="Unified network operations CLI")
    parser.add_argument("--version", action="version", version=f"netops {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    inventory = commands.add_parser("inventory", help="inventory operations")
    inventory_commands = inventory.add_subparsers(dest="inventory_command", required=True)
    validate = inventory_commands.add_parser("validate", help="validate a YAML or JSON inventory")
    validate.add_argument("path", type=Path)
    validate.add_argument("--json", action="store_true", dest="as_json")
    validate.set_defaults(handler=_inventory_validate)

    config = commands.add_parser("config", help="configuration operations")
    config_commands = config.add_subparsers(dest="config_command", required=True)
    collect = config_commands.add_parser("collect", help="collect and persist running configurations")
    collect.add_argument("--inventory", type=Path, required=True)
    collect.add_argument("--mock-fixture", type=Path, required=True,
                         help="offline fixture; real transports will be added as adapters")
    collect.add_argument("--database", type=Path, default=Path("netops.db"))
    collect.add_argument("--json", action="store_true", dest="as_json")
    collect.set_defaults(handler=_config_collect)

    snapshots = commands.add_parser("snapshots", help="snapshot operations")
    snapshot_commands = snapshots.add_subparsers(dest="snapshot_command", required=True)
    list_command = snapshot_commands.add_parser("list", help="list stored snapshots")
    list_command.add_argument("--database", type=Path, default=Path("netops.db"))
    list_command.add_argument("--device")
    list_command.add_argument("--json", action="store_true", dest="as_json")
    list_command.set_defaults(handler=_snapshots_list)
    show = snapshot_commands.add_parser("show", help="show one stored snapshot")
    show.add_argument("snapshot_id", type=int)
    show.add_argument("--database", type=Path, default=Path("netops.db"))
    show.add_argument("--json", action="store_true", dest="as_json")
    show.set_defaults(handler=_snapshots_show)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except ValidationError as exc:
        _error(str(exc), as_json=getattr(args, "as_json", False))
        return 2
    except OSError as exc:
        _error(str(exc), as_json=getattr(args, "as_json", False))
        return 1


def _inventory_validate(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.path)
    payload = {"valid": True, "devices": len(inventory.devices),
               "vendors": sorted({device.vendor.value for device in inventory.devices})}
    if args.as_json:
        _json(payload)
    else:
        print(f"valid inventory: {payload['devices']} devices")
        print(f"vendors: {', '.join(payload['vendors'])}")
    return 0


def _config_collect(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.inventory)
    factory = MockTransportFactory(args.mock_fixture)
    results = collect_configurations(inventory, factory, SnapshotStore(args.database))
    payload = {
        "succeeded": sum(result.success for result in results),
        "failed": sum(not result.success for result in results),
        "results": [result.to_dict() for result in results],
    }
    if args.as_json:
        _json(payload)
    else:
        for result in results:
            status = f"snapshot {result.snapshot_id}" if result.success else f"FAILED: {result.error}"
            print(f"{result.hostname}: {status}")
        print(f"collected: {payload['succeeded']} succeeded, {payload['failed']} failed")
    return 1 if payload["failed"] else 0


def _snapshots_list(args: argparse.Namespace) -> int:
    snapshots = SnapshotStore(args.database).list(hostname=args.device)
    payload = {"count": len(snapshots), "snapshots": [snapshot.to_dict() for snapshot in snapshots]}
    if args.as_json:
        _json(payload)
    elif snapshots:
        for snapshot in snapshots:
            print(f"{snapshot.id:>4}  {snapshot.hostname:<24} {snapshot.captured_at}  {snapshot.config_sha256[:12]}")
    else:
        print("no snapshots")
    return 0


def _snapshots_show(args: argparse.Namespace) -> int:
    snapshot = SnapshotStore(args.database).get(args.snapshot_id)
    if snapshot is None:
        _error(f"snapshot {args.snapshot_id} not found", as_json=args.as_json)
        return 1
    if args.as_json:
        _json(snapshot.to_dict(include_config=True))
    else:
        print(snapshot.config, end="" if snapshot.config.endswith("\n") else "\n")
    return 0


def _json(payload: dict) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def _error(message: str, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps({"error": message}), file=sys.stderr)
    else:
        print(f"error: {message}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
