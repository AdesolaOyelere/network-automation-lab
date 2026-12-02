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
- `transports/` defines the device boundary. A transport returns configuration text
  or raises a transport-specific error.
- `services.py` coordinates collection without knowing fixture or database details.
- `config/` owns shared IOS, EOS, and Junos normalization, vendor-neutral linting,
  and context-aware golden-config drift detection.
- `store.py` owns ordered SQLite schema migrations plus snapshot and analysis
  persistence. Snapshots retain vendor/platform metadata for later analysis.
- `cli.py` translates command arguments into application service calls and stable exit
  codes: `0` success, `1` operational failure, and `2` invalid input.

Inventory never contains passwords. Future real adapters should consume credentials
from environment-backed or external secret providers and must retain offline mock
coverage in CI.

## Next consolidation milestones

1. Add dry-run rollback planning tied to stored snapshot IDs and golden baselines.
2. Introduce bounded concurrent collection and execution audit records.
3. Add optional Scrapli and NAPALM adapters without making them default dependencies.
4. Add database backup/retention controls and publish through tagged releases.
