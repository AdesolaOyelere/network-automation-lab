from ipaddress import ip_network

import pytest
from vlsm_planner import plan_vlsm, required_prefix


def test_required_prefix_includes_network_and_broadcast():
    assert required_prefix(62) == 26
    assert required_prefix(63) == 25
    assert required_prefix(2) == 30


def test_largest_first_allocations_do_not_overlap():
    result = plan_vlsm("10.0.0.0/24", [{"name": "small", "hosts": 10}, {"name": "large", "hosts": 100}])
    networks = [ip_network(item["cidr"]) for item in result["allocations"]]
    assert [item["name"] for item in result["allocations"]] == ["large", "small"]
    assert not networks[0].overlaps(networks[1])


def test_reserved_blocks_are_never_allocated():
    result = plan_vlsm("10.0.0.0/24", [{"name": "lan", "hosts": 60}], ["10.0.0.0/26"])
    assert result["allocations"][0]["cidr"] == "10.0.0.64/26"


def test_insufficient_space_fails_with_requirement_name():
    with pytest.raises(ValueError, match="large"):
        plan_vlsm("10.0.0.0/30", [{"name": "large", "hosts": 10}])


def test_duplicate_names_and_nonpositive_hosts_fail():
    with pytest.raises(ValueError, match="unique"):
        plan_vlsm("10.0.0.0/24", [{"name": "x", "hosts": 2}, {"name": "x", "hosts": 2}])
    with pytest.raises(ValueError, match="positive"):
        required_prefix(0)


def test_overlapping_reservations_fail():
    with pytest.raises(ValueError, match="must not overlap"):
        plan_vlsm("10.0.0.0/24", [], ["10.0.0.0/25", "10.0.0.64/26"])
