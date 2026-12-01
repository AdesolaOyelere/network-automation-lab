import pytest
from vlan_checker import audit_vlans


def test_reports_missing_mismatched_and_unexpected_vlans():
    inventory = {"devices": [{"hostname": "sw1", "vlans": [
        {"id": 10, "name": "WRONG"}, {"id": 99, "name": "EXTRA"}]}]}
    result = audit_vlans(inventory, [{"id": 10, "name": "USERS"}, {"id": 20, "name": "VOICE"}])
    assert result["summary"] == {"missing": 1, "name_mismatch": 1, "unexpected": 1}


def test_detects_cross_device_name_conflict():
    inventory = {"devices": [
        {"hostname": "sw1", "vlans": [{"id": 10, "name": "USERS"}]},
        {"hostname": "sw2", "vlans": [{"id": 10, "name": "CLIENTS"}]},
    ]}
    result = audit_vlans(inventory, [{"id": 10, "name": "USERS"}])
    assert result["cross_device_conflicts"][0]["vlan_id"] == 10


def test_consistent_inventory_passes():
    inventory = {"devices": [{"hostname": "sw1", "vlans": [{"id": 10, "name": "USERS"}]}]}
    assert audit_vlans(inventory, [{"id": 10, "name": "USERS"}])["consistent"]


def test_duplicate_expected_vlan_is_rejected():
    with pytest.raises(ValueError, match="unique"):
        audit_vlans({"devices": []}, [{"id": 10, "name": "A"}, {"id": 10, "name": "B"}])


def test_duplicate_device_vlan_is_rejected():
    inventory = {"devices": [{"hostname": "sw1", "vlans": [
        {"id": 10, "name": "A"}, {"id": 10, "name": "B"}]}]}
    with pytest.raises(ValueError, match="duplicate VLAN"):
        audit_vlans(inventory, [])
