import json

from netops.models import Inventory
from netops.services import collect_configurations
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
