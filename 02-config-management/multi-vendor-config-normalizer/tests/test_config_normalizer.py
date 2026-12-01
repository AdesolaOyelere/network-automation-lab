import pytest
from config_normalizer import normalize_config, normalize_inventory


def test_ios_normalizes_mask_and_interface_state():
    config = "hostname r1\ninterface Gi0/1\n description LAN\n ip address 10.0.0.1 255.255.255.0\n shutdown\n"
    result = normalize_config("ios", config)
    assert result["interfaces"][0] == {"name": "Gi0/1", "description": "LAN",
                                        "enabled": False, "ipv4": ["10.0.0.1/24"]}


def test_eos_uses_same_normalized_schema():
    result = normalize_config("eos", "hostname e1\ninterface Ethernet1\n no shutdown\n")
    assert result["vendor"] == "eos"
    assert result["interfaces"][0]["enabled"]


def test_junos_set_syntax_and_quoted_description():
    config = (
        "set system host-name j1\n"
        "set interfaces ge-0/0/0 description \"WAN link\"\n"
        "set interfaces ge-0/0/0 unit 0 family inet address 192.0.2.1/30\n"
    )
    result = normalize_config("junos", config)
    assert result["interfaces"][0]["description"] == "WAN link"
    assert result["interfaces"][0]["ipv4"] == ["192.0.2.1/30"]


def test_inventory_aggregates_counts():
    devices = [{"vendor": "ios", "config": "hostname r1\ninterface Gi0/1\n no shutdown\n"}]
    assert normalize_inventory(devices)["summary"] == {"devices": 1, "interfaces": 1, "addresses": 0}


def test_unsupported_vendor_and_missing_hostname_fail():
    with pytest.raises(ValueError, match="unsupported vendor"):
        normalize_config("nxos", "hostname n1")
    with pytest.raises(ValueError, match="hostname is required"):
        normalize_config("ios", "interface Gi0/1\n")
