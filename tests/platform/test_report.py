import json

import pytest

from netops.report import build_report, render_html, write_report
from netops.store import SnapshotStore


def populated_store(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    r1 = store.save("r1", "hostname r1\n", captured_at="2026-01-01T00:00:00+00:00",
                    vendor="ios", platform="iosxe")
    r2 = store.save("r2", "hostname r2\n", captured_at="2026-01-02T00:00:00+00:00",
                    vendor="eos", platform="veos")
    store.save_analysis(r1.id, "lint", True, {"summary": {}})
    store.save_analysis(r1.id, "drift", True, {"summary": {}})
    store.save_analysis(r2.id, "lint", False, {"summary": {"warning": 1}})
    execution = store.start_execution("config-audit", {"devices": ["r1", "r2"]})
    store.finish_execution(execution.id, "succeeded", {"compliant": 1})
    return store


def test_report_computes_latest_device_compliance_and_execution_counts(tmp_path):
    report = build_report(populated_store(tmp_path))
    assert report["schema"] == "netops-report-v1"
    assert report["summary"] == {
        "devices": 2, "snapshots": 2, "analyses": 3, "executions": 1,
        "compliant": 1, "noncompliant": 1, "unknown": 0,
        "execution_statuses": {"succeeded": 1, "partial": 0, "failed": 0, "running": 0},
    }
    assert [device["hostname"] for device in report["devices"]] == ["r1", "r2"]


def test_report_files_are_deterministic_atomic_and_overwrite_safe(tmp_path):
    store = populated_store(tmp_path)
    output = tmp_path / "report"
    first = write_report(store, output)
    json_before = (output / "report.json").read_bytes()
    html_before = (output / "report.html").read_bytes()
    with pytest.raises(FileExistsError, match="already exists"):
        write_report(store, output)
    second = write_report(store, output, overwrite=True)
    assert first["json_sha256"] == second["json_sha256"]
    assert first["html_sha256"] == second["html_sha256"]
    assert (output / "report.json").read_bytes() == json_before
    assert (output / "report.html").read_bytes() == html_before


def test_empty_report_and_html_are_valid(tmp_path):
    report = build_report(SnapshotStore(tmp_path / "empty.db"))
    assert report["summary"]["devices"] == 0
    html = render_html(report)
    assert html.startswith("<!doctype html>")
    assert "No snapshots available" in html
    assert json.dumps(report)
