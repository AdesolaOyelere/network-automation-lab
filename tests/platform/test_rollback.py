import json

import pytest

from netops.config.rollback import build_rollback_plan, execute_rollback
from netops.models import Device, ValidationError, Vendor
from netops.services import rollback_snapshots
from netops.store import Snapshot, SnapshotStore
from netops.transports import MockTransportFactory


def snapshot(identifier, hostname, config):
    return Snapshot(identifier, hostname, "now", "digest", config, "ios", "iosxe")


def test_plan_counts_changes_and_rejects_cross_device_target():
    plan = build_rollback_plan(snapshot(2, "r1", "hostname new\nline x\n"),
                               snapshot(1, "r1", "hostname old\n"))
    assert (plan.added, plan.removed, plan.changes_required) == (1, 2, True)
    with pytest.raises(ValidationError, match="same device"):
        build_rollback_plan(snapshot(2, "r1", "x"), snapshot(1, "r2", "x"))


def test_dry_run_persists_plan_without_applying(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    target = store.save("r1", "hostname old\n", vendor="ios", platform="iosxe")
    current = store.save("r1", "hostname new\n", vendor="ios", platform="iosxe")
    result = rollback_snapshots(store, current.id, target.id)
    assert not result["applied"]
    assert result["analysis_id"]
    assert store.list_analyses(snapshot_id=current.id)[0].kind == "rollback-plan"


def test_apply_checks_live_precondition_replaces_verifies_and_snapshots(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    target = store.save("r1", "hostname old\n", vendor="ios", platform="iosxe")
    current = store.save("r1", "hostname new\n", vendor="ios", platform="iosxe")
    device = Device("r1", __import__("ipaddress").ip_address("192.0.2.1"), Vendor.IOS, "iosxe")
    fixture = tmp_path / "fixture.json"
    fixture.write_text(json.dumps({"configs": {"r1": "hostname new\n"}}))
    result = execute_rollback(store, current, target, device, MockTransportFactory(fixture))
    assert result["applied"] and result["verified"]
    assert store.get(result["result_snapshot_id"]).config == "hostname old\n"


def test_stale_live_config_refuses_apply(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    target = store.save("r1", "hostname old\n", vendor="ios", platform="iosxe")
    current = store.save("r1", "hostname new\n", vendor="ios", platform="iosxe")
    device = Device("r1", __import__("ipaddress").ip_address("192.0.2.1"), Vendor.IOS, "iosxe")
    fixture = tmp_path / "fixture.json"
    fixture.write_text(json.dumps({"configs": {"r1": "hostname changed-again\n"}}))
    with pytest.raises(ValidationError, match="changed since"):
        execute_rollback(store, current, target, device, MockTransportFactory(fixture))


def test_failed_verification_never_creates_result_snapshot(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    target = store.save("r1", "hostname old\n", vendor="ios", platform="iosxe")
    current = store.save("r1", "hostname new\n", vendor="ios", platform="iosxe")
    device = Device("r1", __import__("ipaddress").ip_address("192.0.2.1"), Vendor.IOS, "iosxe")
    fixture = tmp_path / "fixture.json"
    fixture.write_text(json.dumps({"configs": {"r1": {"config": "hostname new\n",
                                                        "post_replace_config": "hostname wrong\n"}}}))
    result = execute_rollback(store, current, target, device, MockTransportFactory(fixture))
    assert result == {"applied": True, "verified": False, "result_snapshot_id": None}
    assert len(store.list()) == 2
