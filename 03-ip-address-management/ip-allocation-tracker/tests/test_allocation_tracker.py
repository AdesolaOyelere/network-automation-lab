import pytest
from allocation_tracker import analyze_allocations


def test_detects_overlap_and_names_both_allocations():
    result = analyze_allocations("10.0.0.0/24", [
        {"name": "a", "cidr": "10.0.0.0/25"}, {"name": "b", "cidr": "10.0.0.64/26"}])
    assert result["overlaps"] == [{"first": "a", "second": "b", "intersection": "10.0.0.64/26"}]


def test_free_blocks_are_aligned_and_cover_remainder():
    result = analyze_allocations("10.0.0.0/24", [{"name": "a", "cidr": "10.0.0.0/26"}])
    assert result["free_blocks"] == ["10.0.0.64/26", "10.0.0.128/25"]
    assert result["summary"]["free_addresses"] == 192


def test_fully_allocated_parent_has_no_free_blocks():
    result = analyze_allocations("10.0.0.0/24", [{"name": "all", "cidr": "10.0.0.0/24"}])
    assert result["free_blocks"] == []


def test_outside_parent_is_rejected():
    with pytest.raises(ValueError, match="outside parent"):
        analyze_allocations("10.0.0.0/24", [{"name": "bad", "cidr": "10.0.1.0/24"}])


def test_host_bits_are_rejected():
    with pytest.raises(ValueError):
        analyze_allocations("10.0.0.0/24", [{"name": "bad", "cidr": "10.0.0.1/26"}])
