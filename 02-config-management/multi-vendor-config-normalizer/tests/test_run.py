import json

from config_normalizer import normalize_inventory
from run import HERE


def test_committed_inventory_matches_committed_results():
    fresh = normalize_inventory(json.loads((HERE / "devices.json").read_text()))
    committed = json.loads((HERE / "results" / "results.json").read_text())
    assert fresh == committed
