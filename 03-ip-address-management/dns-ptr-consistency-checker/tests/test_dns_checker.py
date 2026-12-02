import pytest
from dns_checker import audit_dns, normalize_name


def test_name_normalization_handles_case_and_trailing_dot():
    assert normalize_name(" WEB01.Example. ") == "web01.example"


def test_consistent_forward_and_reverse_mapping_passes():
    result = audit_dns("192.0.2.0/24", [{"name": "host.example", "addresses": ["192.0.2.10"]}],
                       [{"address": "192.0.2.10", "name": "HOST.EXAMPLE."}])
    assert result["consistent"]


def test_missing_orphan_and_mismatched_ptr_are_distinct():
    forward = [{"name": "a.example", "addresses": ["192.0.2.1"]},
               {"name": "b.example", "addresses": ["192.0.2.2"]}]
    ptr = [{"address": "192.0.2.2", "name": "wrong.example"},
           {"address": "192.0.2.3", "name": "orphan.example"}]
    summary = audit_dns("192.0.2.0/24", forward, ptr)["summary"]
    assert summary["missing_ptr"] == 1
    assert summary["ptr_mismatch"] == 1
    assert summary["orphan_ptr"] == 1


def test_aliases_and_multiple_ptr_targets_are_ambiguous():
    forward = [{"name": "a.example", "addresses": ["192.0.2.1"]},
               {"name": "b.example", "addresses": ["192.0.2.1"]}]
    ptr = [{"address": "192.0.2.1", "name": "a.example"},
           {"address": "192.0.2.1", "name": "b.example"}]
    summary = audit_dns("192.0.2.0/24", forward, ptr)["summary"]
    assert summary["ambiguous_forward"] == 1
    assert summary["ambiguous_ptr"] == 1


def test_reverse_target_with_different_forward_address_is_reported():
    forward = [{"name": "host.example", "addresses": ["192.0.2.1"]}]
    ptr = [{"address": "192.0.2.2", "name": "host.example"}]
    result = audit_dns("192.0.2.0/24", forward, ptr)
    assert result["summary"]["reverse_points_to_wrong_address"] == 1


def test_out_of_scope_records_are_counted_but_not_audited():
    result = audit_dns("192.0.2.0/24", [{"name": "x", "addresses": ["198.51.100.1"]}],
                       [{"address": "198.51.100.1", "name": "x"}])
    assert result["consistent"]
    assert result["skipped_out_of_scope"] == {"forward_addresses": 1, "ptr_records": 1}


def test_invalid_name_and_ipv6_subnet_fail():
    with pytest.raises(ValueError, match="invalid DNS name"):
        normalize_name("bad..example")
    with pytest.raises(ValueError, match="only IPv4"):
        audit_dns("2001:db8::/64", [], [])
