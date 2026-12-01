# Config Rollback Manager

> Previews, applies, and verifies exact configuration rollback against a deterministic mock device.

**Category:** `02-config-management` · **Skills:** rollback safety, unified diff, verification, mock devices

## Problem

A rollback should reveal its impact before execution and prove that the intended snapshot was restored afterward. Blind replacement risks applying the wrong configuration or silently leaving a device in a partial state.

## Approach

The core normalizes configuration text, creates an ordered unified diff, and counts added and removed lines. Dry-run is the default. With `--apply`, the workflow replaces only the in-memory mock device configuration and retrieves it again for exact post-change verification. Unknown snapshots fail before replacement. No real device or network connection is used.

## How to run

```bash
python3 -m pytest
python3 run.py --report
python3 run.py --apply --report
```

## Sample output

The committed dry-run identifies 4 additions and 4 removals; it neither applies nor verifies a change. The full unified diff is committed under `results/`.

## What this demonstrates

- Safe preview-before-apply workflow design.
- Deterministic device-state mutation behind a mock boundary.
- Exact post-rollback verification and failure handling.
