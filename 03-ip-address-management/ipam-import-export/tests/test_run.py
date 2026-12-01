import json

from ipam_formats import dump_records, load_records
from run import HERE


def test_committed_input_matches_all_outputs():
    records = load_records((HERE / "records.csv").read_text(), "csv")
    for format_name in ("csv", "json", "yaml"):
        assert dump_records(records, format_name) == (HERE / "results" / f"normalized.{format_name}").read_text()
    summary = json.loads((HERE / "results" / "results.json").read_text())
    assert summary["records"] == len(records)
