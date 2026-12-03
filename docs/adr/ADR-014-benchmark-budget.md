# ADR-014 — Reference workloads, hardware and service targets

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Platform / QA | Owner and independent QA | WP-00, WP-01, WP-04, WP-08, WP-16, WP-19 |

## Context and options

Database reads, browser paints, pairwise matching and inference have different workload shapes and competing resource needs on a private node.

A hosted benchmark varies by instance and cache. An owner-selected single-node reference reflects deployment constraints. Repeatable synthetic sizes allow comparisons across machines while preserving hardware details.

## Proposed decision and consequences

Propose 1,000 profiles, 100 arrays of about 650,000 markers and 10 concurrent users; stress separately at 10,000 profiles and 1,000 arrays. Record CPU, RAM, storage, OS/container versions, browser, seed, cold/warm caches, concurrency, measurements and uncertainty.

The candidate p95 ordinary read target is under 300 ms; the candidate initial viewport paint is under one second. Genomic tasks require separate elapsed, CPU, peak RSS, I/O, storage and cancellation budgets. Recovery needs an actual restore exercise.

## Migration and rollback

Version workloads, fixture hashes and acceptance budgets. Rebaseline changes on both old and new workload definitions before changing defaults.

## Evidence and open decision

A local PostgreSQL trial measured depth-four ancestor and descendant queries in generated 1,000- and 10,000-profile trees. The fixture used warm caches and a single operator. No array processing, API latency, concurrency p95 or recovery SLO was measured.

A separate application benchmark measures ten simultaneous reads of the built-in 24-person pedigree through the web proxy and Rust API. It compares an idle worker with a fresh, 22-chromosome AlphaPeel reconstruction of the Olt family on the same deployment. It records latency, throughput, and the worker's resource consumption. Testing the reference population and full array sizes above remains open. [Workload and measurements](../../benchmarks/README.md)

Owner to nominate hardware, concurrent workloads and capacity/recovery budget. QA to reproduce timings and restore tests before assigning an SLO, RPO or RTO.

[Master plan §§4.2, 16–18](../plan.md) · [Discovery register](../discovery.md) · [Pedigree traversal measurements](../../prototypes/pedigree/README.md#traversal-measurements)
