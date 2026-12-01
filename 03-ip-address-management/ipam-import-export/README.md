# IPAM Import Export

> Normalizes strict IPAM records between CSV, JSON, and a constrained YAML representation.

**Category:** `03-ip-address-management` · **Skills:** IPAM, data normalization, CSV/JSON/YAML, validation

## Problem

IPAM migrations often fail because formats disagree about field order, status casing, whitespace, and prefix representation. Silent acceptance of duplicate or misaligned networks makes the resulting inventory unsafe.

## Approach

All three readers feed one validator with an exact four-field schema. It canonicalizes IPv4 and IPv6 prefixes, status values, whitespace, and network sort order while rejecting duplicates, host bits, unknown statuses, and unsupported formats. The intentionally constrained YAML subset quotes every scalar and round-trips without third-party dependencies.

## How to run

```bash
python3 -m pytest
python3 run.py --report
```

## Sample output

The committed CSV produces identical normalized CSV, JSON, and YAML datasets containing 4 records: 3 IPv4 and 1 IPv6, across allocated, available, and reserved states.

## What this demonstrates

- Schema-first normalization across common interchange formats.
- Canonical dual-stack prefix validation and ordering.
- Deterministic round-trip exports with no external packages.
