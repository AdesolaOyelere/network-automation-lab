# VLSM Planner

> Places host-count requirements into aligned subnets while preserving pre-reserved address blocks.

**Category:** `03-ip-address-management` · **Skills:** VLSM, capacity planning, reserved space, Python

## Problem

Real address plans rarely start from an empty supernet: infrastructure ranges and prior assignments must remain untouched. A useful planner must size subnets, place them around reservations, and expose the fragmented space left afterward.

## Approach

Requirements are sorted largest-first, converted to prefixes with network and broadcast overhead, then placed into the first aligned free block. Reserved networks are subtracted before placement. Each allocation includes usable capacity and host boundaries, and insufficient space fails with the affected requirement name. This complements the general subnet calculator by focusing on reservation-aware placement.

## How to run

```bash
python3 -m pytest
python3 run.py --report
```

## Sample output

The committed `/21` plan preserves 2 reserved blocks, places 5 requirements using 964 addresses, and leaves 700 addresses across aligned free blocks.

## What this demonstrates

- Largest-first VLSM sizing and deterministic placement.
- Safe planning around existing reserved networks.
- Residual capacity and fragmentation reporting.
