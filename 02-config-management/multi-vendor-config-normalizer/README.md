# Multi-Vendor Config Normalizer

> Parses IOS, EOS, and Junos interface configuration into one shared data model.

**Category:** `02-config-management` · **Skills:** multi-vendor parsing, normalization, data modeling, Python

## Problem

Vendor-specific syntax makes inventory and compliance logic repeat the same work. A normalized representation lets downstream automation reason about hostnames, interfaces, state, descriptions, and addresses consistently.

## Approach

IOS and EOS hierarchical blocks and Junos `set` statements have separate parsers that emit the same JSON schema. Netmasks become CIDR prefixes, quoted descriptions are preserved, interface state is explicit, and unsupported vendors or missing hostnames fail loudly. The committed inputs are synthetic local text; no real equipment is queried.

## How to run

```bash
python3 -m pytest
python3 run.py --report
```

## Sample output

The executed inventory normalizes 3 devices, 6 interfaces, and 6 IPv4 addresses. The complete common model and summary are committed under `results/`.

## What this demonstrates

- Vendor-specific parsing behind a stable normalized schema.
- Address normalization and explicit state modeling.
- Aggregate processing with end-to-end artifact regression tests.
