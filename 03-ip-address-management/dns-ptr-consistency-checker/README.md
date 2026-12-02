# DNS PTR Consistency Checker

> Audits synthetic forward and reverse DNS records for missing, orphaned, ambiguous, and mismatched mappings within a subnet.

**Category:** `03-ip-address-management` · **Skills:** DNS, reverse DNS, consistency auditing, Python

## Problem

Forward and reverse DNS drift makes troubleshooting, logging, and identity-based automation unreliable. A missing PTR is only one failure mode: reverse records can be orphaned, point to the wrong name, or conflict with aliases and multi-address hosts.

## Approach

The checker canonicalizes names by case and trailing dot, builds bidirectional address/name indexes, and audits only records inside an explicitly selected IPv4 subnet. It distinguishes missing PTRs, orphan PTRs, target mismatches, ambiguous forward names, multiple PTR targets, and PTR names whose forward record resolves elsewhere. Out-of-scope records are counted rather than silently mixed into the audit.

All input is synthetic committed JSON. The project performs no live DNS queries and requires no network access.

## How to run

```bash
python3 -m pytest
python3 run.py --report
```

## Sample output

The executed `/28` audit checks 4 forward addresses and 4 PTR addresses. It reports 1 missing PTR, 1 orphan PTR, 1 target mismatch, and 1 ambiguous forward mapping; one forward address and one PTR outside the subnet are explicitly skipped.

## What this demonstrates

- Bidirectional consistency checks rather than one-sided record presence.
- Correct DNS name normalization and subnet-scoped auditing.
- Stable, distinct findings for common forward/reverse drift modes.
