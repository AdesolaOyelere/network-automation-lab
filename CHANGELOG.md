# Changelog

All notable platform changes are recorded here. The 24-project automation catalog
predates the unified package and remains documented in `PROJECTS.md`.

## 0.15.0

- Added persisted remediation-plan verification that rejects tampered commands, stale
  running state, changed golden baselines, and unsupported plan schemas.
- Added `netops config verify-remediation` with stable per-precondition results and
  CI-friendly exit codes.

## 0.14.0

- Added deterministic IOS, EOS, and Junos remediation plans derived from explained drift.
- Plans include running/golden SHA-256 preconditions, minimal contextual commands,
  explicit approval gates, manual-review blockers, and a post-change verification contract.

## 0.13.0

- Drift findings now explain the affected operational domain, likely impact, reasoning,
  and remediation risk instead of reporting configuration text alone.

## 0.12.0

- Added an explicit allowlisted transport registry with per-adapter capabilities.
- Added `netops transports list`; collection and rollback now select adapters through
  the registry while retaining the existing mock-fixture option as an alias.

## 0.11.0

- Added validated inventory credential references and an environment-backed credential
  provider that never serializes secret values.
- Added `netops credentials check` for preflight credential-readiness checks with safe,
  redacted output.

## 0.10.0

- Added verified release manifests, SHA-256 checksums, tag/version enforcement, and
  GitHub build-provenance attestations.
- Added safe snapshot retention with dry-run planning and audit-protected snapshots.

## 0.8.0

- Added deterministic JSON and self-contained HTML operational reports.
- Added fleet-wide lint and golden-drift audit orchestration.
- Added database integrity diagnostics and validated online backup.

## 0.5.0

- Added bounded concurrent collection and execution auditing.
- Added verified snapshot rollback with live-state preconditions.
- Hardened order-sensitive drift, EOS parsing, hostnames, and migrations.

## 0.3.0

- Added IOS, EOS, and Junos normalization, lint, contextual drift, and persisted
  analysis history.

## 0.2.0

- Established the installable NetOps package, CLI, validated inventory, mock transport,
  and SQLite snapshots.
