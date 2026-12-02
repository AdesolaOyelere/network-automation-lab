import json

from dns_checker import audit_dns
from run import HERE


def test_committed_records_match_committed_results():
    data = json.loads((HERE / "dns_records.json").read_text())
    committed = json.loads((HERE / "results" / "results.json").read_text())
    assert audit_dns(data["subnet"], data["forward_records"], data["ptr_records"]) == committed
