# ADR-006 — Versioned engine adapter protocol

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Genetics methods / platform | Independent science and security | WP-00, WP-03, WP-04, WP-08–WP-13 |

## Context and options

Scientific executables have different input conventions, ambiguity semantics, runtimes and distribution terms. Reproducing a run requires their precise versions and reference files.

An in-process binding reduces copying but shares failures, process privilege and ABI constraints. Reimplementing engines upfront loses an independent baseline. Isolated executables can preserve the upstream reference behavior and report failures explicitly.

## Proposed decision and consequences

Provide a versioned manifest containing workspace and run, input digests, reference/map/catalog, executable and adapter revision, settings, seed and output hashes. Validate normalized outputs in a staging area before atomic publication. Keep AlphaPeel and GIGI/MORGAN experimental until their gates pass. Discover separately installed tools by version and checksum. The core must work independently when any restricted tool is absent. HAPI-RECAP distribution and independent-use boundaries follow ADR-011.

Adapters need bounded scratch, resource limits, cancellation and safe failure summaries. Retain family-specific HAPI phase and one-copy metadata. Record any stochastic tolerance.

## Migration and rollback

Version each decoder alongside its input format. Route new jobs to the prior pinned adapter on regression, then create a fresh run. Historical outputs keep their original labels.

## Evidence and open decision

The plan lists candidate protocols and published methods. Smoke results must come from actual pinned executables. Engine availability, build and license findings belong to the dependency inventory.

Science and security to inspect pinned upstream I/O, licenses and sandbox behavior. Exercise ambiguous HAPI alleles, RECAP IBD orientation, invalid probabilities, cancellation and failed publication.

[Master plan §§3.2, 5.3, 11–12](../plan.md) · [Discovery register](../discovery.md) · [Distribution decision](ADR-011-distribution.md)
