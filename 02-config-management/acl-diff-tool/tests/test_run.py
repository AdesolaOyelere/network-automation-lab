import json

from acl_diff import compare_acls
from run import HERE


def test_committed_inputs_match_committed_results():
    fresh = compare_acls((HERE / "baseline.acl").read_text(), (HERE / "candidate.acl").read_text())
    committed = json.loads((HERE / "results" / "results.json").read_text())
    assert fresh == committed
