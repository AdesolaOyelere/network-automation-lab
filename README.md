# NetOps Platform and Network Automation Lab

An offline-first network operations CLI backed by a tested catalog of network
automation components. Everything here is original, open source, and reproducible.

The repository now has two deliberate layers:

- **`netops` platform:** an installable CLI and shared Python package for inventory,
  device transports, configuration collection, snapshots, validation, and reporting.
- **Automation catalog:** 24 self-contained, tested implementations that preserve the
  algorithms and engineering patterns from which the platform is being consolidated.

**Author:** Adesola Oyelere
**License:** MIT · **Language:** Python 3.11+

---

## NetOps platform

The first production-shaped workflow validates inventory, collects configurations
through a transport contract, and stores immutable snapshots in SQLite:

```bash
uv sync

uv run netops inventory validate examples/platform/inventory.yaml

uv run netops config collect \
  --inventory examples/platform/inventory.yaml \
  --transport mock \
  --fixture examples/platform/mock_devices.json \
  --max-workers 4 \
  --database netops.db

uv run netops snapshots list --database netops.db
uv run netops snapshots show 1 --database netops.db
uv run netops snapshots prune \
  --database netops.db \
  --keep-per-device 5 \
  --older-than-days 90

uv run netops config normalize --snapshot 1 --database netops.db
uv run netops config lint --snapshot 1 --database netops.db
uv run netops config drift \
  --snapshot 1 \
  --golden examples/platform/golden/branch-rtr-01.cfg \
  --database netops.db

# creates a proposal only; it never changes a device
uv run netops config remediate \
  --snapshot 1 \
  --golden examples/platform/golden/branch-rtr-01.cfg \
  --database netops.db

uv run netops config verify-remediation \
  --analysis 4 \
  --running current-running.cfg \
  --golden examples/platform/golden/branch-rtr-01.cfg \
  --database netops.db

uv run netops config audit \
  --inventory examples/platform/inventory.yaml \
  --golden-dir examples/platform/golden \
  --database netops.db \
  --max-workers 4

uv run netops analyses list --snapshot 1 --database netops.db
uv run netops executions list --database netops.db

uv run netops database check --database netops.db
uv run netops database backup --database netops.db --output backups/netops.db

uv run netops report build --database netops.db --output-dir reports

# dry-run is the default; applying requires an explicit transport and inventory
uv run netops config rollback \
  --current-snapshot 2 \
  --target-snapshot 1 \
  --database netops.db
```

Add `--json` to any operation for machine-readable output. The current transport is
an explicit deterministic mock, keeping CI and evaluation fully offline; real device
adapters can implement the same small interface without changing collection or
persistence logic.

Use `uv run netops transports list` to inspect approved adapters and their supported
operations. Adapter selection is allowlisted; arbitrary Python entry points are not
loaded. `--mock-fixture` remains a backwards-compatible alias for `--fixture`.

Inventory entries may name a credential without containing it using
`credential_ref: branch-admin`. Set `NETOPS_CREDENTIAL_BRANCH_ADMIN_USERNAME` and
`NETOPS_CREDENTIAL_BRANCH_ADMIN_PASSWORD` at runtime, then safely check readiness:

```bash
uv run netops credentials check --inventory examples/platform/inventory.yml
```

Analysis commands use CI-friendly exit codes: `0` for clean/pass, `1` when lint
findings or drift are detected, and `2` for invalid input. Every normalization, lint,
and drift result is retained in versioned SQLite storage against its source snapshot.
Every drift finding includes a stable operational category, likely impact, rationale,
and risk level so reviewers can distinguish identity drift from availability, routing,
management-plane, interface, and order-sensitive traffic-policy changes.
Remediation plans are persisted audit records, not execution scripts. They bind the
proposal to running and golden SHA-256 hashes, require approval for every action, block
high-impact or order-sensitive changes for manual review, and define collection plus
recomparison as the success condition.
Before approval, `verify-remediation` recomputes the proposal from its immutable source
snapshot and rejects altered commands, a changed golden file, or running state collected
after the plan was created. This closes the time-of-check/time-of-use gap explicitly.
Rollback uses stored snapshot IDs, refuses cross-device targets, checks that live
configuration still matches the declared current snapshot, and creates a new snapshot
only after exact post-replacement verification. Apply mode currently remains mock-only.
Fleet collection uses bounded concurrency (`1`–`64` workers) while preserving inventory
order in its result payload. Collection and applied rollback runs create durable audit
records with their request, completion status, timestamps, and result payload.
Database maintenance supports schema/integrity/foreign-key checks and SQLite's online
backup API. Backups are validated before an atomic destination replacement, and an
existing destination is never overwritten without `--overwrite`.
Fleet audit selects the latest snapshot for each inventory device, runs lint and
golden drift checks concurrently, persists both analyses, and records one aggregate
execution with compliant, noncompliant, and operational-error counts.
Operational reporting produces deterministic `report.json` and self-contained
`report.html` files from persisted state. It summarizes the latest snapshot and latest
lint/drift result per device plus recent execution health, and refuses implicit output
replacement without `--overwrite`.

Tagged releases are rebuilt and verified in CI, checked against the project version,
described by `release-manifest.json`, accompanied by `SHA256SUMS`, attested with
GitHub build provenance, and published as wheel/source artifacts. See
[`CHANGELOG.md`](CHANGELOG.md) and [`SECURITY.md`](SECURITY.md).
Snapshot retention is preview-only unless `--apply` is supplied. It retains a minimum
per device, only considers snapshots older than the cutoff, protects every snapshot
referenced by an analysis, rechecks that protection during deletion, and audits every
applied retention run.

Platform code lives under [`src/netops/`](src/netops/), its focused tests under
[`tests/platform/`](tests/platform/), and the architecture is documented in
[`docs/platform.md`](docs/platform.md).

---

## What this shows

| Skill area | Where to look |
|---|---|
| Device automation (SSH/API, bulk ops) | [`01-device-automation/`](01-device-automation/) |
| Config management & drift detection | [`02-config-management/`](02-config-management/) |
| IP address management & subnetting | [`03-ip-address-management/`](03-ip-address-management/) |
| Network validation & change testing | [`04-network-validation-testing/`](04-network-validation-testing/) |
| Security & compliance auditing | [`05-security-compliance/`](05-security-compliance/) |
| Monitoring, logs & observability | [`06-monitoring-observability/`](06-monitoring-observability/) |
| Topology discovery & inventory | [`07-topology-discovery/`](07-topology-discovery/) |
| Automation frameworks & orchestration | [`08-automation-frameworks/`](08-automation-frameworks/) |
| Protocol & routing analysis | [`09-protocol-analysis/`](09-protocol-analysis/) |
| Tooling, CLIs & mini-apps | [`10-tooling/`](10-tooling/) |

The completed project catalog lives in [`PROJECTS.md`](PROJECTS.md).

---

## Automation catalog

Every project is self-contained and follows the same shape:

```
<category>/<project>/
  README.md      problem -> approach -> how to run -> sample output -> skill shown
  meta.json      machine-readable metadata (feeds the index)
  <code>         runnable Python, small and focused
  tests/         unit tests on the deterministic core
  results/       committed sample output so it is viewable without running anything
```

Design rules that keep the portfolio consistent:

- **Reproducible offline, no lab required.** Any project that would otherwise touch a
  real device or network sits behind a small transport/client interface with a
  deterministic mock (a virtual device with scripted command output and state), so
  tests and CI never need real hardware, a lab VM, or credentials. Real sample output
  against the mock is committed.
- **The core is pure Python and tested.** Parsing, validation, diffing, and scoring
  logic is unit-tested; the device connection is the thin, swappable part.
- **Never commit real credentials or device inventory.** Sample inventories and
  configs are synthetic (`.gitignore` also blocks common secret-shaped filenames as a
  second layer, not a substitute for care).
- **One system.** A shared README template and a metadata-driven index generator keep
  every folder looking and reading the same way.

---

## Development

```bash
git clone https://github.com/AdesolaOyelere/network-automation-lab
cd network-automation-lab

# install the platform and development tooling
uv sync

# platform tests
uv run pytest tests/platform

# lint the entire repository
uv run ruff check .
```

Every platform and catalog test runs fully offline against committed synthetic data.

---

## Rebuilding the index

Project tables in this README and `PROJECTS.md` are generated from each project's
`meta.json`:

```bash
python scripts/gen_index.py
```

<!-- INDEX:SUMMARY:START -->
**24** completed projects
<!-- INDEX:SUMMARY:END -->
