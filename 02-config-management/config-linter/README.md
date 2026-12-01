# Config Linter

> Statically checks IOS-style configuration for addressing, documentation, state, and management-plane mistakes.

**Category:** `02-config-management` · **Skills:** static analysis, config parsing, IP validation, Python

## Problem

Simple configuration mistakes such as reused addresses, invalid masks, missing interface descriptions, and plaintext management services are easy to overlook during review.

## Approach

The linter preserves interface context and source line numbers, validates IPv4 addresses with the standard library, tracks duplicate assignments, and evaluates global management settings. Findings have stable rule IDs and error, warning, or informational severity. It only reads local synthetic configuration and never connects to a device.

## How to run

```bash
python3 -m pytest
python3 run.py --report
```

## Sample output

The executed sample returns 3 errors, 1 warning, and 1 informational finding: insecure HTTP, a duplicate address, an invalid mask, a missing description, and implicit interface state.

## What this demonstrates

- Context-aware configuration parsing with actionable line numbers.
- Standard-library address and netmask validation.
- Stable lint rules, severity aggregation, and reproducible reports.
