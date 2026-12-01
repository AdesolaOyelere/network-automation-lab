import json

from run import HERE
from vlsm_planner import plan_vlsm


def test_committed_plan_matches_results():
    data = json.loads((HERE / "plan.json").read_text())
    committed = json.loads((HERE / "results" / "results.json").read_text())
    assert plan_vlsm(data["parent"], data["requirements"], data["reserved"]) == committed
