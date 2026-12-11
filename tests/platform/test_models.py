import pytest

from netops.models import Inventory, ValidationError


def valid_inventory():
    return {"devices": [{"hostname": "R1", "address": "192.0.2.1", "vendor": "IOS",
                          "platform": "IOSXE", "groups": ["Core", "Core"], "tags": ["Lab"]}]}


def test_inventory_normalizes_and_serializes_devices():
    inventory = Inventory.from_dict(valid_inventory())
    assert inventory.devices[0].hostname == "r1"
    assert inventory.devices[0].groups == ("core",)
    assert inventory.to_dict()["devices"][0]["address"] == "192.0.2.1"


def test_inventory_keeps_only_a_valid_credential_reference():
    data = valid_inventory()
    data["devices"][0]["credential_ref"] = "Branch-Admin"
    device = Inventory.from_dict(data).devices[0]
    assert device.credential_ref == "branch-admin"
    assert device.to_dict()["credential_ref"] == "branch-admin"
    data["devices"][0]["credential_ref"] = "../../secret"
    with pytest.raises(ValidationError, match="credential_ref"):
        Inventory.from_dict(data)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [("address", "bad", "management address"), ("vendor", "nxos", "vendor must be"),
     ("hostname", "bad name", "hostname"), ("platform", "", "platform")],
)
def test_invalid_device_fields_fail(field, value, message):
    data = valid_inventory()
    data["devices"][0][field] = value
    with pytest.raises(ValidationError, match=message):
        Inventory.from_dict(data)


def test_duplicate_hostname_and_address_fail():
    device = valid_inventory()["devices"][0]
    with pytest.raises(ValidationError, match="hostnames"):
        Inventory.from_dict({"devices": [device, {**device, "address": "192.0.2.2"}]})
    with pytest.raises(ValidationError, match="addresses"):
        Inventory.from_dict({"devices": [device, {**device, "hostname": "r2"}]})


def test_unknown_fields_and_empty_inventory_fail():
    data = valid_inventory()
    data["devices"][0]["password"] = "must-not-be-here"
    with pytest.raises(ValidationError, match="unknown fields"):
        Inventory.from_dict(data)
    with pytest.raises(ValidationError, match="non-empty"):
        Inventory.from_dict({"devices": []})
    with pytest.raises(ValidationError, match="entry must be an object"):
        Inventory.from_dict({"devices": ["r1"]})


@pytest.mark.parametrize("hostname", ["bad/name", "-edge", "edge-", "bad_name", "a" * 64 + ".example"])
def test_invalid_rfc_style_hostnames_fail(hostname):
    data = valid_inventory()
    data["devices"][0]["hostname"] = hostname
    with pytest.raises(ValidationError, match="invalid hostname"):
        Inventory.from_dict(data)
