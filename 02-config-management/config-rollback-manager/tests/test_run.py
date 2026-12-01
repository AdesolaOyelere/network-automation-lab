import json

from rollback_manager import rollback
from run import HERE
from transport import MockConfigDevice


def test_committed_fixture_matches_committed_results():
    fresh = rollback(MockConfigDevice(HERE / "mock_device.json"), "pre-change")
    committed = json.loads((HERE / "results" / "results.json").read_text())
    assert fresh == committed
