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
SQLite SnapshotStore (timestamp + SHA-256 + immutable config)
        │
        ▼
human-readable or JSON CLI output
```

## Boundaries

- `models.py` owns validated domain values and contains no I/O.
- `inventory.py` converts YAML or JSON input into domain models.
- `transports/` defines the device boundary. A transport returns configuration text
  or raises a transport-specific error.
- `services.py` coordinates collection without knowing fixture or database details.
- `store.py` owns SQLite schema creation and snapshot persistence.
- `cli.py` translates command arguments into application service calls and stable exit
  codes: `0` success, `1` operational failure, and `2` invalid input.

Inventory never contains passwords. Future real adapters should consume credentials
from environment-backed or external secret providers and must retain offline mock
coverage in CI.

## Next consolidation milestones

1. Import the tested configuration normalizer, linter, and drift engine behind shared
   finding/result models.
2. Add dry-run rollback planning tied to stored snapshot IDs.
3. Introduce bounded concurrent collection and execution audit records.
4. Add optional Scrapli and NAPALM adapters without making them default dependencies.
5. Version the SQLite schema and publish the package through tagged releases.
