import pytest

from netops.config import compare_configs, lint_config, normalize_config
from netops.models import ValidationError


def test_ios_and_eos_normalize_to_shared_schema():
    config = "hostname r1\ninterface Gi0/1\n description LAN\n ip address 10.0.0.1 255.255.255.0\n shutdown\n"
    ios = normalize_config("ios", config)
    eos = normalize_config("eos", config)
    assert ios["interfaces"] == eos["interfaces"]
    assert ios["interfaces"][0]["ipv4"] == [{"address": "10.0.0.1/24", "source_line": 4}]
    assert not ios["interfaces"][0]["enabled"]


def test_eos_accepts_cidr_interface_address_syntax():
    config = "hostname sw1\ninterface Ethernet1\n ip address 192.0.2.1/31\n"
    assert normalize_config("eos", config)["interfaces"][0]["ipv4"][0]["address"] == "192.0.2.1/31"


def test_junos_normalizes_quoted_description_address_and_state():
    config = (
        "set system host-name j1\n"
        'set interfaces ge-0/0/0 description "WAN link"\n'
        "set interfaces ge-0/0/0 unit 0 family inet address 192.0.2.1/30\n"
        "set interfaces ge-0/0/0 disable\n"
    )
    interface = normalize_config("junos", config)["interfaces"][0]
    assert interface["description"] == "WAN link"
    assert interface["ipv4"][0]["address"] == "192.0.2.1/30"
    assert not interface["enabled"]


def test_invalid_address_and_missing_hostname_fail_normalization():
    with pytest.raises(ValidationError, match="invalid IPv4"):
        normalize_config("ios", "hostname r1\ninterface Gi0/1\n ip address bad mask\n")
    with pytest.raises(ValidationError, match="hostname"):
        normalize_config("eos", "interface Ethernet1\n no shutdown\n")


def test_linter_reports_stable_rules_and_source_lines():
    config = (
        "hostname r1\nip http server\n"
        "interface Gi0/1\n ip address 10.0.0.1 255.255.255.0\n"
        "interface Gi0/2\n description duplicate\n ip address 10.0.0.1 255.255.255.0\n"
    )
    result = lint_config("ios", config)
    assert not result.passed
    assert result.summary == {"error": 3, "warning": 1, "info": 0}
    assert {finding.rule for finding in result.findings} == {
        "duplicate-ip", "insecure-http", "interface-description"
    }
    assert {finding.line for finding in result.findings if finding.rule == "duplicate-ip"} == {4, 7}


def test_drift_pairs_single_value_changes_and_separates_missing_unexpected():
    golden = "hostname r1\ninterface Gi0/1\n description Users\n no shutdown\n ntp server 192.0.2.1\n"
    running = "hostname r1\ninterface Gi0/1\n description Guests\n shutdown\n logging event link-status\n"
    result = compare_configs("ios", golden, running)
    assert not result.passed
    assert result.summary == {
        "config-changed": 2,
        "config-missing": 1,
        "config-unexpected": 1,
        "config-order-changed": 0,
    }


def test_junos_drift_is_order_independent():
    golden = "set system host-name j1\nset interfaces ge-0/0/0 description LAN\n"
    running = "set interfaces ge-0/0/0 description LAN\nset system host-name j1\n"
    assert compare_configs("junos", golden, running).passed


def test_unnumbered_acl_reorder_is_drift():
    golden = "hostname r1\nip access-list extended WEB\n permit tcp any any eq 443\n deny ip any any\n"
    running = "hostname r1\nip access-list extended WEB\n deny ip any any\n permit tcp any any eq 443\n"
    result = compare_configs("ios", golden, running)
    assert not result.passed
    assert result.summary["config-order-changed"] == 1
    explanation = result.findings[0].details["explanation"]
    assert explanation["category"] == "traffic-policy"
    assert explanation["risk"] == "critical"


def test_drift_explains_operational_impact_and_risk_for_each_change():
    result = compare_configs(
        "ios",
        "hostname edge-1\ninterface Gi0/1\n no shutdown\nntp server 192.0.2.1\n",
        "hostname edge-2\ninterface Gi0/1\n shutdown\n",
    )
    explanations = [finding.details["explanation"] for finding in result.findings]
    assert all(set(item) == {"category", "impact", "rationale", "risk"} for item in explanations)
    assert {item["category"] for item in explanations} == {"identity", "availability", "management-plane"}
    assert {item["risk"] for item in explanations} >= {"low", "medium", "critical"}
