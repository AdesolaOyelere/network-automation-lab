import json

from config_linter import lint_config
from run import HERE


def test_committed_config_matches_committed_results():
    fresh = lint_config((HERE / "sample_config.txt").read_text())
    committed = json.loads((HERE / "results" / "results.json").read_text())
    assert fresh == committed
