import json

from dhcp_auditor import audit_scopes
from run import HERE


def test_committed_scopes_match_results():
    data = json.loads((HERE / "scopes.json").read_text())
    committed = json.loads((HERE / "results" / "results.json").read_text())
    assert audit_scopes(data["scopes"], data["exhaustion_threshold"]) == committed
