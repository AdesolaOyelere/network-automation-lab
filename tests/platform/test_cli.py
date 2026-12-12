import json
from pathlib import Path

from netops.cli import main
from netops.store import SnapshotStore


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
    assert collected["execution_id"]
    assert main(["snapshots", "list", "--database", str(database), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["count"] == 1
    assert main(["snapshots", "show", str(snapshot_id), "--database", str(database)]) == 0
    assert capsys.readouterr().out == "hostname r1\n"
    assert main(["executions", "list", "--database", str(database), "--json"]) == 0
    executions = json.loads(capsys.readouterr().out)
    assert executions["count"] == 1
    assert executions["executions"][0]["status"] == "succeeded"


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


def test_rollback_cli_dry_run_and_verified_apply(tmp_path, capsys):
    inventory, fixture = write_inputs(tmp_path)
    database = tmp_path / "netops.db"
    store = SnapshotStore(database)
    target = store.save("r1", "hostname old\n", vendor="ios", platform="iosxe")
    current = store.save("r1", "hostname r1\n", vendor="ios", platform="iosxe")
    assert main(["config", "rollback", "--current-snapshot", str(current.id),
                 "--target-snapshot", str(target.id), "--database", str(database), "--json"]) == 0
    assert not json.loads(capsys.readouterr().out)["applied"]
    assert main(["config", "rollback", "--current-snapshot", str(current.id),
                 "--target-snapshot", str(target.id), "--database", str(database), "--apply",
                 "--inventory", str(inventory), "--mock-fixture", str(fixture), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["verified"]
    assert result["execution_id"]
    assert store.get(result["result_snapshot_id"]).config == "hostname old\n"


def test_partial_collection_is_audited_and_returns_failure(tmp_path, capsys):
    inventory = tmp_path / "inventory.yaml"
    inventory.write_text(
        "devices:\n"
        "  - {hostname: r1, address: 192.0.2.1, vendor: ios, platform: iosxe}\n"
        "  - {hostname: r2, address: 192.0.2.2, vendor: eos, platform: veos}\n"
    )
    fixture = tmp_path / "fixture.json"
    fixture.write_text(json.dumps({"configs": {"r1": "hostname r1\n", "r2": {"error": "timeout"}}}))
    database = tmp_path / "netops.db"
    assert main(["config", "collect", "--inventory", str(inventory), "--mock-fixture", str(fixture),
                 "--database", str(database), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    execution = SnapshotStore(database).get_execution(payload["execution_id"])
    assert execution.status == "partial"
    assert (payload["succeeded"], payload["failed"]) == (1, 1)


def test_database_check_and_backup_cli(tmp_path, capsys):
    database = tmp_path / "netops.db"
    SnapshotStore(database).save("r1", "hostname r1\n", vendor="ios", platform="iosxe")
    assert main(["database", "check", "--database", str(database), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["healthy"]
    backup = tmp_path / "backup.db"
    assert main(["database", "backup", "--database", str(database),
                 "--output", str(backup), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["integrity"] == "ok"
    assert SnapshotStore(backup).check_integrity()["healthy"]


def test_fleet_audit_cli_persists_analyses_and_execution(tmp_path, capsys):
    inventory, _ = write_inputs(tmp_path)
    database = tmp_path / "netops.db"
    store = SnapshotStore(database)
    snapshot = store.save("r1", "hostname r1\n", vendor="ios", platform="iosxe")
    golden = tmp_path / "golden"
    golden.mkdir()
    (golden / "r1.cfg").write_text("hostname r1\n")
    assert main(["config", "audit", "--inventory", str(inventory), "--golden-dir", str(golden),
                 "--database", str(database), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["passed"] and result["summary"]["compliant"] == 1
    assert len(store.list_analyses(snapshot_id=snapshot.id)) == 2
    execution = store.get_execution(result["execution_id"])
    assert execution.operation == "config-audit" and execution.status == "succeeded"


def test_report_build_cli_writes_json_and_html(tmp_path, capsys):
    database = tmp_path / "netops.db"
    SnapshotStore(database).save("r1", "hostname r1\n", vendor="ios", platform="iosxe")
    output = tmp_path / "reports"
    assert main(["report", "build", "--database", str(database),
                 "--output-dir", str(output), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert Path(result["json"]).is_file()
    assert Path(result["html"]).is_file()
    assert json.loads((output / "report.json").read_text())["schema"] == "netops-report-v1"


def test_snapshot_retention_cli_is_dry_run_by_default_and_audits_apply(tmp_path, capsys):
    database = tmp_path / "netops.db"
    store = SnapshotStore(database)
    old = store.save("r1", "hostname old\n", captured_at="2025-01-01T00:00:00+00:00")
    store.save("r1", "hostname new\n")
    arguments = ["snapshots", "prune", "--database", str(database),
                 "--keep-per-device", "1", "--older-than-days", "30", "--json"]
    assert main(arguments) == 0
    assert not json.loads(capsys.readouterr().out)["applied"]
    assert store.get(old.id)
    assert main([*arguments, "--apply"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["applied"] and result["deleted"] == 1
    assert store.get_execution(result["execution_id"]).operation == "snapshot-retention"


def test_credential_check_cli_reports_readiness_without_secret(tmp_path, capsys, monkeypatch):
    inventory = tmp_path / "inventory.yaml"
    inventory.write_text(
        "devices:\n  - hostname: r1\n    address: 192.0.2.1\n    vendor: ios\n"
        "    platform: iosxe\n    credential_ref: branch-admin\n"
    )
    secret = "cli-secret-must-not-leak"
    monkeypatch.setenv("NETOPS_CREDENTIAL_BRANCH_ADMIN_USERNAME", "automation")
    monkeypatch.setenv("NETOPS_CREDENTIAL_BRANCH_ADMIN_PASSWORD", secret)
    assert main(["credentials", "check", "--inventory", str(inventory), "--json"]) == 0
    output = capsys.readouterr().out
    assert json.loads(output)["ready"]
    assert secret not in output


def test_transport_list_reports_the_offline_allowlist(capsys):
    assert main(["transports", "list", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload == {"count": 1, "transports": [{
        "name": "mock",
        "capabilities": ["collect-config", "replace-config"],
        "offline": True,
    }]}


def test_remediation_cli_persists_plan_and_signals_manual_review(tmp_path, capsys):
    database = tmp_path / "netops.db"
    snapshot = SnapshotStore(database).save(
        "r1", "hostname r1\ninterface Gi0/1\n shutdown\n", vendor="ios", platform="iosxe"
    )
    golden = tmp_path / "golden.cfg"
    golden.write_text("hostname r1\ninterface Gi0/1\n no shutdown\n")
    assert main(["config", "remediate", "--snapshot", str(snapshot.id), "--golden", str(golden),
                 "--database", str(database), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["kind"] == "remediation-plan"
    assert payload["result"]["data"]["plan"]["status"] == "manual-review"
    assert SnapshotStore(database).list_analyses(snapshot_id=snapshot.id)[0].kind == "remediation-plan"


def test_verify_remediation_cli_rejects_stale_running_state(tmp_path, capsys):
    database = tmp_path / "netops.db"
    store = SnapshotStore(database)
    running_text = "hostname old\n"
    snapshot = store.save("old", running_text, vendor="ios", platform="iosxe")
    golden = tmp_path / "golden.cfg"
    golden.write_text("hostname approved\n")
    assert main(["config", "remediate", "--snapshot", str(snapshot.id), "--golden", str(golden),
                 "--database", str(database), "--json"]) == 0
    analysis_id = json.loads(capsys.readouterr().out)["id"]
    running = tmp_path / "running.cfg"
    running.write_text(running_text)
    arguments = ["config", "verify-remediation", "--analysis", str(analysis_id), "--running", str(running),
                 "--golden", str(golden), "--database", str(database), "--json"]
    assert main(arguments) == 0
    assert json.loads(capsys.readouterr().out)["valid"]
    running.write_text("hostname changed-after-plan\n")
    assert main(arguments) == 1
    result = json.loads(capsys.readouterr().out)
    assert not result["checks"]["running_state_current"]
