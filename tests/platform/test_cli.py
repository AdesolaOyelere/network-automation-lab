import json

from netops.cli import main


def write_inputs(tmp_path):
    inventory = tmp_path / "inventory.yaml"
    inventory.write_text("devices:\n  - hostname: r1\n    address: 192.0.2.1\n    vendor: ios\n    platform: iosxe\n")
    fixture = tmp_path / "mock.json"
    fixture.write_text(json.dumps({"configs": {"r1": "hostname r1\n"}}))
    return inventory, fixture


def test_validate_collect_list_and_show_workflow(tmp_path, capsys):
    inventory, fixture = write_inputs(tmp_path)
    database = tmp_path / "netops.db"
    assert main(["inventory", "validate", str(inventory), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["devices"] == 1
    assert main(["config", "collect", "--inventory", str(inventory), "--mock-fixture", str(fixture),
                 "--database", str(database), "--json"]) == 0
    collected = json.loads(capsys.readouterr().out)
    snapshot_id = collected["results"][0]["snapshot_id"]
    assert main(["snapshots", "list", "--database", str(database), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["count"] == 1
    assert main(["snapshots", "show", str(snapshot_id), "--database", str(database)]) == 0
    assert capsys.readouterr().out == "hostname r1\n"


def test_invalid_inventory_returns_machine_readable_error(tmp_path, capsys):
    path = tmp_path / "bad.yaml"
    path.write_text("devices: []\n")
    assert main(["inventory", "validate", str(path), "--json"]) == 2
    assert "error" in json.loads(capsys.readouterr().err)


def test_analysis_cli_persists_results_and_uses_finding_exit_codes(tmp_path, capsys):
    inventory, fixture = write_inputs(tmp_path)
    database = tmp_path / "netops.db"
    assert main(["config", "collect", "--inventory", str(inventory), "--mock-fixture", str(fixture),
                 "--database", str(database), "--json"]) == 0
    snapshot_id = json.loads(capsys.readouterr().out)["results"][0]["snapshot_id"]
    assert main(["config", "normalize", "--snapshot", str(snapshot_id),
                 "--database", str(database), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["kind"] == "normalize"
    assert main(["config", "lint", "--snapshot", str(snapshot_id),
                 "--database", str(database), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["result"]["summary"]["warning"] == 0
    golden = tmp_path / "golden.cfg"
    golden.write_text("hostname r1\ninterface Gi0/1\n description LAN\n")
    assert main(["config", "drift", "--snapshot", str(snapshot_id), "--golden", str(golden),
                 "--database", str(database), "--json"]) == 1
    assert not json.loads(capsys.readouterr().out)["passed"]
    assert main(["analyses", "list", "--snapshot", str(snapshot_id),
                 "--database", str(database), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["count"] == 3
