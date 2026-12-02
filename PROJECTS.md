# Projects

The completed catalog of focused, self-contained projects across ten skill areas of
network automation and administration.

**Legend:** ✅ complete

The table below is generated from each project's `meta.json` (run
`python scripts/gen_index.py`). The checklist under it records the completed project set.

<!-- INDEX:TABLE:START -->
| Project | Category | Status | Summary |
|---|---|---|---|
| [Bulk Command Runner](01-device-automation/bulk-command-runner/) | `01-device-automation` | ✅ | Runs one command across a device fleet via a mock transport, extracts a field with regex, and flags devices that drift from an expected baseline value. |
| [ACL Diff Tool](02-config-management/acl-diff-tool/) | `02-config-management` | ✅ | Compare ordered ACL rule sets structurally and classify additions, removals, edits, and moves. |
| [Config Linter](02-config-management/config-linter/) | `02-config-management` | ✅ | Statically inspect IOS-style configuration for duplicate addresses, missing descriptions, and unsafe interface settings. |
| [Config Rollback Manager](02-config-management/config-rollback-manager/) | `02-config-management` | ✅ | Preview, apply, and verify configuration rollback against a deterministic mock device snapshot. |
| [Config Template Renderer](02-config-management/config-template-renderer/) | `02-config-management` | ✅ | Render deterministic IOS-style device configurations from reusable text templates and validated structured JSON data. |
| [Golden Config Drift Detector](02-config-management/golden-config-drift-detector/) | `02-config-management` | ✅ | Compare mocked device running configuration against a golden baseline and report normalized missing, unexpected, and changed configuration. |
| [Multi-Vendor Config Normalizer](02-config-management/multi-vendor-config-normalizer/) | `02-config-management` | ✅ | Parse IOS, Junos, and EOS interface configuration into a shared normalized data model. |
| [VLAN Consistency Checker](02-config-management/vlan-consistency-checker/) | `02-config-management` | ✅ | Audit VLAN definitions across a synthetic switch inventory and report missing and conflicting VLANs. |
| [DHCP Scope Auditor](03-ip-address-management/dhcp-scope-auditor/) | `03-ip-address-management` | ✅ | Detect overlapping DHCP pools, invalid exclusions, and address-exhaustion risk from synthetic lease data. |
| [DNS PTR Consistency Checker](03-ip-address-management/dns-ptr-consistency-checker/) | `03-ip-address-management` | ✅ | Audit synthetic forward and reverse DNS records for missing, orphaned, ambiguous, and mismatched mappings inside a subnet. |
| [IP Allocation Tracker](03-ip-address-management/ip-allocation-tracker/) | `03-ip-address-management` | ✅ | Track subnet allocations, detect overlaps, and identify aligned free address blocks inside a parent network. |
| [IPAM Import Export](03-ip-address-management/ipam-import-export/) | `03-ip-address-management` | ✅ | Normalize IPAM records between CSV, JSON, and a constrained YAML representation with strict validation. |
| [Subnet Calculator](03-ip-address-management/subnet-calculator/) | `03-ip-address-management` | ✅ | CIDR subnet math and a VLSM allocator that carves a supernet into subnets sized to host-count requirements without overlap, allocating largest-first to keep every block naturally aligned. |
| [VLSM Planner](03-ip-address-management/vlsm-planner/) | `03-ip-address-management` | ✅ | Allocate aligned variable-length subnets from a parent network for named host-count requirements. |
| [Config Intent Checker](04-network-validation-testing/config-intent-checker/) | `04-network-validation-testing` | ✅ | Parses hierarchical device config into a structured block model and checks declarative intents against it, with a specific pass/fail reason per check. |
| [Reachability Matrix Tester](04-network-validation-testing/reachability-matrix-tester/) | `04-network-validation-testing` | ✅ | Tests a declared reachability intent matrix against actual ACL evaluation order, reporting violations (intent and policy disagree) and honestly flagging subnet-level queries a rule only partially covers. |
| [ACL Rule Auditor](05-security-compliance/acl-rule-auditor/) | `05-security-compliance` | ✅ | Audit mocked device ACLs for overly permissive, shadowed, and unused rules using structural network and service matching. |
| [Interface Flap Detector](06-monitoring-observability/interface-flap-detector/) | `06-monitoring-observability` | ✅ | Detects flapping interfaces with a real sliding time-window transition counter, plus per-interface uptime percentage over the observed period. |
| [Syslog Severity Triager](06-monitoring-observability/syslog-severity-triager/) | `06-monitoring-observability` | ✅ | Parses Cisco-IOS-style syslog lines into structured records, buckets them by severity, and collapses consecutive repeats (e.g. a flapping interface) into aggregated counts. |
| [Topology Graph Builder](07-topology-discovery/topology-graph-builder/) | `07-topology-discovery` | ✅ | Builds an undirected adjacency graph from LLDP/CDP-style neighbor records, finds isolated components, and locates articulation points (Tarjan's algorithm) that are single points of failure. |
| [Inventory-Driven Task Runner](08-automation-frameworks/inventory-driven-task-runner/) | `08-automation-frameworks` | ✅ | Filters a device inventory by field/tag criteria and runs a task across the filtered set with real bounded thread-pool concurrency, isolating per-device failures. |
| [MAC Address Table Analyzer](09-protocol-analysis/mac-address-table-analyzer/) | `09-protocol-analysis` | ✅ | Parses per-switch MAC address tables and detects MAC flapping — the same MAC address learned on different ports within a short window, a sign of a loop or spoofing. |
| [Routing Table Analyzer](09-protocol-analysis/routing-table-analyzer/) | `09-protocol-analysis` | ✅ | Parses a show-ip-route-style dump, determines which candidate route is actually installed by administrative distance, and flags a missing default route or outlier metrics. |
| [MAC Vendor Lookup](10-tooling/mac-vendor-lookup/) | `10-tooling` | ✅ | Normalizes a MAC address in any common format, extracts its OUI, and looks it up against a small embedded vendor table. |
<!-- INDEX:TABLE:END -->

---

## Completed projects

### 01 · Device Automation

- ✅ `bulk-command-runner` — run a show/config command across many devices, aggregate results

### 02 · Config Management

- ✅ `golden-config-drift-detector` — diff running config against a golden template, flag drift
- ✅ `config-template-renderer` — templating engine for device configs from structured data
- ✅ `config-rollback-manager` — snapshot + rollback with a safe-apply diff preview
- ✅ `acl-diff-tool` — structural diff of ACL rule sets, order-aware
- ✅ `vlan-consistency-checker` — cross-device VLAN definition consistency audit
- ✅ `config-linter` — static checks for common config mistakes (dup IPs, missing descriptions)
- ✅ `multi-vendor-config-normalizer` — parse vendor-specific config into one normalized model

### 03 · IP Address Management

- ✅ `subnet-calculator` — CIDR/VLSM subnetting calculator with a supernet/host-count solver
- ✅ `ip-allocation-tracker` — track subnet allocations, detect overlaps, find free blocks
- ✅ `vlsm-planner` — allocate variable-length subnets to satisfy host-count requirements
- ✅ `dhcp-scope-auditor` — detect DHCP scope overlaps and exhaustion risk
- ✅ `ipam-import-export` — normalize IPAM data between CSV/JSON/YAML formats
- ✅ `dns-ptr-consistency-checker` — forward/reverse DNS consistency audit for a subnet

### 04 · Network Validation & Testing

- ✅ `reachability-matrix-tester` — test expected reachability between subnets against ACL/routing rules
- ✅ `config-intent-checker` — assert a config satisfies a declared intent (e.g. "port X = access vlan Y")

### 05 · Security & Compliance

- ✅ `acl-rule-auditor` — flag overly permissive ACL rules (any-any, unused, shadowed)

### 06 · Monitoring & Observability

- ✅ `syslog-severity-triager` — parse syslog streams, classify severity, dedupe/aggregate repeats
- ✅ `interface-flap-detector` — detect flapping interfaces from a state-change log

### 07 · Topology Discovery

- ✅ `topology-graph-builder` — build a network graph from discovered adjacencies, detect loops/islands

### 08 · Automation Frameworks

- ✅ `inventory-driven-task-runner` — run a task function across a filtered device inventory

### 09 · Protocol & Routing Analysis

- ✅ `routing-table-analyzer` — parse a routing table dump, find suboptimal/missing routes
- ✅ `mac-address-table-analyzer` — parse MAC tables, detect MAC flapping across ports

### 10 · Tooling, CLIs & Mini-Apps

- ✅ `mac-vendor-lookup` — OUI-prefix to vendor lookup CLI from a local table
