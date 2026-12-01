# IP Allocation Tracker

> Tracks subnet allocations, detects overlap, and derives aligned free blocks inside a parent network.

**Category:** `03-ip-address-management` · **Skills:** IPAM, overlap detection, free-space analysis, Python

## Problem

Address plans become unreliable when allocations overlap or when remaining space is estimated by hand. Operators need both named conflict evidence and reusable CIDR blocks representing the actual free space.

## Approach

The tracker strictly parses aligned IPv4 networks, verifies that every allocation belongs to the parent, compares every named pair for overlap, collapses claimed space, and subtracts it from the parent with `address_exclude`. The output retains aligned CIDR boundaries rather than expanding addresses individually. All sample allocations are synthetic local data.

## How to run

```bash
python3 -m pytest
python3 run.py --report
```

## Sample output

The executed plan checks 5 allocations, identifies 1 overlap pair, and reports 3 free blocks containing 1,792 addresses.

## What this demonstrates

- Correct CIDR containment and pairwise overlap analysis.
- Free-space subtraction with compact aligned network blocks.
- Named, reproducible IPAM conflict evidence.
