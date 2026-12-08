import json
import threading
import time

import pytest

from netops.models import Inventory, ValidationError
from netops.services import audit_fleet, collect_configurations, drift_snapshot, lint_snapshot, normalize_snapshot
from netops.store import SnapshotStore
from netops.transports import MockTransportFactory


def test_collection_isolates_device_failure_and_persists_success(tmp_path):
    inventory = Inventory.from_dict({"devices": [
        {"hostname": "r1", "address": "192.0.2.1", "vendor": "ios", "platform": "iosxe"},
        {"hostname": "r2", "address": "192.0.2.2", "vendor": "eos", "platform": "veos"},
    ]})
    fixture = tmp_path / "mock.json"
    fixture.write_text(json.dumps({"configs": {"r1": "hostname r1\n", "r2": {"error": "timeout"}}}))
    store = SnapshotStore(tmp_path / "netops.db")
    results = collect_configurations(inventory, MockTransportFactory(fixture), store)
    assert [result.success for result in results] == [True, False]
    assert results[1].error == "timeout"
    assert [snapshot.hostname for snapshot in store.list()] == ["r1"]


def test_snapshot_analysis_services_persist_results(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    snapshot = store.save("r1", "hostname r1\ninterface Gi0/1\n no shutdown\n",
                          vendor="ios", platform="iosxe")
    golden = tmp_path / "golden.cfg"
    golden.write_text("hostname r1\ninterface Gi0/1\n description LAN\n no shutdown\n")
    normalized = normalize_snapshot(store, snapshot.id)
    linted = lint_snapshot(store, snapshot.id)
    drifted = drift_snapshot(store, snapshot.id, golden)
    assert normalized.passed
    assert not linted.passed
    assert not drifted.passed
    assert [item.kind for item in store.list_analyses(snapshot_id=snapshot.id)] == [
        "drift", "lint", "normalize"
    ]


def test_collection_is_bounded_concurrent_and_preserves_inventory_order(tmp_path):
    devices = [
        {"hostname": f"r{index}", "address": f"192.0.2.{index}", "vendor": "ios", "platform": "iosxe"}
        for index in range(1, 7)
    ]
    inventory = Inventory.from_dict({"devices": devices})
    lock = threading.Lock()
    active = 0
    peak = 0

    class SlowTransport:
        def __init__(self, device):
            self.device = device

        def get_running_config(self):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            time.sleep(0.02)
            with lock:
                active -= 1
            return f"hostname {self.device.hostname}\n"

    class SlowFactory:
        def create(self, device):
            return SlowTransport(device)

    results = collect_configurations(
        inventory,
        SlowFactory(),
        SnapshotStore(tmp_path / "netops.db"),
        max_workers=3,
    )
    assert 1 < peak <= 3
    assert [result.hostname for result in results] == [f"r{index}" for index in range(1, 7)]


def test_collection_rejects_unsafe_worker_bounds(tmp_path):
    inventory = Inventory.from_dict({"devices": [
        {"hostname": "r1", "address": "192.0.2.1", "vendor": "ios", "platform": "iosxe"}
    ]})
    with pytest.raises(ValidationError, match="between 1 and 64"):
        collect_configurations(inventory, object(), SnapshotStore(tmp_path / "netops.db"), max_workers=0)


def test_fleet_audit_uses_latest_snapshots_and_preserves_device_order(tmp_path):
    inventory = Inventory.from_dict({"devices": [
        {"hostname": "r1", "address": "192.0.2.1", "vendor": "ios", "platform": "iosxe"},
        {"hostname": "r2", "address": "192.0.2.2", "vendor": "eos", "platform": "veos"},
    ]})
    store = SnapshotStore(tmp_path / "netops.db")
    store.save("r1", "hostname stale\n", captured_at="2026-01-01T00:00:00+00:00", vendor="ios")
    latest = store.save("r1", "hostname r1\n", captured_at="2026-01-02T00:00:00+00:00", vendor="ios")
    store.save("r2", "hostname r2\ninterface Ethernet1\n no shutdown\n", vendor="eos")
    golden = tmp_path / "golden"
    golden.mkdir()
    (golden / "r1.cfg").write_text("hostname r1\n")
    (golden / "r2.cfg").write_text("hostname r2\ninterface Ethernet1\n no shutdown\n")
    result = audit_fleet(store, inventory, golden, max_workers=2)
    assert [item["hostname"] for item in result["devices"]] == ["r1", "r2"]
    assert result["devices"][0]["snapshot_id"] == latest.id
    assert result["summary"] == {"total": 2, "compliant": 1, "noncompliant": 1, "errors": 0}
    assert not result["passed"]  # r2 has no interface description


def test_fleet_audit_reports_missing_snapshot_and_golden_as_errors(tmp_path):
    inventory = Inventory.from_dict({"devices": [
        {"hostname": "r1", "address": "192.0.2.1", "vendor": "ios", "platform": "iosxe"},
        {"hostname": "r2", "address": "192.0.2.2", "vendor": "ios", "platform": "iosxe"},
    ]})
    store = SnapshotStore(tmp_path / "netops.db")
    store.save("r1", "hostname r1\n", vendor="ios")
    golden = tmp_path / "golden"
    golden.mkdir()
    result = audit_fleet(store, inventory, golden)
    assert result["summary"] == {"total": 2, "compliant": 0, "noncompliant": 0, "errors": 2}
