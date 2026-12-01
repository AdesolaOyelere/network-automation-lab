# ACL Diff Tool

> Compares ordered ACL rule sets structurally and distinguishes edits, moves, additions, and removals.

**Category:** `02-config-management` · **Skills:** ACL parsing, structural diffing, sequence awareness, Python

## Problem

Plain text diffs cannot tell a resequenced rule from a semantic policy change. Reviewers need to know whether a rule moved, changed meaning, appeared, or disappeared.

## Approach

The parser converts each synthetic IOS-style extended ACL line into a typed rule. The comparator first matches sequence numbers to find unchanged or modified rules, then matches remaining semantic fingerprints to identify moves before classifying additions and removals. Duplicate sequences and malformed rules are rejected. It operates entirely on local files.

## How to run

```bash
python3 -m pytest
python3 run.py --report
```

## Sample output

The executed sample finds 1 modified, 1 moved, 1 removed, and 1 added rule. Structured details and the Markdown summary are committed under `results/`.

## What this demonstrates

- Structural parsing instead of line-oriented comparison.
- Order-aware matching with explicit change classes.
- Deterministic validation of malformed and duplicate input.
