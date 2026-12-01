import json

from run import HERE
from vlan_checker import audit_vlans


def test_committed_inputs_match_committed_results():
    inventory = json.loads((HERE / "inventory.json").read_text())
    expected = json.loads((HERE / "expected_vlans.json").read_text())
    committed = json.loads((HERE / "results" / "results.json").read_text())
    assert audit_vlans(inventory, expected) == committed
