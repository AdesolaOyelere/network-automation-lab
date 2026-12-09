# Security Policy

## Supported versions

Only the latest tagged NetOps release receives security fixes. The automation catalog
is reference code and is not a supported production distribution.

## Reporting a vulnerability

Please use the repository's **Security** tab to submit a private vulnerability report.
Do not open a public issue for credentials exposure, command injection, unsafe file
handling, database corruption, or another exploitable weakness.

Include the affected version, reproduction steps, expected impact, and any suggested
mitigation. Synthetic data is preferred; never attach real device credentials or a
production inventory.

## Scope

The default platform is offline-first and uses deterministic mock transports. Reports
about future optional real-device adapters should identify the exact adapter and
version. Social engineering and attacks against third-party infrastructure are out of
scope.
