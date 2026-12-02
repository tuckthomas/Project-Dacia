# ADR-003 — Relational pedigree and genomic artifact storage

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Backend / pedigree | Architecture, storage and QA | WP-00, WP-01, WP-02, WP-04, WP-08 |

## Context and options

Pedigree links and job state need transaction boundaries. A hundred 650,000-locus arrays represent 65 million sample-locus combinations before masks and provenance.

A dedicated graph database would need synchronization with relational consent and jobs. SQL rows per genotype increase indexing and join costs. Relational edges plus immutable block artifacts keep referential integrity and bounded genomic reads independently testable.

## Proposed decision and consequences

Use workspace-scoped PostgreSQL metadata with forward and reverse relationship indexes. Seal one hypothesis and its person revisions per snapshot. Store genotype blocks outside PostgreSQL under workspace-scoped artifact identities.

The draft schema checks that a selected biological graph has at most two parents per child and allows shared ancestors. Only a trusted workspace writer may assemble and seal a snapshot. The prototype grants the same principal both duties. Separating edit and publication rights in the application will require a reviewed grant and service design. Large transitive closures may need a different validation query. SQL and binary data require coordinated publication, backup and restore.

## Migration and rollback

Backfill derived indexes or alternate graph representations from the sealed metadata. Keep a reader for each published artifact version. Verify content digests and references before switching read paths.

## Evidence and open decision

PostgreSQL 17.12 tests exercised draft correction, sealing, workspace isolation and transactional rollback. At 1,000 and 10,000 generated profiles, the depth-four synthetic traversals used the forward unique index and reverse child index. Fixture shape, execution times and concurrency cases appear in the prototype report.

Architecture and QA to review the graph constraints and measure skewed, multi-path and concurrent workloads on the reference hardware. Storage to demonstrate bounded reads, consistent restore and catalog compatibility.

[Master plan §§3.2, 5.1–5.2](../plan.md) · [Discovery register](../discovery.md) · [Pedigree SQL prototype](../../prototypes/pedigree/README.md)
