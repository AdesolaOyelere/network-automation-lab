"""Application services coordinating domain, transport, and persistence layers."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from netops.config import compare_configs, lint_config, normalize_config
from netops.config.rollback import build_rollback_plan, execute_rollback
from netops.models import AnalysisResult, CollectionResult, Inventory, ValidationError, Vendor
from netops.store import Snapshot, SnapshotStore, StoredAnalysis
from netops.transports.base import TransportError, TransportFactory


def collect_configurations(
    inventory: Inventory,
    factory: TransportFactory,
    store: SnapshotStore,
    *,
    max_workers: int = 4,
) -> list[CollectionResult]:
    if not 1 <= max_workers <= 64:
        raise ValidationError("max_workers must be between 1 and 64")

    def collect_one(device):
        try:
            config = factory.create(device).get_running_config()
            snapshot = store.save(device.hostname, config, vendor=device.vendor.value, platform=device.platform)
            return CollectionResult(device.hostname, True, snapshot.id, snapshot.config_sha256)
        except (TransportError, OSError, ValueError) as exc:
            return CollectionResult(device.hostname, False, error=str(exc))

    with ThreadPoolExecutor(max_workers=min(max_workers, len(inventory.devices))) as executor:
        return list(executor.map(collect_one, inventory.devices))


def normalize_snapshot(store: SnapshotStore, snapshot_id: int, vendor: str | None = None) -> StoredAnalysis:
    snapshot, selected = _snapshot_and_vendor(store, snapshot_id, vendor)
    normalized = normalize_config(selected, snapshot.config)
    summary = {
        "interfaces": len(normalized["interfaces"]),
        "ipv4_addresses": sum(len(interface["ipv4"]) for interface in normalized["interfaces"]),
    }
    result = AnalysisResult("normalize", True, summary, data={"normalized": normalized})
    return _save_analysis(store, snapshot, result)


def lint_snapshot(store: SnapshotStore, snapshot_id: int, vendor: str | None = None) -> StoredAnalysis:
    snapshot, selected = _snapshot_and_vendor(store, snapshot_id, vendor)
    return _save_analysis(store, snapshot, lint_config(selected, snapshot.config))


def drift_snapshot(
    store: SnapshotStore,
    snapshot_id: int,
    golden_path: str | Path,
    vendor: str | None = None,
) -> StoredAnalysis:
    snapshot, selected = _snapshot_and_vendor(store, snapshot_id, vendor)
    try:
        golden = Path(golden_path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ValidationError(f"cannot read golden configuration: {exc}") from exc
    return _save_analysis(store, snapshot, compare_configs(selected, golden, snapshot.config))


def rollback_snapshots(
    store: SnapshotStore,
    current_snapshot_id: int,
    target_snapshot_id: int,
    *,
    apply: bool = False,
    inventory: Inventory | None = None,
    factory: TransportFactory | None = None,
) -> dict:
    current = store.get(current_snapshot_id)
    target = store.get(target_snapshot_id)
    if current is None:
        raise ValidationError(f"snapshot {current_snapshot_id} not found")
    if target is None:
        raise ValidationError(f"snapshot {target_snapshot_id} not found")
    plan = build_rollback_plan(current, target)
    payload = {"plan": plan.to_dict(), "applied": False, "verified": False, "result_snapshot_id": None}
    analysis = AnalysisResult("rollback-plan", True, {"added": plan.added, "removed": plan.removed},
                              data={"plan": plan.to_dict()})
    stored = _save_analysis(store, current, analysis)
    payload["analysis_id"] = stored.id
    if not apply or not plan.changes_required:
        return payload
    if inventory is None or factory is None:
        raise ValidationError("--apply requires inventory and a transport fixture")
    device = next((item for item in inventory.devices if item.hostname == current.hostname), None)
    if device is None:
        raise ValidationError(f"device {current.hostname} is not present in inventory")
    payload.update(execute_rollback(store, current, target, device, factory))
    return payload


def _snapshot_and_vendor(store: SnapshotStore, snapshot_id: int, vendor: str | None) -> tuple[Snapshot, Vendor]:
    snapshot = store.get(snapshot_id)
    if snapshot is None:
        raise ValidationError(f"snapshot {snapshot_id} not found")
    value = vendor or snapshot.vendor
    if not value:
        raise ValidationError("snapshot has no vendor metadata; provide --vendor")
    try:
        selected = Vendor(value.lower())
    except ValueError as exc:
        raise ValidationError(f"unsupported vendor: {value}") from exc
    return snapshot, selected


def _save_analysis(store: SnapshotStore, snapshot: Snapshot, result: AnalysisResult) -> StoredAnalysis:
    return store.save_analysis(snapshot.id, result.kind, result.passed, result.to_dict())
