# NetOps Platform Architecture

The platform consolidates reusable capabilities from the repository's automation
catalog into an installable application. It is intentionally offline-first: the same
application services used with deterministic fixtures will later accept real transport
adapters without embedding connectivity concerns in domain logic.

## Current vertical slice

```text
YAML/JSON inventory
        │
        ▼
validated Device and Inventory models
        │
        ▼
ConfigTransport factory ──► deterministic mock adapter
        │
        ▼
collection service (per-device failure isolation)
        │ bounded thread pool
        │
        ▼
versioned SQLite store (snapshot + SHA-256 + immutable analyses)
        │
        ▼
normalization ──► lint ──► golden-config drift
        │
        ▼
human-readable or JSON CLI output and analysis history
```

## Boundaries

- `models.py` owns validated domain values and contains no I/O.
- `inventory.py` converts YAML or JSON input into domain models.
- `transports/` defines the device boundary. An explicit registry reports each approved
  adapter's capabilities and constructs its factory. A transport returns configuration
  text or raises a transport-specific error. Only the deterministic mock is registered.
- `services.py` coordinates collection without knowing fixture or database details.
  Collection is concurrent within an explicit worker bound and returns results in
  inventory order regardless of completion order. Fleet audit applies the same bounded
  orchestration to the latest snapshot and hostname-keyed golden file for every device.
- `config/` owns shared IOS, EOS, and Junos normalization, vendor-neutral linting,
  context-aware golden-config drift detection, operational impact explanations, and
  approval-oriented remediation and snapshot-based rollback planning. Remediation
  output is a proposal with hash preconditions; it is never applied by that command.
  Verification recomputes stored proposals and checks fresh running and golden hashes
  before they can be treated as current.
- `store.py` owns ordered SQLite schema migrations plus snapshot and analysis
  persistence. Snapshots retain vendor/platform metadata for later analysis, while
  execution records preserve requests and terminal results for operational audit.
  The same boundary provides integrity diagnostics and validated atomic online backup.
  Snapshot retention is policy-driven, dry-run by default, and protects analyzed
  snapshots both during planning and inside the deletion transaction.
- `cli.py` translates command arguments into application service calls and stable exit
  codes: `0` success, `1` operational failure, and `2` invalid input.
- `report.py` derives deterministic compliance and execution summaries from persisted
  state and atomically writes machine-readable JSON plus self-contained HTML.

Inventory never contains passwords. It may contain a validated `credential_ref`; the
environment provider resolves that reference only at runtime. `netops credentials check`
reports availability without printing or persisting either secret. Future real adapters
should consume credentials through this provider boundary and retain offline mock
coverage in CI.

## Next consolidation milestones

1. Evaluate optional Scrapli and NAPALM adapters without making them default dependencies.
2. Add an external-secret-provider implementation before any real-device adapter is enabled.
