import pytest
from rollback_manager import normalize, preview_rollback, rollback
from transport import MockConfigDevice


def test_preview_counts_added_and_removed_lines():
    result = preview_rollback("hostname new\nntp server 1.1.1.1\n", "hostname old\n")
    assert result["added"] == 1
    assert result["removed"] == 2


def test_normalization_ignores_line_endings_and_trailing_space():
    assert not preview_rollback("hostname r1  \r\n", "hostname r1\n")["changes_required"]


def test_dry_run_never_changes_device(tmp_path):
    fixture = tmp_path / "device.json"
    fixture.write_text('{"hostname":"r1","running_config":"new\\n","snapshots":{"s":"old\\n"}}')
    device = MockConfigDevice(fixture)
    result = rollback(device, "s")
    assert not result["applied"]
    assert device.running_config == "new\n"


def test_apply_replaces_and_verifies_mock_device(tmp_path):
    fixture = tmp_path / "device.json"
    fixture.write_text('{"hostname":"r1","running_config":"new\\n","snapshots":{"s":"old\\n"}}')
    device = MockConfigDevice(fixture)
    result = rollback(device, "s", apply=True)
    assert result["applied"] and result["verified"]
    assert normalize(device.running_config) == "old\n"


def test_unknown_snapshot_fails(tmp_path):
    fixture = tmp_path / "device.json"
    fixture.write_text('{"hostname":"r1","running_config":"x\\n","snapshots":{}}')
    with pytest.raises(KeyError, match="unknown snapshot"):
        rollback(MockConfigDevice(fixture), "missing")
