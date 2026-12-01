# VLAN Consistency Checker

> Audits VLAN definitions across a synthetic switch inventory against an expected catalog.

**Category:** `02-config-management` · **Skills:** inventory auditing, VLAN consistency, conflict detection, Python

## Problem

The same VLAN can be missing, unexpectedly present, or named differently across access switches. Those inconsistencies make provisioning and incident diagnosis unreliable.

## Approach

The checker compares every device with an authoritative VLAN ID/name catalog, reports per-device missing, mismatched, and unexpected definitions, and independently exposes cross-device name conflicts. Duplicate IDs are rejected rather than silently overwritten. All inventory data is synthetic and no switches are contacted.

## How to run

```bash
python3 -m pytest
python3 run.py --report
```

## Sample output

Across 3 switches, the sample produces 1 missing VLAN, 1 name mismatch, and 1 unexpected VLAN, including a cross-device conflict for VLAN 20.

## What this demonstrates

- Comparing distributed state with an authoritative catalog.
- Preserving device-level evidence alongside aggregate counts.
- Detecting conflicts that a single-device audit cannot reveal.
