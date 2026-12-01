import pytest
from acl_diff import compare_acls, parse_acl


def test_parse_sorts_sequences_and_extracts_port():
    rules = parse_acl("20 deny ip any any\n10 permit tcp any host eq 443\n")
    assert [rule.sequence for rule in rules] == [10, 20]
    assert rules[0].port == "443"


def test_classifies_edit_move_add_and_remove():
    before = "10 permit tcp any server eq 443\n20 deny ip any any\n30 permit icmp any server\n"
    after = "10 permit tcp any server eq 8443\n25 deny ip any any\n40 permit udp any dns eq 53\n"
    result = compare_acls(before, after)
    assert result["summary"] == {"modified": 1, "moved": 1, "removed": 1, "added": 1}


def test_identical_rules_are_in_sync():
    text = "10 deny ip any any\n"
    assert compare_acls(text, text)["in_sync"]


def test_duplicate_sequence_is_rejected():
    with pytest.raises(ValueError, match="duplicate sequence"):
        parse_acl("10 deny ip any any\n10 permit ip any any\n")


def test_invalid_rule_is_rejected():
    with pytest.raises(ValueError, match="invalid ACL rule"):
        parse_acl("permit ip any any\n")
