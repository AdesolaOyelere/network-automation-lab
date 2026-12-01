import json

from allocation_tracker import analyze_allocations
from run import HERE


def test_committed_input_matches_results():
    data = json.loads((HERE / "allocations.json").read_text())
    committed = json.loads((HERE / "results" / "results.json").read_text())
    assert analyze_allocations(data["parent"], data["allocations"]) == committed
