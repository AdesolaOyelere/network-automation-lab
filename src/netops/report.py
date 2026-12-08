"""Deterministic operational reports built from persisted NetOps state."""

from __future__ import annotations

import hashlib
import html
import json
import os
import tempfile
from collections import Counter
from pathlib import Path

from netops.store import SnapshotStore


def build_report(store: SnapshotStore) -> dict:
    snapshots = store.list()
    analyses = store.list_analyses()
    executions = store.list_executions()
    latest_snapshots = {}
    for snapshot in snapshots:
        latest_snapshots.setdefault(snapshot.hostname, snapshot)
    latest_analyses = {}
    for analysis in analyses:
        latest_analyses.setdefault((analysis.snapshot_id, analysis.kind), analysis)
    devices = []
    for hostname, snapshot in sorted(latest_snapshots.items()):
        selected = {kind: latest_analyses.get((snapshot.id, kind)) for kind in ("lint", "drift")}
        present = [analysis for analysis in selected.values() if analysis is not None]
        if any(not analysis.passed for analysis in present):
            compliance = "noncompliant"
        elif len(present) == len(selected):
            compliance = "compliant"
        else:
            compliance = "unknown"
        devices.append({
            "hostname": hostname,
            "vendor": snapshot.vendor,
            "platform": snapshot.platform,
            "latest_snapshot": snapshot.to_dict(),
            "compliance": compliance,
            "latest_analyses": {
                kind: analysis.to_dict() if analysis else None for kind, analysis in selected.items()
            },
        })
    compliance_counts = Counter(device["compliance"] for device in devices)
    execution_counts = Counter(execution.status for execution in executions)
    return {
        "schema": "netops-report-v1",
        "summary": {
            "devices": len(devices),
            "snapshots": len(snapshots),
            "analyses": len(analyses),
            "executions": len(executions),
            "compliant": compliance_counts["compliant"],
            "noncompliant": compliance_counts["noncompliant"],
            "unknown": compliance_counts["unknown"],
            "execution_statuses": {status: execution_counts[status]
                                   for status in ("succeeded", "partial", "failed", "running")},
        },
        "devices": devices,
        "recent_executions": [execution.to_dict() for execution in executions[:25]],
    }


def write_report(store: SnapshotStore, output_directory: str | Path, *, overwrite: bool = False) -> dict:
    output = Path(output_directory)
    json_path = output / "report.json"
    html_path = output / "report.html"
    existing = [path for path in (json_path, html_path) if path.exists()]
    if existing and not overwrite:
        raise FileExistsError(f"report output already exists: {existing[0]}")
    output.mkdir(parents=True, exist_ok=True)
    report = build_report(store)
    json_text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    html_text = render_html(report)
    _atomic_write(json_path, json_text)
    _atomic_write(html_path, html_text)
    return {
        "json": str(json_path),
        "html": str(html_path),
        "json_sha256": hashlib.sha256(json_text.encode()).hexdigest(),
        "html_sha256": hashlib.sha256(html_text.encode()).hexdigest(),
        "summary": report["summary"],
    }


def render_html(report: dict) -> str:
    summary = report["summary"]
    device_rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(device['hostname'])}</td>"
        f"<td>{html.escape(device['vendor'] or 'unknown')}</td>"
        f"<td>{device['latest_snapshot']['id']}</td>"
        f"<td><span class=\"status {device['compliance']}\">{device['compliance']}</span></td>"
        "</tr>"
        for device in report["devices"]
    ) or '<tr><td colspan="4">No snapshots available.</td></tr>'
    execution_rows = "\n".join(
        "<tr>"
        f"<td>{execution['id']}</td>"
        f"<td>{html.escape(execution['operation'])}</td>"
        f"<td>{html.escape(execution['status'])}</td>"
        f"<td>{html.escape(execution['started_at'])}</td>"
        "</tr>"
        for execution in report["recent_executions"]
    ) or '<tr><td colspan="4">No executions recorded.</td></tr>'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NetOps Operational Report</title>
<style>
body{{font:16px system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#172033}}
h1,h2{{color:#0b3b60}}
.cards{{display:flex;gap:1rem;flex-wrap:wrap}}
.card{{padding:1rem;border:1px solid #ccd6df;border-radius:.5rem;min-width:130px}}
table{{border-collapse:collapse;width:100%;margin-bottom:2rem}}
th,td{{padding:.65rem;text-align:left;border-bottom:1px solid #dfe5ea}}
.status{{font-weight:700}}.compliant{{color:#18713c}}.noncompliant{{color:#a21b1b}}.unknown{{color:#785d00}}
</style>
</head>
<body>
<h1>NetOps Operational Report</h1>
<div class="cards">
<div class="card"><strong>{summary['devices']}</strong><br>devices</div>
<div class="card"><strong>{summary['snapshots']}</strong><br>snapshots</div>
<div class="card"><strong>{summary['compliant']}</strong><br>compliant</div>
<div class="card"><strong>{summary['noncompliant']}</strong><br>noncompliant</div>
<div class="card"><strong>{summary['unknown']}</strong><br>unknown</div>
</div>
<h2>Device compliance</h2>
<table><thead><tr><th>Device</th><th>Vendor</th><th>Latest snapshot</th><th>Status</th></tr></thead><tbody>
{device_rows}
</tbody></table>
<h2>Recent executions</h2>
<table><thead><tr><th>ID</th><th>Operation</th><th>Status</th><th>Started</th></tr></thead><tbody>
{execution_rows}
</tbody></table>
</body>
</html>
"""


def _atomic_write(path: Path, text: str) -> None:
    handle = tempfile.NamedTemporaryFile(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent,
                                         mode="w", encoding="utf-8", delete=False)
    temporary = Path(handle.name)
    try:
        with handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
