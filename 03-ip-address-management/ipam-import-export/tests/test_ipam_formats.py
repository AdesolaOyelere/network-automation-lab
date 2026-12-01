import pytest
from ipam_formats import FIELDS, dump_records, load_records, normalize_records

RECORD = {"prefix": "10.0.0.0/24", "status": "Allocated", "site": " edge ", "description": " LAN "}


def test_normalizes_status_whitespace_and_sort_order():
    records = normalize_records([RECORD, {**RECORD, "prefix": "192.0.2.0/24"}])
    assert records[0] == {"prefix": "10.0.0.0/24", "status": "allocated", "site": "edge", "description": "LAN"}


@pytest.mark.parametrize("format_name", ["csv", "json", "yaml"])
def test_each_format_round_trips(format_name):
    normalized = normalize_records([RECORD])
    assert load_records(dump_records(normalized, format_name), format_name) == normalized


def test_duplicate_prefix_invalid_status_and_fields_fail():
    with pytest.raises(ValueError, match="duplicate"):
        normalize_records([RECORD, RECORD])
    with pytest.raises(ValueError, match="invalid status"):
        normalize_records([{**RECORD, "status": "unknown"}])
    with pytest.raises(ValueError, match="fields"):
        normalize_records([{key: RECORD[key] for key in FIELDS if key != "site"}])


def test_host_bits_and_unsupported_format_fail():
    with pytest.raises(ValueError, match="aligned"):
        normalize_records([{**RECORD, "prefix": "10.0.0.1/24"}])
    with pytest.raises(ValueError, match="unsupported"):
        load_records("", "xml")


def test_duplicate_yaml_field_fails():
    with pytest.raises(ValueError, match="duplicate YAML field"):
        load_records('- prefix: "10.0.0.0/24"\n  prefix: "10.0.1.0/24"\n', "yaml")
