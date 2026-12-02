import json

import pytest

from netops.inventory import load_inventory
from netops.models import ValidationError


def test_loads_yaml_and_json_inventory(tmp_path):
    yaml_path = tmp_path / "inventory.yaml"
    yaml_path.write_text("devices:\n  - hostname: r1\n    address: 192.0.2.1\n    vendor: ios\n    platform: iosxe\n")
    json_path = tmp_path / "inventory.json"
    json_path.write_text(json.dumps({"devices": [{"hostname": "r2", "address": "192.0.2.2",
                                                   "vendor": "eos", "platform": "veos"}]}))
    assert load_inventory(yaml_path).devices[0].hostname == "r1"
    assert load_inventory(json_path).devices[0].hostname == "r2"


def test_invalid_syntax_is_a_validation_error(tmp_path):
    path = tmp_path / "inventory.yaml"
    path.write_text("devices: [unterminated")
    with pytest.raises(ValidationError, match="syntax"):
        load_inventory(path)
