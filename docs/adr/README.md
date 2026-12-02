# Architecture decision register

Source: [plan §3.3](../plan.md). Initial register, not approved ADRs. Owner confirmed the product name, private repository and standalone direction; all implementation choices remain proposed pending G0 review.

- [ ] **PROPOSED** — **ADR-001:** Standalone product; no existing genealogy platform dependency. Confirm workspace/tenant model.
- [ ] **PROPOSED** — **ADR-002:** Modular monolith + separate worker processes. Record measured reasons before splitting services.
- [ ] **PROPOSED** — **ADR-003:** PostgreSQL for graph metadata and job state; binary artifact store for genotypes. Validate recursive queries and indexing against representative graph sizes.
- [ ] **PROPOSED** — **ADR-004:** Select canonical reference assembly (proposed GRCh38) and reference resource manifests. Preserve source-build coordinates, normalize with allele-aware mapping, quarantine ambiguous liftover.
- [ ] **PROPOSED** — **ADR-005:** Use autosomal biallelic SNPs initially; genotype storage schema supports explicit ploidy and extensibility without interpreting other chromosomes as diploid autosomes.
- [ ] **PROPOSED** — **ADR-006:** Engine adapters behind a stable manifest/protocol; upstream implementations retained as baselines; no in-process Python by default.
- [ ] **PROPOSED** — **ADR-007:** Confidence and provenance as first-class data, with separate conservative and research profiles.
- [ ] **PROPOSED** — **ADR-008:** Durable PostgreSQL job orchestration initially, cache keys scoped to workspace and permissions; no distributed job bus until needed.
- [ ] **PROPOSED** — **ADR-009:** Threat model, authentication and encryption; choose key management and retention policy before real data.
- [ ] **PROPOSED** — **ADR-010:** Human-specific inference validation plan and acceptance thresholds; explicitly approve population panels and licenses.
- [ ] **PROPOSED** — **ADR-011:** Source code license, dependency redistribution policy, reference panel terms and private-repository default; owner approval required.
- [ ] **PROPOSED** — **ADR-012:** Export identity and data-use policy. Reconstructed output never represented as a measured commercial test.
- [ ] **PROPOSED** — **ADR-013:** Select graph and chromosome visualization after synthetic prototype and accessibility review.
- [ ] **PROPOSED** — **ADR-014:** Benchmark workload, target hardware, SLOs and performance budget; all targets in §4 are provisional until measured.
- [ ] **PROPOSED** — **ADR-015:** Establish source-of-truth rules for observation sets and dependency invalidation; use immutable data versions, not silent overwrites.

## Decision template
For each ADR create `ADR-NNN-short-name.md` with context, options, evidence, decision, consequences, migration/rollback, status (proposed/accepted/rejected/superseded), date, owner and independent reviewer. Include applicable work packages, test evidence and any dependencies. Do not mark accepted without documented approval.

**G0: BLOCKED** — architecture, license, deployment, validation and privacy reviews outstanding.
