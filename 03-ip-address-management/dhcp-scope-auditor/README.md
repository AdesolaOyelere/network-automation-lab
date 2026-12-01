# DHCP Scope Auditor

> Detects overlapping pools, invalid exclusions, duplicate leases, and exhaustion risk in synthetic DHCP data.

**Category:** `03-ip-address-management` · **Skills:** DHCP, overlap detection, capacity analysis, Python

## Problem

Overlapping DHCP pools can issue conflicting leases, while exclusions and utilization are often miscounted when capacity is assessed manually. Duplicate lease records can further distort the picture.

## Approach

The auditor validates ordered pool boundaries inside each IPv4 network, removes valid exclusions from capacity, deduplicates active leases for utilization, and compares every pool interval for overlap. Risk is evaluated against a configurable threshold. It operates entirely on committed synthetic scope and lease data.

## How to run

```bash
python3 -m pytest
python3 run.py --report
```

## Sample output

The executed audit finds 1 pool overlap, 1 exhaustion risk at 80%, 1 invalid exclusion, and 1 duplicate lease record across 3 scopes.

## What this demonstrates

- Inclusive address-range overlap and boundary validation.
- Exclusion-aware capacity and utilization calculation.
- Stable DHCP findings suitable for automation reports.
