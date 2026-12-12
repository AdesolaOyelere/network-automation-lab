"""Command-line interface for the unified NetOps platform."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections.abc import Sequence
from pathlib import Path

from netops import __version__
from netops.credentials import EnvironmentCredentialProvider, check_inventory_credentials
from netops.inventory import load_inventory
from netops.models import ValidationError, Vendor
from netops.report import write_report
from netops.services import (
    audit_fleet,
    collect_configurations,
    drift_snapshot,
    lint_snapshot,
    normalize_snapshot,
    remediation_snapshot,
    rollback_snapshots,
    verify_remediation_analysis,
)
from netops.store import SnapshotStore
from netops.transports import TransportCapability, default_transport_registry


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

    credentials = commands.add_parser("credentials", help="credential reference readiness")
    credential_commands = credentials.add_subparsers(dest="credential_command", required=True)
    credential_check = credential_commands.add_parser("check", help="check referenced environment credentials")
    credential_check.add_argument("--inventory", type=Path, required=True)
    credential_check.add_argument("--json", action="store_true", dest="as_json")
    credential_check.set_defaults(handler=_credentials_check)

    transports = commands.add_parser("transports", help="inspect approved transport adapters")
    transport_commands = transports.add_subparsers(dest="transport_command", required=True)
    transport_list = transport_commands.add_parser("list", help="list adapters and capabilities")
    transport_list.add_argument("--json", action="store_true", dest="as_json")
    transport_list.set_defaults(handler=_transports_list)

    config = commands.add_parser("config", help="configuration operations")
    config_commands = config.add_subparsers(dest="config_command", required=True)
    collect = config_commands.add_parser("collect", help="collect and persist running configurations")
    collect.add_argument("--inventory", type=Path, required=True)
    collect.add_argument("--transport", default="mock", help="registered adapter name (default: mock)")
    collect.add_argument("--fixture", "--mock-fixture", type=Path, dest="fixture", required=True,
                         help="fixture used by the offline mock adapter")
    collect.add_argument("--database", type=Path, default=Path("netops.db"))
    collect.add_argument("--max-workers", type=int, default=4)
    collect.add_argument("--json", action="store_true", dest="as_json")
    collect.set_defaults(handler=_config_collect)
    normalize = config_commands.add_parser("normalize", help="normalize a stored configuration snapshot")
    _add_analysis_arguments(normalize)
    normalize.set_defaults(handler=_config_normalize)
    lint = config_commands.add_parser("lint", help="lint a stored configuration snapshot")
    _add_analysis_arguments(lint)
    lint.set_defaults(handler=_config_lint)
    drift = config_commands.add_parser("drift", help="compare a snapshot with a golden configuration")
    _add_analysis_arguments(drift)
    drift.add_argument("--golden", type=Path, required=True)
    drift.set_defaults(handler=_config_drift)
    remediate = config_commands.add_parser("remediate", help="build an approval-oriented remediation plan")
    _add_analysis_arguments(remediate)
    remediate.add_argument("--golden", type=Path, required=True)
    remediate.set_defaults(handler=_config_remediate)
    verify_remediation = config_commands.add_parser(
        "verify-remediation", help="verify plan integrity and configuration preconditions"
    )
    verify_remediation.add_argument("--analysis", type=int, required=True)
    verify_remediation.add_argument("--running", type=Path, required=True)
    verify_remediation.add_argument("--golden", type=Path, required=True)
    verify_remediation.add_argument("--database", type=Path, default=Path("netops.db"))
    verify_remediation.add_argument("--json", action="store_true", dest="as_json")
    verify_remediation.set_defaults(handler=_config_verify_remediation)
    rollback = config_commands.add_parser("rollback", help="preview or apply a snapshot rollback")
    rollback.add_argument("--current-snapshot", type=int, required=True)
    rollback.add_argument("--target-snapshot", type=int, required=True)
    rollback.add_argument("--database", type=Path, default=Path("netops.db"))
    rollback.add_argument("--apply", action="store_true")
    rollback.add_argument("--inventory", type=Path)
    rollback.add_argument("--transport", default="mock", help="registered adapter name (default: mock)")
    rollback.add_argument("--fixture", "--mock-fixture", type=Path, dest="fixture")
    rollback.add_argument("--json", action="store_true", dest="as_json")
    rollback.set_defaults(handler=_config_rollback)
    audit = config_commands.add_parser("audit", help="lint and drift-check the latest fleet snapshots")
    audit.add_argument("--inventory", type=Path, required=True)
    audit.add_argument("--golden-dir", type=Path, required=True)
    audit.add_argument("--database", type=Path, default=Path("netops.db"))
    audit.add_argument("--max-workers", type=int, default=4)
    audit.add_argument("--json", action="store_true", dest="as_json")
    audit.set_defaults(handler=_config_audit)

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
    prune = snapshot_commands.add_parser("prune", help="preview or apply safe snapshot retention")
    prune.add_argument("--database", type=Path, default=Path("netops.db"))
    prune.add_argument("--keep-per-device", type=int, default=5)
    prune.add_argument("--older-than-days", type=int, default=90)
    prune.add_argument("--apply", action="store_true")
    prune.add_argument("--json", action="store_true", dest="as_json")
    prune.set_defaults(handler=_snapshots_prune)

    analyses = commands.add_parser("analyses", help="persisted analysis history")
    analysis_commands = analyses.add_subparsers(dest="analysis_command", required=True)
    analysis_list = analysis_commands.add_parser("list", help="list stored analyses")
    analysis_list.add_argument("--database", type=Path, default=Path("netops.db"))
    analysis_list.add_argument("--snapshot", type=int)
    analysis_list.add_argument("--json", action="store_true", dest="as_json")
    analysis_list.set_defaults(handler=_analyses_list)

    executions = commands.add_parser("executions", help="automation execution audit history")
    execution_commands = executions.add_subparsers(dest="execution_command", required=True)
    execution_list = execution_commands.add_parser("list", help="list execution audit records")
    execution_list.add_argument("--database", type=Path, default=Path("netops.db"))
    execution_list.add_argument("--json", action="store_true", dest="as_json")
    execution_list.set_defaults(handler=_executions_list)

    database = commands.add_parser("database", help="database integrity and backup operations")
    database_commands = database.add_subparsers(dest="database_command", required=True)
    database_check = database_commands.add_parser("check", help="check schema and SQLite integrity")
    database_check.add_argument("--database", type=Path, default=Path("netops.db"))
    database_check.add_argument("--json", action="store_true", dest="as_json")
    database_check.set_defaults(handler=_database_check)
    database_backup = database_commands.add_parser("backup", help="create a validated online backup")
    database_backup.add_argument("--database", type=Path, default=Path("netops.db"))
    database_backup.add_argument("--output", type=Path, required=True)
    database_backup.add_argument("--overwrite", action="store_true")
    database_backup.add_argument("--json", action="store_true", dest="as_json")
    database_backup.set_defaults(handler=_database_backup)

    report = commands.add_parser("report", help="build operational reports from persisted state")
    report_commands = report.add_subparsers(dest="report_command", required=True)
    report_build = report_commands.add_parser("build", help="write deterministic JSON and HTML reports")
    report_build.add_argument("--database", type=Path, default=Path("netops.db"))
    report_build.add_argument("--output-dir", type=Path, required=True)
    report_build.add_argument("--overwrite", action="store_true")
    report_build.add_argument("--json", action="store_true", dest="as_json")
    report_build.set_defaults(handler=_report_build)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except ValidationError as exc:
        _error(str(exc), as_json=getattr(args, "as_json", False))
        return 2
    except (OSError, sqlite3.Error) as exc:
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


def _credentials_check(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.inventory)
    result = check_inventory_credentials(inventory, EnvironmentCredentialProvider())
    if args.as_json:
        _json(result)
    else:
        for device in result["devices"]:
            status = "available" if device["available"] else "MISSING"
            reference = device["credential_ref"] or "not required"
            print(f"{device['hostname']}: {reference} ({status})")
    return 0 if result["ready"] else 1


def _transports_list(args: argparse.Namespace) -> int:
    adapters = default_transport_registry().describe()
    payload = {"count": len(adapters), "transports": adapters}
    if args.as_json:
        _json(payload)
    else:
        for adapter in adapters:
            capabilities = ", ".join(adapter["capabilities"])
            mode = "offline" if adapter["offline"] else "external"
            print(f"{adapter['name']}: {capabilities} ({mode})")
    return 0


def _config_collect(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.inventory)
    factory = default_transport_registry().create(
        args.transport, TransportCapability.COLLECT_CONFIG, fixture=args.fixture
    )
    store = SnapshotStore(args.database)
    execution = store.start_execution(
        "config-collect",
        {"devices": [device.hostname for device in inventory.devices], "max_workers": args.max_workers},
    )
    try:
        results = collect_configurations(inventory, factory, store, max_workers=args.max_workers)
    except Exception as exc:
        store.finish_execution(execution.id, "failed", {"error": str(exc)})
        raise
    payload = {
        "execution_id": execution.id,
        "succeeded": sum(result.success for result in results),
        "failed": sum(not result.success for result in results),
        "results": [result.to_dict() for result in results],
    }
    status = "succeeded" if not payload["failed"] else "partial" if payload["succeeded"] else "failed"
    store.finish_execution(execution.id, status, payload)
    if args.as_json:
        _json(payload)
    else:
        for result in results:
            status = f"snapshot {result.snapshot_id}" if result.success else f"FAILED: {result.error}"
            print(f"{result.hostname}: {status}")
        print(f"collected: {payload['succeeded']} succeeded, {payload['failed']} failed")
    return 1 if payload["failed"] else 0


def _config_normalize(args: argparse.Namespace) -> int:
    analysis = normalize_snapshot(SnapshotStore(args.database), args.snapshot, args.vendor)
    _print_analysis(analysis.to_dict(), as_json=args.as_json)
    return 0


def _config_lint(args: argparse.Namespace) -> int:
    analysis = lint_snapshot(SnapshotStore(args.database), args.snapshot, args.vendor)
    _print_analysis(analysis.to_dict(), as_json=args.as_json)
    return 0 if analysis.passed else 1


def _config_drift(args: argparse.Namespace) -> int:
    analysis = drift_snapshot(SnapshotStore(args.database), args.snapshot, args.golden, args.vendor)
    _print_analysis(analysis.to_dict(), as_json=args.as_json)
    return 0 if analysis.passed else 1


def _config_remediate(args: argparse.Namespace) -> int:
    analysis = remediation_snapshot(SnapshotStore(args.database), args.snapshot, args.golden, args.vendor)
    _print_analysis(analysis.to_dict(), as_json=args.as_json)
    return 0 if analysis.passed else 1


def _config_verify_remediation(args: argparse.Namespace) -> int:
    result = verify_remediation_analysis(
        SnapshotStore(args.database), args.analysis, args.running, args.golden
    )
    if args.as_json:
        _json(result)
    else:
        print(f"remediation plan: {'VALID' if result['valid'] else 'INVALID'}")
        for name, passed in result["checks"].items():
            print(f"  {name}: {'PASS' if passed else 'FAIL'}")
    return 0 if result["valid"] else 1


def _config_rollback(args: argparse.Namespace) -> int:
    inventory = None
    factory = None
    if args.apply:
        if args.inventory is None or args.fixture is None:
            raise ValidationError("--apply requires --inventory and --fixture")
        inventory = load_inventory(args.inventory)
        factory = default_transport_registry().create(
            args.transport, TransportCapability.REPLACE_CONFIG, fixture=args.fixture
        )
    store = SnapshotStore(args.database)
    execution = None
    if args.apply:
        execution = store.start_execution(
            "config-rollback",
            {"current_snapshot": args.current_snapshot, "target_snapshot": args.target_snapshot},
        )
    try:
        result = rollback_snapshots(store, args.current_snapshot, args.target_snapshot, apply=args.apply,
                                    inventory=inventory, factory=factory)
    except Exception as exc:
        if execution:
            store.finish_execution(execution.id, "failed", {"error": str(exc)})
        raise
    if execution:
        result["execution_id"] = execution.id
        status = "succeeded" if result["verified"] else "failed"
        store.finish_execution(execution.id, status, result)
    if args.as_json:
        _json(result)
    else:
        plan = result["plan"]
        print(f"rollback {plan['current_snapshot_id']} -> {plan['target_snapshot_id']} ({plan['hostname']})")
        print(f"changes: +{plan['added']} -{plan['removed']}")
        print(f"applied: {result['applied']} verified: {result['verified']}")
    return 0 if not result["applied"] or result["verified"] else 1


def _config_audit(args: argparse.Namespace) -> int:
    inventory = load_inventory(args.inventory)
    store = SnapshotStore(args.database)
    execution = store.start_execution(
        "config-audit",
        {"devices": [device.hostname for device in inventory.devices],
         "golden_directory": str(args.golden_dir), "max_workers": args.max_workers},
    )
    try:
        result = audit_fleet(store, inventory, args.golden_dir, max_workers=args.max_workers)
    except Exception as exc:
        store.finish_execution(execution.id, "failed", {"error": str(exc)})
        raise
    result["execution_id"] = execution.id
    errors = result["summary"]["errors"]
    status = "succeeded" if not errors else "partial" if errors < result["summary"]["total"] else "failed"
    store.finish_execution(execution.id, status, result)
    if args.as_json:
        _json(result)
    else:
        for device in result["devices"]:
            status_label = (
                "PASS" if device["passed"]
                else f"ERROR: {device['error']}" if device.get("error")
                else "FAIL"
            )
            print(f"{device['hostname']}: {status_label}")
        summary = result["summary"]
        print(
            f"fleet: {summary['compliant']} compliant, "
            f"{summary['noncompliant']} noncompliant, {summary['errors']} errors"
        )
    return 0 if result["passed"] else 1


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


def _snapshots_prune(args: argparse.Namespace) -> int:
    store = SnapshotStore(args.database)
    plan = store.plan_snapshot_retention(
        keep_per_device=args.keep_per_device,
        older_than_days=args.older_than_days,
    )
    result = {**plan, "applied": False, "deleted": 0}
    if args.apply:
        execution = store.start_execution("snapshot-retention", {"policy": plan["policy"]})
        try:
            result["deleted"] = store.apply_snapshot_retention(plan)
            result["applied"] = True
            result["execution_id"] = execution.id
            store.finish_execution(execution.id, "succeeded", result)
        except Exception as exc:
            store.finish_execution(execution.id, "failed", {"error": str(exc)})
            raise
    if args.as_json:
        _json(result)
    else:
        print(f"retention candidates: {result['summary']['candidates']}")
        print(f"applied: {result['applied']} deleted: {result['deleted']}")
    return 0


def _analyses_list(args: argparse.Namespace) -> int:
    analyses = SnapshotStore(args.database).list_analyses(snapshot_id=args.snapshot)
    payload = {"count": len(analyses), "analyses": [analysis.to_dict() for analysis in analyses]}
    if args.as_json:
        _json(payload)
    elif analyses:
        for analysis in analyses:
            status = "PASS" if analysis.passed else "FAIL"
            print(
                f"{analysis.id:>4}  snapshot {analysis.snapshot_id:<6} "
                f"{analysis.kind:<10} {status}  {analysis.created_at}"
            )
    else:
        print("no analyses")
    return 0


def _executions_list(args: argparse.Namespace) -> int:
    executions = SnapshotStore(args.database).list_executions()
    payload = {"count": len(executions), "executions": [execution.to_dict() for execution in executions]}
    if args.as_json:
        _json(payload)
    elif executions:
        for execution in executions:
            print(f"{execution.id:>4}  {execution.operation:<20} {execution.status:<9} {execution.started_at}")
    else:
        print("no executions")
    return 0


def _database_check(args: argparse.Namespace) -> int:
    result = SnapshotStore(args.database).check_integrity()
    if args.as_json:
        _json(result)
    else:
        print(f"database healthy: {result['healthy']}")
        print(f"schema: {result['schema_version']}/{result['latest_schema_version']}")
        print(f"quick check: {result['quick_check']}")
        print(f"foreign-key violations: {len(result['foreign_key_violations'])}")
    return 0 if result["healthy"] else 1


def _database_backup(args: argparse.Namespace) -> int:
    result = SnapshotStore(args.database).backup(args.output, overwrite=args.overwrite)
    if args.as_json:
        _json(result)
    else:
        print(f"backup: {result['destination']} ({result['bytes']} bytes, integrity {result['integrity']})")
    return 0


def _report_build(args: argparse.Namespace) -> int:
    result = write_report(SnapshotStore(args.database), args.output_dir, overwrite=args.overwrite)
    if args.as_json:
        _json(result)
    else:
        print(f"JSON report: {result['json']}")
        print(f"HTML report: {result['html']}")
    return 0


def _add_analysis_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--snapshot", type=int, required=True)
    parser.add_argument("--database", type=Path, default=Path("netops.db"))
    parser.add_argument("--vendor", choices=[vendor.value for vendor in Vendor],
                        help="override vendor metadata for snapshots created before schema v2")
    parser.add_argument("--json", action="store_true", dest="as_json")


def _print_analysis(payload: dict, *, as_json: bool) -> None:
    if as_json:
        _json(payload)
        return
    result = payload["result"]
    status = "PASS" if payload["passed"] else "FAIL"
    print(f"analysis {payload['id']}: {payload['kind']} {status}")
    for key, value in result["summary"].items():
        print(f"  {key}: {value}")
    for finding in result["findings"]:
        location = f" line {finding['line']}" if finding["line"] else ""
        print(f"  [{finding['severity']}] {finding['rule']} {finding['context']}{location}: {finding['message']}")


def _json(payload: dict) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def _error(message: str, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps({"error": message}), file=sys.stderr)
    else:
        print(f"error: {message}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
