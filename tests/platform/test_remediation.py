import hashlib

from netops.config import build_remediation_plan


def test_plan_proposes_minimal_commands_with_hash_preconditions():
    golden = "hostname edge-1\ninterface Gi0/1\n description Users\n no shutdown\n"
    running = "hostname edge-old\ninterface Gi0/1\n description Guests\n shutdown\n"
    plan = build_remediation_plan("ios", golden, running)
    assert plan["schema"] == "netops-remediation-v1"
    assert plan["preconditions"]["running_sha256"] == hashlib.sha256(running.encode()).hexdigest()
    assert plan["preconditions"]["require_running_hash_match"] is True
    assert [action["commands"] for action in plan["actions"]] == [
        ["hostname edge-1"], ["no shutdown"], ["description Users"]
    ]
    assert plan["summary"] == {"actions": 3, "automatable": 2, "manual_review": 1}
    assert plan["status"] == "manual-review"
    assert all(action["approval_required"] for action in plan["actions"])


def test_order_sensitive_policy_is_never_marked_automatable():
    golden = "ip access-list extended WEB\n permit tcp any any eq 443\n deny ip any any\n"
    running = "ip access-list extended WEB\n deny ip any any\n permit tcp any any eq 443\n"
    action = build_remediation_plan("ios", golden, running)["actions"][0]
    assert action["operation"] == "manual"
    assert action["risk"] == "critical"
    assert not action["automatable"]


def test_junos_plan_uses_delete_then_set_for_replacement():
    plan = build_remediation_plan(
        "junos",
        "set system host-name edge-1\n",
        "set system host-name edge-old\n",
    )
    assert plan["actions"][0]["commands"] == ["delete system host-name edge-old", "set system host-name edge-1"]
