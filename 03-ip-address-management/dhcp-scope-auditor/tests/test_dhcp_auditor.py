import pytest
from dhcp_auditor import audit_scopes


def scope(name, start, end, exclusions=None, leases=None):
    return {"name": name, "network": "10.0.0.0/24", "pool_start": start, "pool_end": end,
            "exclusions": exclusions or [], "active_leases": leases or []}


def test_detects_pool_overlap():
    result = audit_scopes([scope("a", "10.0.0.10", "10.0.0.20"),
                           scope("b", "10.0.0.20", "10.0.0.30")])
    assert result["summary"]["pool_overlap"] == 1


def test_capacity_excludes_reserved_addresses_and_flags_risk():
    item = scope("a", "10.0.0.10", "10.0.0.14", ["10.0.0.10"],
                 ["10.0.0.11", "10.0.0.12", "10.0.0.13", "10.0.0.14"])
    result = audit_scopes([item], 0.8)
    assert result["scopes"][0]["capacity"] == 4
    assert result["summary"]["exhaustion_risk"] == 1


def test_invalid_exclusion_and_duplicate_lease_are_reported():
    item = scope("a", "10.0.0.10", "10.0.0.20", ["10.0.0.5"], ["10.0.0.11", "10.0.0.11"])
    result = audit_scopes([item])
    assert result["summary"]["invalid_exclusion"] == 1
    assert result["summary"]["duplicate_lease"] == 1


def test_healthy_scope_passes():
    assert audit_scopes([scope("a", "10.0.0.10", "10.0.0.20", leases=["10.0.0.11"])])["healthy"]


def test_invalid_boundary_and_threshold_fail():
    with pytest.raises(ValueError, match="inside"):
        audit_scopes([scope("bad", "10.0.0.20", "10.0.0.10")])
    with pytest.raises(ValueError, match="threshold"):
        audit_scopes([], 0)
