# Ancestral Genome Reconstruction & Genetic Genealogy Platform

**Master implementation specification and agent execution plan**  
**Version:** 1.0 | **Date:** 2026-12-02 | **Status:** Proposed architecture; implementation not started  
**Format:** GitHub-flavored Markdown; designed to serve as an orchestration agent's master backlog and a repository planning document.

> **Mission:** Build an independent, self-hosted genetic genealogy application that maintains a persistent family pedigree, ingests consenting relatives' raw DNA data, discovers shared genetic segments, and incrementally reconstructs ancestral genotypes with auditable confidence and provenance. The platform must be designed around the genetic pedigree rather than retrofitted onto a conventional genealogy system.

## 0. Read this first: execution contract

- [ ] The lead agent reads this entire document before assigning work.
- [ ] Treat every unchecked item as proposed work, not completed functionality. Mark items complete only after acceptance evidence exists.
- [ ] Use the stable work-package IDs (`WP-00` through `WP-20`), requirement IDs (`FR-*`, `NFR-*`), gate IDs (`G0` through `G7`) and architecture decision records (`ADR-*`) in issues, branches, PRs, test reports and agent handoffs.
- [ ] Treat dependencies as prerequisites for **integration**, not necessarily for independent research or interface design. Agents may work concurrently against approved contracts and synthetic fixtures.
- [ ] Do not implement Gramps Web, webtrees, or plugins for either. GEDCOM is an interoperability format, not the internal database or inference model.
- [ ] Do not build an entire genetics engine from scratch before benchmarking the upstream tools. Reuse validated functionality, isolate adapters, and replace only demonstrated bottlenecks or scientific gaps.
- [ ] Do not use actual family DNA, identifying details, or private test files in shared repositories, model prompts, hosted CI, telemetry, public test fixtures or external services. Use synthetic or appropriately licensed research fixtures until the owner grants sample-specific authorization and the security gate is passed.
- [ ] No medical diagnosis, clinical interpretation, automatic paternity adjudication, or undisclosed third-party DNA submission. Initial scope is research-grade genetic genealogy.
- [ ] Never claim 100% reconstruction merely because many markers have been filled, algorithms agree, or a reconstruction was exported. Never convert missing evidence into a fabricated genotype.
- [ ] Confirm all third-party licenses, package versions, binary formats, resource requirements and redistribution rights against pinned upstream revisions before implementation or release. Links in §22 are starting points, not a lockfile.
- [ ] Keep an explicit record of assumptions, disputed design decisions and blocked work. The lead agent must obtain owner approval for material scope, privacy, publication, licensing or irreversible data changes.

### 0.1 Definition of done (applies to every work package)

- [ ] Requirement traceability and scope are documented.
- [ ] Implementation is committed on a reviewable branch with tests and migration notes, if applicable.
- [ ] Automated tests pass, including relevant negative and permission cases.
- [ ] Public interfaces, data contracts, failure handling and operational instructions are documented.
- [ ] A reviewer other than the implementing agent checks the change against the acceptance criteria.
- [ ] Any benchmark or scientific result records inputs, seeds, dependency revisions, configuration, denominator and uncertainty; actual results are distinguished from illustrative targets.
- [ ] No secrets, real genotypes or personal identifiers are introduced into source control or logs.
- [ ] The lead agent records the evidence, marks the task complete, merges it, and updates downstream dependency status.

### 0.2 Document conventions

`MUST` denotes a release requirement; `SHOULD` denotes a default engineering preference; `MAY` denotes an optional improvement. P0 is required for the first applicable release, P1 follows the baseline, and P2 is research or expansion. Proposed numerical thresholds are provisional engineering or research gates, not measured results. This is a single-node-first specification, not a commitment to a particular cloud provider, commercial business model, product name or software license.

## 1. Product scope and use cases

### 1.1 Primary use cases

- [ ] **UC-01:** Create/import a family tree, including deceased and untested persons, assign stable identities, record sources, and distinguish biological from adoptive/social relationships.
- [ ] **UC-02:** Upload and retain raw DNA samples from authorized family members; associate multiple tests with the same person without overwriting the original evidence.
- [ ] **UC-03:** Normalize consumer genotype files across providers, chip versions, genome builds and allele conventions; review conflicts and quality-control findings.
- [ ] **UC-04:** Identify shared autosomal IBD (identity by descent) segments, compare genetic relationships with pedigree hypotheses, and visualize maternal/paternal evidence.
- [ ] **UC-05:** Select any deceased ancestor as a reconstruction target; determine relevant tested descendants, collateral relatives and spouses; create an immutable analysis snapshot.
- [ ] **UC-06:** Infer ancestral alleles, diploid genotypes, parent-of-origin and phased haplotypes where supported; report missing and ambiguous states instead of guessing.
- [ ] **UC-07:** Save reconstruction projects, run history, evidence, settings, metrics and outputs. Add newly available DNA tests and compare a new run with the prior run.
- [ ] **UC-08:** Match a reconstructed ancestor against authorized local samples; determine whether additional reliable shared segments and genealogical hypotheses emerge.
- [ ] **UC-09:** Recommend which eligible, untested relative would provide the greatest expected marginal information for a selected ancestor.
- [ ] **UC-10:** Export research artifacts (BCF/VCF, provenance, reports, optional labeled research genotype text), and optionally use external matching platforms only if their current rules permit such data.

### 1.2 Release boundaries

| Release | Included | Explicitly deferred |
|---|---|---|
| R0 Foundation | Self-hosted runtime, authenticated workspace, native tree, synthetic fixtures | Real DNA processing |
| R1 Genetic workspace | Authorized upload, normalization, QC, genotype store, local IBD, chromosome browser | Claims of ancestral reconstruction accuracy |
| R2 Nuclear reconstruction | HAPI2/RECAP adapters, evidence attribution, run versioning, masked-truth validation | General pedigree-wide optimization, production inference of untransmitted alleles |
| R3 Multigenerational research | AlphaPeel and GIGI pilots, extended pedigree inference, calibrated consensus | Unvalidated default human inference |
| R4 Research-grade platform | Validated outputs, matching, test prioritization, privacy lifecycle, polished UX | Clinical interpretation, public database, universal whole-genome reconstruction |

- [ ] Keep autosomal, biallelic SNP-array analysis as the P0 science scope.
- [ ] P1/P2: support X non-PAR, X/Y PAR, Y, mitochondrial DNA, indels, multiallelic sites, structural variants, sequencing reads, rare variant imputation and population-scale matching only via separately validated models.
- [ ] No public relative-discovery network, scraping Ancestry, credential automation, or automated file uploads to testing platforms in the MVP.
- [ ] Maintain neutral terminology: a genetic relationship hypothesis is not equivalent to a verified historical relationship.

### 1.3 Initial family pilot (owner's stated facts)

The initial research target is the owner's deceased grandmother. Her family provides a useful multigenerational test case, but no raw genotypes were supplied in the planning conversation.

| Evidence source | Stated availability | Intended use |
|---|---|---|
| Grandmother's 11 children | Three directly tested; eight not directly represented by their own tests | Joint sibling phasing, reconstruction and inherited allele coverage |
| Grandchildren of untested children | Some have tests; exact counts and branch distribution unspecified | Additional transmitted DNA; reconstruct or constrain untested parents |
| One of the eight untested children | Never had children | No descendant DNA can be obtained through this branch |
| Other untested child branches | Some descendants have not tested | Track candidate tests; do not assume present |
| Grandmother's two siblings who reached adulthood | Descendants of both have DNA on Ancestry; permissions/raw files not yet established | Maternal attribution; probabilistic collateral evidence |
| Grandfather's siblings' descendants | Potential reference samples discussed; actual inventory not established | Paternal attribution; negative/contrast evidence for grandmother |
| Other biological parents of grandchildren | Unknown | Optional segregation and phasing anchors |
| Grandfather's own DNA | Not supplied; treat as unavailable until confirmed | If obtained, substantially simplify attribution |

- [ ] Build a synthetic analog with eleven children, three observed siblings, one childless branch, unequal grandchild availability and two collateral grandmother-side branches.
- [ ] Do not assume all eleven are genetically verified full siblings; encode the reported relationships as hypotheses and resolve inconsistencies privately.
- [ ] Obtain inventory of actual authorized files and pedigree paths before attempting a real reconstruction. Ancestry match presence alone is not raw genotype availability.
- [ ] Record family branch by person ID, not a guessed equal distribution. Allow unknown relationships and sample status.
- [ ] Evaluate grandmother and grandfather separately even if the same analysis reconstructs both. Keep their labels unresolved wherever evidence cannot assign them.
- [ ] Masking tests for the synthetic analog must withhold both grandparents and must not use their hidden truth in phasing, reference tuning or inference.

## 2. Scientific model and design constraints

### 2.1 Concepts the platform must distinguish

- **Observed genotype:** allele call directly reported by a test provider (after normalization and QC), not inherently error-free.
- **Reconstructed allele:** a particular ancestral allele inferred through an identified inheritance path. A locus may have one recovered copy without the other.
- **Diploid genotype:** the unordered pair of alleles at an autosomal locus. Complete diploid reconstruction requires evidence about both copies or a supported homozygous call.
- **Haplotype:** ordered alleles on one chromosome copy. An unphased genotype may be known even when phase is unknown.
- **Parent-of-origin:** assignment of a haplotype or block to a named biological parent; this is separate from phase and genotype accuracy.
- **IBD versus IBS:** IBD is shared through a common ancestor; IBS (identical by state) is merely matching alleles. Neither exact short matches nor one cM statistic alone proves a genealogical path.
- **Imputed genotype:** a statistical estimate, possibly informed by reference haplotypes or collateral relatives, not direct observation of an ancestor.
- **Unresolved/conflict:** not enough evidence, competing attributions, incompatible samples, or engine disagreement. Such loci must be representable without fabricated calls.

### 2.2 Theoretical inherited allele-copy coverage

For a fixed autosomal allele copy in an ancestor, each directly tested biological child receives it with probability 1/2. If an untested child has `k` directly tested children, the probability that the original allele copy is absent from all of them is `1/2 + (1/2)^(k+1)`. This accounts for the shared intermediate parent; grandchildren from the same branch are not independent draws from the grandparent.

For `d` directly tested children and `m` untested child branches with `k_i` tested grandchildren, the expected allele-copy coverage is:

```text
C = 1 - 2^(-d) * product_i [0.5 + 0.5 * 2^(-k_i)]
```

An untested or childless branch contributes a factor of 1. Grandchildren of already-tested children do not increase coverage of alleles inherited through that child, although they can help resolve phase and QC. This simplified model assumes independent meioses across child branches, known biological parentage, complete observation of inherited alleles and no assay limitations. It is not a genotype completeness or accuracy estimate.

| Example | Expected allele-copy coverage |
|---|---:|
| Three tested children, no additional grandchildren | 87.5000% |
| Three children + one grandchild of an untested child | 90.6250% |
| Three children + two grandchildren in the same untested branch | 92.1875% |
| Three children + two grandchildren in distinct untested branches | 92.96875% |
| All eleven children directly tested (hypothetical only) | 99.95117% |

- [ ] Implement analytical expected coverage and verify examples above by unit test.
- [ ] Calculate empirical supported coverage separately using actual marker, phase and IBD data.
- [ ] Do not apply the autosomal formula to X, Y or mtDNA.
- [ ] For more complicated pedigrees, simulate transmissions or use a segregation model; account for dependence in repeated paths, pedigree collapse, identical twins and consanguinity.
- [ ] Model a missing allele explicitly: knowledge of A does not imply AA. In particular, a relative's A/G genotype does not establish the target's G allele unless its transmission or statistical evidence supports that inference.
- [ ] Collateral relatives can increase attribution power and improve estimates of missing haplotypes; they cannot prove that an untransmitted allele was carried by the target solely because they carry it.

### 2.3 Reconstruction strategy

Use a staged approach with independently evaluated engines. HAPI2 is a nuclear-family phasing baseline; HAPI-RECAP combines that output with IBD and recombination evidence for parental assignment [S1–S3]. AlphaPeel is a pedigree-wide research candidate, not a prevalidated human consumer-array solution [S4–S5]. GIGI is a human pedigree imputation comparator [S6–S7].

- [ ] Stage A: derive Mendelian constraints and quality masks from observed samples.
- [ ] Stage B: call IBD among observed and eligible reconstructed haplotypes using a validated detector and genetic map.
- [ ] Stage C: phase nuclear families with HAPI2; retain ambiguity and family context. Do not assume its independently phased nuclear families yield one consistent global phase.
- [ ] Stage D: attribute candidate parental blocks using HAPI-RECAP and reliably single-side collateral relatives; retain ambiguous or contradictory regions.
- [ ] Stage E: infer extended pedigree genotypes using AlphaPeel/GIGI adapters with explicit segregation, recombination, observation error and founder priors.
- [ ] Stage F: calibrate and reconcile evidence. Do not multiply posteriors or treat engines that share genotype inputs as independent observations.
- [ ] Stage G: produce conservative calls, optional research imputation, per-marker/block provenance, and a report explaining what cannot be recovered.
- [ ] Stage H: match high-confidence reconstructed segments; compare against directly observed relatives and withheld controls.

### 2.4 Formal inference requirements

Let `G_i,l` be an individual's genotype at locus `l`, `H_i,l` its two latent allele copies, `Z_e,l` a segregation state for a biological transmission edge, `O_s,l` an observed call for sample `s`, and `r_e,l` the genetic-map recombination probability between adjacent loci for that edge.

A proposed pedigree model factors the joint distribution into founder haplotype priors, segregation transitions, Mendelian transmission constraints and genotype observation likelihoods. IBD constraints are derived evidence, potentially from the same raw samples, and must not be naively counted twice. Inference may use exact or approximate peeling, hidden Markov models, MCMC, or a combination; implementation must document approximation and convergence diagnostics.

- [ ] Model hard Mendelian constraints only when inputs and biological links are sufficiently reliable. Treat plausible assay errors or uncertain parentage as explicit uncertainty, not mandatory edits.
- [ ] Derive recombination transition probabilities from appropriate genetic distances and an explicitly documented mapping function; distinguish physical base pairs from cM and Morgans.
- [ ] Retain a genotype likelihood or calibrated posterior `P(G=0,1,2 | evidence)` when available; probabilities must sum to one within declared tolerance. Do not manufacture probability estimates for engines that emit only calls.
- [ ] Store missing, one-copy, unphased, phased and parent-unassigned states separately.
- [ ] Model founder allele frequency and LD priors as optional evidence, not replacements for observed inherited alleles. Validate reference-panel population fit; document licensing and ascertainment bias.
- [ ] Assess endogamy, related spouses, pedigree loops and multi-path relatives before single-side attribution. Exclude ambiguous relatives from RECAP anchors unless validated handling is available.
- [ ] Treat sample identity/biological relationship hypotheses as separate versioned inputs. No silent family-tree edits from genetic output.

## 3. Architecture and engineering decisions

### 3.1 System context

```mermaid
flowchart TD
    U[Authorized researcher] --> FE[React TypeScript Vite frontend]
    FE --> API[Rust Axum API / modular monolith]
    API --> DB[(PostgreSQL: genealogy, authorization, metadata, jobs)]
    API --> OBJ[(Encrypted genomic artifact store)]
    API --> JOB[Persistent job orchestrator]
    JOB --> W[Isolated worker processes / pinned images]
    W --> N[snps / PLINK2 / bcftools]
    W --> P[HAPI2 / phasing / IBD]
    W --> R[HAPI-RECAP]
    W --> A[AlphaPeel / GIGI research adapters]
    W --> X[Native Rust kernels / evidence reconciliation]
    W --> OBJ
    W --> DB
    API --> FE
```

### 3.2 Stack defaults

| Layer | Proposed default | Rationale / alternative checkpoint |
|---|---|---|
| API | Rust, Axum, Tokio | Typed contracts, concurrency, efficient binary IO; benchmark actual bottlenecks |
| DB access | SQLx; PostgreSQL | Transactional integrity, recursive relationship queries, durable job metadata |
| Genomic artifacts | Local encrypted filesystem; object-store abstraction | Content-addressed immutable files; S3-compatible adapter optional after baseline |
| Formats | VCF/BCF, PLINK BED/BIM/FAM, optional PGEN, Parquet | Interop; compressed genotype blocks; avoid relational row-per-call design |
| Analytics | DuckDB/Parquet when justified | Read-heavy offline reports; not a replacement for transactional DB |
| Native computation | Rust, Rayon, portable SIMD/intrinsics only when benchmarked | Fast genotype comparisons and block operations; scalar reference implementation first |
| Genetics engines | Version-pinned executable/container adapters | Keep scientific engines independent of HTTP request lifetime; Python via isolated worker first; PyO3 optional only after profiling |
| Frontend | React, TypeScript, Vite | Modular modern SPA; generated API types |
| Components | Tailwind CSS, shadcn/ui | Accessible, consistent components; no framework lock-in for domain model |
| State | TanStack Query for server state; Zustand for UI-only state | Avoid duplicate sources of truth |
| Pedigree renderer | Cytoscape.js initially; evaluate layout alternatives | Support multiple relationships, virtualization and bounded graph rendering |
| Chromosome renderer | Canvas 2D initially; WebGL if justified | Multiscale tracks; accessible tabular alternative |
| Deployment | Docker Compose, private local networking | API, DB, job worker and frontend; no Kubernetes or mandatory external broker for initial release |

### 3.3 ADR register

- [ ] **ADR-001:** Standalone product; no existing genealogy platform dependency. Confirm workspace/tenant model.
- [ ] **ADR-002:** Modular monolith + separate worker processes. Record measured reasons before splitting services.
- [ ] **ADR-003:** PostgreSQL for graph metadata and job state; binary artifact store for genotypes. Validate recursive queries and indexing against representative graph sizes.
- [ ] **ADR-004:** Select canonical reference assembly (proposed GRCh38) and reference resource manifests. Preserve source-build coordinates, normalize with allele-aware mapping, quarantine ambiguous liftover.
- [ ] **ADR-005:** Use autosomal biallelic SNPs initially; genotype storage schema supports explicit ploidy and extensibility without interpreting other chromosomes as diploid autosomes.
- [ ] **ADR-006:** Engine adapters behind a stable manifest/protocol; upstream implementations retained as baselines; no in-process Python by default.
- [ ] **ADR-007:** Confidence and provenance as first-class data, with separate conservative and research profiles.
- [ ] **ADR-008:** Durable PostgreSQL job orchestration initially, cache keys scoped to workspace and permissions; no distributed job bus until needed.
- [ ] **ADR-009:** Threat model, authentication and encryption; choose key management and retention policy before real data.
- [ ] **ADR-010:** Human-specific inference validation plan and acceptance thresholds; explicitly approve population panels and licenses.
- [ ] **ADR-011:** Source code license, dependency redistribution policy, reference panel terms and private-repository default; owner approval required.
- [ ] **ADR-012:** Export identity and data-use policy. Reconstructed output never represented as a measured commercial test.
- [ ] **ADR-013:** Select graph and chromosome visualization after synthetic prototype and accessibility review.
- [ ] **ADR-014:** Benchmark workload, target hardware, SLOs and performance budget; all targets in §4 are provisional until measured.
- [ ] **ADR-015:** Establish source-of-truth rules for observation sets and dependency invalidation; use immutable data versions, not silent overwrites.

### 3.4 Suggested repository layout

```text
ancestral-genome-platform/
  README.md                   # setup, scope, and links
  AGENTS.md                   # agent boundaries and review policy
  docs/
    plan.md                   # this master checklist
    adr/                      # numbered ADRs
    science/                  # models, validation, metric definitions
    contracts/                # API and artifact schema specifications
    security/                 # threat model, data lifecycle
    operations/               # deployment, backup, recovery
  apps/
    api/                      # Axum application composition
    web/                      # React/Vite SPA
    worker/                   # durable queue consumer / process sandbox
  crates/
    domain/                   # person, pedigree, evidence, genotype metadata
    persistence/              # SQLx repositories, transaction boundaries
    authz/                    # policy and access checks
    pedigree/                 # graph traversal and biological projection
    genotype-io/              # reader/writer, normalized artifact schemas
    genotype-core/            # reference and optimized kernels
    genetic-maps/             # coordinate/cM lookup
    ibd/                      # matching interfaces and post-processing
    inference/                # engine-neutral types and reconciliation
    orchestration/            # jobs, manifests, cache and invalidation
    reports/                  # metrics and export manifests
  engines/
    adapters/                 # pinned wrapper code and contracts
      snps/ plink/ bcftools/ hapi2/ recap/ alphapeel/ gigi/ ibd/
    images/                   # reproducible build definitions, no genomic files
  migrations/                 # SQL migrations
  api/openapi.yaml             # generated/checked API contract
  schemas/                    # artifact manifest JSON Schemas
  fixtures/synthetic/         # generated, non-identifying data and seeds
  tests/                      # integration, e2e, security, scientific tests
  benchmarks/                 # hardware/run specifications and aggregate outputs
  infra/                      # Compose, TLS configuration examples
  scripts/                    # local build, test, backup/restore helpers
```

- [ ] Adopt consistent module ownership; forbid direct domain mutations outside domain service transactions.
- [ ] Commit lockfiles, checksums, reference manifests and container image digests. Store actual genotype files outside the repo.
- [ ] Use shared JSON schemas and contract tests for engine adapters and frontend clients.

## 4. Requirements and measurable nonfunctional targets

### 4.1 Functional requirements register

| ID | Priority | Requirement | Owner work package |
|---|---|---|---|
| FR-01 | P0 | Native tree with typed, sourced, versioned relationships and GEDCOM interoperability | WP-02 |
| FR-02 | P0 | Secure sample upload, owner assignment, consent, immutable original artifact | WP-03, WP-05 |
| FR-03 | P0 | Normalize supported consumer files with reference build/allele QC | WP-05 |
| FR-04 | P0 | Compact indexed genomic storage and reproducible interoperability | WP-04 |
| FR-05 | P0 | Pedigree traversal, eligibility and relationship QC | WP-02, WP-06 |
| FR-06 | P0 | IBD segments with physical/genetic coordinates, QC and ancestry hypotheses | WP-07 |
| FR-07 | P0 | Versioned reconstruction projects, durable jobs, manifests, reports | WP-08 |
| FR-08 | P0 | Nuclear-family phasing and parental assignment (including unresolved blocks) | WP-09, WP-10 |
| FR-09 | P1 | Extended pedigree inference with probability and provenance | WP-11, WP-12, WP-13 |
| FR-10 | P0 | Calibrated confidence and scientific holdout validation | WP-13, WP-14 |
| FR-11 | P0 | Modern pedigree, sample, project and chromosome workspaces | WP-15, WP-16 |
| FR-12 | P1 | Reconstructed ancestor matching and testing prioritization | WP-17 |
| FR-13 | P0 | Authorized, explicitly labeled research exports and reproducibility | WP-18 |
| FR-14 | P0 | Backup, restore, deletion, audit and secure deployment | WP-03, WP-19 |
| FR-15 | P0 | Complete end-to-end acceptance and controlled family pilot | WP-20 |

### 4.2 Nonfunctional requirements

- [ ] **NFR-01 Confidentiality:** encryption in transit and at rest, private default, per-sample permission checks across API, queue, artifacts, cache and export. Zero unauthorized cross-workspace access in acceptance tests.
- [ ] **NFR-02 Integrity:** content hashes; immutable source and reconstruction versions; transactional metadata; verified checksums after restore.
- [ ] **NFR-03 Reproducibility:** same input snapshot, resource versions, seed, engine version and configuration reproduce the documented result within an approved tolerance. Record nondeterminism where unavoidable.
- [ ] **NFR-04 Responsiveness:** provisional p95 under 300 ms for ordinary paginated metadata reads on the agreed single-node workload; chromosome viewport initial paint under 1 s on reference browser fixture. Excludes genomic background jobs. Measure before adoption.
- [ ] **NFR-05 Scale:** establish initial test sizes of 1,000 tree profiles, 100 authorized arrays (~650k loci each), and 10 concurrent users; separately stress 10,000 profiles/1,000 arrays. These are synthetic benchmark scenarios, not actual capacity commitments.
- [ ] **NFR-06 Resource control:** bounded memory, disk and CPU per task; jobs with large inputs cannot monopolize the node; queue has backpressure and cancellation. Benchmark elapsed time, CPU, peak RSS, IO, intermediate bytes and cold/warm cache behavior.
- [ ] **NFR-07 Resilience:** worker restart and API restart preserve job state; duplicate deliveries do not create conflicting canonical outputs; incomplete artifacts never publish.
- [ ] **NFR-08 Accessibility:** WCAG 2.2 AA design target; keyboard navigation, non-color-only confidence states, screen-reader labels and table alternatives to graphs. Test manually and with automated tools.
- [ ] **NFR-09 Maintainability:** strict linting, typed APIs, integration tests and modular boundaries; no secret-dependent builds.
- [ ] **NFR-10 Portability:** Compose deployment documented for supported Linux target; development support for other OS via containers; native architecture compatibility evaluated for upstream binaries.
- [ ] **NFR-11 Auditability:** sensitive actions, sample permissions, analysis snapshots and export events recorded without dumping DNA or identities into operational logs.
- [ ] **NFR-12 Scientific honesty:** measured and inferred loci always distinguishable; denominators and thresholds visible; no clinical claims; no unsupported genome-wide identity guarantee.

## 5. Data model and genomic storage contracts

### 5.1 Relational schema (proposed)

All workspace-owned entities include `workspace_id`; use UUIDs or another approved stable opaque ID scheme. Time in UTC. Apply FK integrity, unique constraints, row-level authorization as defense in depth, versioned writes and audit fields. Separate personally identifying fields from opaque worker-facing identifiers.

| Table / entity | Key fields / purpose |
|---|---|
| `workspaces`, `users`, `memberships` | tenant, owner/researcher/viewer roles, status |
| `persons` | stable ID, display name, privacy/living status, profile revision |
| `person_events` | event type, date precision/range, place, citation |
| `relationships` | parent/child IDs, biological/adoptive/social/unknown type, lineage hypothesis, status, revision |
| `sources`, `citations` | documents, references, reliability and cited facts |
| `consent_records` | sample/person, authorized actor, permitted purposes, restrictions, revocation, effective dates |
| `dna_samples` | person ID, provider, array/chip version, source build, raw artifact hash, QC status, sample revision |
| `artifacts` | storage key, hash, size, type, encryption key reference, content format version, retention policy |
| `reference_resources` | assembly, FASTA, chain, maps, allele frequency panel, checksum, source/license |
| `marker_catalogs`, `marker_catalog_versions` | immutable ordered variant key list, build, allele convention, hash |
| `genotype_datasets` | person/sample/project/run, measured/reconstructed kind, catalog, artifact IDs, mask/probability metadata, version |
| `qc_reports` | call rates, overlap, mismatch counts, Mendelian inconsistencies, exclusions |
| `pedigree_snapshots` | versioned graph projection, relationship assumptions, included persons and sample versions |
| `ibd_runs`, `ibd_segments` | sample/dataset pairs, chr, interval, cM, algorithm parameters, segment type/quality, haplotype IDs, run |
| `haplotype_blocks` | sample/target, chr interval, phase set, parent attribution, mask, uncertainty, run |
| `reconstruction_projects` | target person, owner, status, settings template, current approved run pointer |
| `reconstruction_runs` | immutable input snapshot, configs, engine versions, validation state, manifest, output references |
| `evidence_links` | target dataset block/locus range, evidence class, source artifact/segment, inference rule, conflict state |
| `jobs`, `job_attempts`, `job_dependencies` | state, lease, retries, priority, checkpoint, idempotency key, failure code |
| `validation_runs`, `validation_metrics` | fixture cohort, masked subjects, denominators, stratified metrics, gate state |
| `export_records` | dataset version, format, confidence policy, requester, restrictions, hash |
| `audit_events` | actor, purpose, operation, opaque resource IDs, policy decision, timestamp |

- [ ] Create indexes on `(workspace_id, person_id)`, relationship direction, run/target, job state/available time, and IBD pair/chromosome interval as query plans justify.
- [ ] Prevent self-parent edges and cycles in the approved directed biological ancestry graph; allow valid pedigree collapse (shared ancestors) without interpreting it as a cycle.
- [ ] Represent biological edge uncertainty and alternate hypotheses without using them as simultaneous certain parents. Check effective parent count in each selected hypothesis.
- [ ] Avoid deleting historical identities simply because GEDCOM reimport IDs change; preserve external ID mappings and merge review.
- [ ] No SNP-per-person SQL table. Store block/locus evidence in indexed artifact tables or compressed files; keep only summaries and reference indexes in PostgreSQL.
- [ ] Store consent scope per sample and use effective authorization on all derived artifacts; revocation invalidates affected future operations, cached products and downstream exports as policy requires.

### 5.2 Marker and genotype representation

Canonical variant key: assembly + chromosome + one-based position + reference allele + alternate allele (normalized and validated). rsID is an optional annotation, not the unique coordinate or sole mapping key. Internal interval convention proposed zero-based half-open `[start, end)`; convert at VCF/BED/other boundaries and test off-by-one behavior.

For biallelic, diploid unphased calls, use an **internal** two-bit code `00=0/0, 01=0/1, 10=1/1, 11=missing`; this is not a claim that PLINK BED uses the same code. Explicitly convert between encodings.

At 650,000 sites, a two-bit genotype array is 162,500 bytes (~158.7 KiB) per sample, excluding catalog, missing/partial-copy masks, phase, quality, probabilities and other overhead. A dense 100-sample array is ~15.5 MiB for calls alone. Never present this as the full storage budget.

- [ ] Store immutable catalog versions and sample-index mappings with hashes; detect incompatible ordering before comparison.
- [ ] Use chunked chromosome/block layout; evaluate sample-major vs marker-major copies or transposed cache for pairwise and sitewise algorithms.
- [ ] Represent ploidy separately; reject unsupported variants or route through explicit model; no truncation of alternate alleles.
- [ ] Store partial-copy state/known allele mask independently from diploid calls. Handle missing phase, phase set IDs and unresolved orientation.
- [ ] For imputed calls retain normalized probabilities `GP`, dosage (`DS`) only where justified, quality and calibration policy. Use float32 or validated quantization; test rounding and normalization.
- [ ] Preserve original calls and QC mask; derived call changes require provenance. No hidden mutation on normalization or merging.
- [ ] Use BCF/VCF for interchange; PLINK binary files for engine-specific input; Parquet for analytical tables and evidence metadata; indexed native blocks when measured benefits justify them.
- [ ] Require artifact header magic/version, assembly/catalog hash, coordinate convention, sample count, block index, codec, checksum and byte order. Fuzz malformed headers and offsets.

### 5.3 Proposed artifact/engine manifest

```json
{
  "schema_version": "1.0",
  "run_id": "opaque-run-id",
  "workspace_id": "opaque-workspace-id",
  "target_person_ids": ["opaque-person-id"],
  "pedigree_snapshot_hash": "sha256:<digest>",
  "inputs": [{"artifact_id":"opaque-id","sha256":"<digest>","kind":"normalized_genotypes"}],
  "references": {"assembly":"GRCh38","marker_catalog_hash":"<digest>","map_hash":"<digest>"},
  "engine": {"name":"hapi2","revision":"<pinned-commit>","image_digest":"sha256:<digest>","adapter_version":"<version>"},
  "parameters": {},
  "seed": 42,
  "output_schema_version": "1.0",
  "outputs": [],
  "warnings": [],
  "status": "pending"
}
```

- [ ] Version and validate manifest using JSON Schema; required fields differ by stage but no implicit mutable defaults.
- [ ] Canonicalize JSON and sort unordered input sets for deterministic hashes; include parameter, adapter, reference and permission scope changes in identity.
- [ ] Record commands with sanitized paths and opaque sample IDs, stdout/stderr summaries, exit status, runtime, peak memory, input/output hashes, warnings, coverage and denominators.
- [ ] Maintain separate reproducibility manifest and restricted identity mapping. Never include raw genomic data in queue messages or general logs.

## 6. Application and API contracts

Use versioned REST/JSON endpoints, OpenAPI, generated TypeScript client, authorization at service boundary, pagination, explicit error codes and transactional writes. Long-running genetic jobs return `202 Accepted` with a job/run ID; no synchronous reconstruction in HTTP handlers. Proposed routes, subject to ADR review:

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/workspaces/{id}/persons` | paginated people and filters |
| `POST /api/v1/workspaces/{id}/persons` | create person |
| `GET /api/v1/persons/{id}/pedigree?depth=...` | bounded graph projection |
| `POST /api/v1/relationships` | typed sourced relationship proposal |
| `POST /api/v1/gedcom/imports` | staged import preview and apply workflow |
| `POST /api/v1/samples/uploads` | initiate authorized upload |
| `POST /api/v1/samples/{id}/finalize` | verify digest, finalize and queue QC |
| `GET /api/v1/samples/{id}/qc` | authorized QC report |
| `GET /api/v1/persons/{id}/samples` | sample metadata and permissions |
| `POST /api/v1/matching/runs` | pairwise or scoped matching run |
| `GET /api/v1/matching/runs/{id}/segments` | indexed segment results |
| `POST /api/v1/reconstruction/projects` | create persistent target project |
| `GET /api/v1/reconstruction/projects/{id}/candidates` | eligible relatives and rationale |
| `POST /api/v1/reconstruction/projects/{id}/runs` | validate snapshot, configure and enqueue run |
| `GET /api/v1/reconstruction/runs/{id}` | progress, quality metrics, warnings |
| `GET /api/v1/reconstruction/runs/{id}/chromosomes/{chr}` | interval/zoom-limited tracks |
| `GET /api/v1/reconstruction/runs/{id}/evidence` | scoped locus/block evidence |
| `GET /api/v1/reconstruction/projects/{id}/compare?base=...&candidate=...` | version diff |
| `POST /api/v1/reconstruction/projects/{id}/testing-scenarios` | expected information gain simulation |
| `POST /api/v1/exports` | authorize and create labeled research artifact |
| `GET /api/v1/jobs/{id}` / `POST .../{id}/cancel` | job status/cancellation |
| `GET /api/v1/jobs/{id}/events` | SSE progress events, optional polling fallback |

- [ ] Use idempotency keys for create/run/finalize operations. ETags/revision conflict checks for mutable profile edits.
- [ ] Validate UUIDs, intervals, supported assembly, pagination caps, request size and allowed content types; reject malformed uploads and expensive unbounded queries.
- [ ] Standard error envelope: `code`, safe `message`, `request_id`, `retryable`, and non-sensitive validation details. Do not return engine stack traces or raw DNA.
- [ ] Define consistent coordinate conversion and null/unknown semantics for API and UI.
- [ ] Require explicit permission for raw data, matching, reconstruction, export and administration; metadata visibility alone never implies genotype access.
- [ ] Provide OpenAPI and compatibility checks before frontend or adapter consumers integrate.

## 7. Agent organization and execution protocol

### 7.1 Roles and ownership

| Role | Primary responsibility | Required independent reviewer |
|---|---|---|
| Lead/orchestrator | dependencies, decisions, scope, merge order, checkpoints | owner / architecture reviewer |
| Architecture/backend agent | Rust API, database, domain services | security + integration agent |
| Pedigree agent | biological graph, import/export, relationship QC | science + backend agents |
| Genotype/storage agent | normalization, catalog, binary data, performance | science + backend agents |
| Genetics methods agent | HAPI2, RECAP, IBD, extended inference | independent science validation agent |
| Science validation agent | synthetic truth, masked studies, calibration, metrics | lead + genetics reviewer |
| Frontend agent | tree, genome browser, workflows, accessibility | UX + backend agents |
| Security/platform agent | threat model, isolation, deployment, backup | backend + lead reviewers |
| QA/integration agent | test matrix, E2E, failures, releases | lead reviewer |

A single agent may fill multiple roles if necessary, but must not self-approve its scientific claims or security-critical changes. If independent review is unavailable, mark the gate blocked rather than fabricating reviewer approval.

### 7.2 Assignment template (copy into each task issue)

```yaml
work_package: WP-XX
subtask: WP-XX.Y
requirements: [FR-XX, NFR-XX]
owner_role: assigned-agent
reviewer_role: independent-agent
priority: P0
status: ready # blocked | in_progress | review | done
prerequisites: []
allowed_paths: []
inputs: [] # contracts, synthetic fixtures, pinned docs
outputs: [] # code, tests, reports, ADRs
acceptance_tests: []
security_constraints: []
open_questions: []
stop_conditions: []
```

### 7.3 Agent handoff template

```markdown
## WP-XX.Y handoff
- Status / commit / PR:
- Implemented requirements:
- Changed files and migrations:
- Contract changes and compatibility:
- Commands executed and test results:
- Scientific/benchmark artifacts (if applicable):
- Security review / synthetic fixture confirmation:
- Known gaps, assumptions and regressions:
- Blocking dependencies or owner decisions:
- Next integration action / reviewer:
```

- [ ] The lead agent creates a dependency board before starting, with the WPs below as epics. Split into small PRs; no overlapping mutable files without coordination.
- [ ] Freeze schemas and interfaces at gate reviews, not implementation internals. Proposed changes need a migration/compatibility plan.
- [ ] Assign science validation separately from engine development. Keep held-out truth away from the inference process and agents writing the inference logic during blind tests.
- [ ] Use synthetic fixtures until authorization and security gates clear. Never let an agent opportunistically obtain or submit relatives' private data.
- [ ] Require failure triage: reproduce, label domain/security/science/performance, isolate regression, write failing test, fix or explicitly defer.
- [ ] If an upstream engine is inaccessible, unlicensed for the intended distribution, or fails validation, mark its adapter experimental/blocked; do not fake an implementation.

## 8. Work-package index and dependency graph

| ID | Deliverable | Primary role | Prerequisites for integration | Priority |
|---|---|---|---|---|
| WP-00 | Discovery, licenses, ADRs, execution contracts | Lead | None | P0 |
| WP-01 | Repository, CI, baseline Compose | Platform | 00 | P0 |
| WP-02 | Native pedigree/database/GEDCOM | Pedigree | 00, 01 | P0 |
| WP-03 | Authorization, consent, security lifecycle | Security | 00, 01, 02 contracts | P0 |
| WP-04 | Genomic storage and coordinate/map layer | Storage | 00, 01 | P0 |
| WP-05 | DNA ingestion, normalization and QC | Genotype | 03, 04 | P0 |
| WP-06 | Pedigree graph projection and eligibility QC | Pedigree | 02, 05 | P0 |
| WP-07 | Local matching, phasing interfaces, IBD | Genetics | 04, 05, 06 | P0 |
| WP-08 | Persistent jobs, snapshots, projects, cache | Backend | 02, 03, 04 | P0 |
| WP-09 | HAPI2 adapter and baseline | Genetics | 05, 06, 08 | P0 |
| WP-10 | HAPI-RECAP attribution | Genetics | 07, 09 | P0 |
| WP-11 | AlphaPeel extended-pedigree research | Genetics | 06, 08, 10 contracts | P1 |
| WP-12 | GIGI/MORGAN human comparator | Genetics | 06, 08, 10 contracts | P1 |
| WP-13 | Evidence reconciliation, calibrated outputs | Genetics | 09, 10; 11, 12 for extended | P0/P1 |
| WP-14 | Independent scientific validation harness | Validation | 00, 04 contracts; engines for final tests | P0 |
| WP-15 | Frontend shell, tree and sample workspace | Frontend | 02, 03, 05 API contracts | P0 |
| WP-16 | Genome browser, reconstruction UX | Frontend | 07, 08, 13 API contracts | P0 |
| WP-17 | Matching reconstructed ancestors, test prioritization | Genetics | 07, 13, 14 | P1 |
| WP-18 | Research exports, reproducibility reports | Backend | 03, 13, 14 | P0 |
| WP-19 | Performance, production deployment, disaster recovery | Platform | 01, 03, 04, 08; other features for final run | P0 |
| WP-20 | E2E, release, controlled family pilot | QA/lead | 02–10, 13–19; 11–12 for R3 | P0 |

```mermaid
flowchart LR
  A[00 Discovery] --> B[01 Foundation]
  B --> C[02 Pedigree]
  B --> D[04 Genomic store]
  C --> E[03 Security]
  E --> F[05 Ingestion]
  D --> F
  C --> G[06 Pedigree projection]
  F --> G
  G --> H[07 IBD]
  C --> I[08 Jobs / snapshots]
  D --> I
  E --> I
  G --> J[09 HAPI2]
  I --> J
  H --> K[10 RECAP]
  J --> K
  K --> L[11 AlphaPeel research]
  K --> M[12 GIGI research]
  K --> N[13 Evidence reconciliation]
  L -. extended .-> N
  M -. extended .-> N
  A --> O[14 Validation harness]
  N --> P[17 Matching / test prioritization]
  O --> P
  F --> Q[15 Tree / sample UX]
  N --> R[16 Reconstruction UX]
  H --> R
  N --> S[18 Exports]
  O --> S
  I --> T[19 Operations]
  Q --> V[20 E2E / pilot]
  R --> V
  P --> V
  S --> V
  T --> V
```

## 9. Foundation work packages

### WP-00 — Discovery and architecture approval

**Owner:** lead + science + platform. **Dependencies:** none. **Outputs:** ADRs, dependency inventory, scientific scope, interface skeleton, work board.

- [ ] 00.1 Confirm initial goal: self-hosted standalone genetic genealogy, grandmother pilot, no Gramps/webtrees integration.
- [ ] 00.2 Read primary sources [S1–S7]. Verify HAPI2 build, JSON and ambiguity metadata, RECAP inputs, AlphaPeel pedigree formats and output probabilities, GIGI/MORGAN dependencies and runtime.
- [ ] 00.3 Inventory `snps`, PLINK, bcftools/htslib, phasing/IBD tools, reference maps, FASTA, chains and population reference panels. Record licenses, distribution constraints, exact revision candidates, platform support and security status.
- [ ] 00.4 Choose canonical assembly, reference resources and autosomal marker policy; decide whether tool-specific GRCh37 fixtures require conversion or a separate catalog.
- [ ] 00.5 Identify AlphaPeel limitations at the pinned revision: recombination model/map support, founder priors, pedigree loops, error model, ploidy and memory/time. Do not assume a previous discussion's implementation detail remains true.
- [ ] 00.6 Define engine-neutral genotype, segment, phase, evidence and probability contracts; agree on coordinate conventions and partial-copy representation.
- [ ] 00.7 Approve threat model, consent policy, initial deployment topology, provisional benchmark hardware, data retention and license decisions with the owner.
- [ ] 00.8 Create synthetic pedigree and consent fixtures, issue board, code-review policy and explicit release gates.

**Acceptance:** Architecture reviewer signs ADRs 001–015 or records unresolved blockers; every P0 dependency has a pinned candidate and acquisition path; no real data required; validation agent approves scientific test design and metrics.

### WP-01 — Repository, build system and development runtime

**Owner:** platform/backend. **Dependencies:** WP-00. **Outputs:** runnable skeleton and reproducible CI.

- [ ] 01.1 Create Rust workspace, TypeScript frontend, database migrations, engine adapter directories and fixture generator.
- [ ] 01.2 Set up `cargo fmt`, Clippy, Rust unit/integration tests, TypeScript checks, linting, frontend tests, secret scanning and dependency auditing.
- [ ] 01.3 Add Docker Compose with PostgreSQL, API, frontend and worker; database health/readiness, non-root services, persistent volumes, internal network.
- [ ] 01.4 Add environment config validation, `.env.example` without secrets, structured logging with request IDs and sensitive field redaction.
- [ ] 01.5 Establish migration testing, clean install, rollback strategy, reproducible lockfiles, pinned worker image builds and dependency inventory/SBOM.
- [ ] 01.6 Document one-command developer bootstrap, test execution, seed data and teardown; keep fixtures synthetic.

**Acceptance:** Fresh checkout builds and boots on declared reference hardware; API health and frontend load; CI passes with no live private credentials; failed migration test and restart test pass.

### WP-02 — Native genealogy and pedigree domain

**Owner:** pedigree/backend. **Dependencies:** WP-01. **Outputs:** schema, domain services, GEDCOM staging, graph API.

- [ ] 02.1 Implement workspace-scoped people, events, sources/citations, relationship types and revisions; use graph traversal on relational edges initially.
- [ ] 02.2 Add biological relationship hypotheses with evidence and confidence/status; separate legal/adoptive/social relationships from inference graph.
- [ ] 02.3 Validate no self-parent, prohibited ancestry cycles or incompatible confirmed parents; support unknown parents and valid pedigree collapse; preserve alternate hypotheses.
- [ ] 02.4 Build GEDCOM 5.5.1/7 interoperability based on approved support matrix. Parse into staging, preserve external IDs/source citations, preview errors and conflicts, apply atomically; retain unsupported fields for loss reporting where feasible.
- [ ] 02.5 Implement idempotent import, duplicate-person review, merge/unmerge policy and export with privacy filters.
- [ ] 02.6 Implement bounded graph traversal (ancestor, descendant, sibling, collateral, common ancestor paths), relation paths and family branch membership; protect against query explosion.
- [ ] 02.7 Add versioned pedigree snapshots for research and private corrections without modifying past runs.

**Acceptance:** Synthetic eleven-child tree imports and exports; sibling, collateral and grandchild paths correct; childless branch preserved; cycles rejected; repeated import produces no unintended duplicates; sources and biological/social distinction survive round-trip within declared support.

### WP-03 — Security, identity, consent and data lifecycle

**Owner:** security/platform. **Dependencies:** WP-01 and WP-02 contracts. **Outputs:** access policy, encrypted storage, threat model and consent/revocation flows.

- [ ] 03.1 Threat-model raw genotypes, inferred genomes, living-relative identity, relationship discoveries, backups, worker scratch files, malicious uploads and credential compromise.
- [ ] 03.2 Implement local authentication (approved password hashing or OIDC), session management, CSRF protection where applicable, rate limits, TLS, secure headers, secrets handling and recovery procedure.
- [ ] 03.3 Implement workspace roles plus sample-level purpose permissions: upload, read raw, normalize, local matching, reconstruction, collaboration and export. Deny by default; require explicit consent authorization and record restrictions.
- [ ] 03.4 Implement encrypted artifact storage and scoped access, backup encryption, key rotation and recovery process. Never place keys in DB rows next to plaintext data or expose storage URLs publicly.
- [ ] 03.5 Restrict worker to scoped short-lived credentials, local inputs, no network egress by default, non-root container, bounded writable scratch, CPU/RAM/disk quotas and process kill on cancellation.
- [ ] 03.6 Require upload size limits, archive expansion bounds, path traversal protection, MIME/format checks, sandboxed parsing and reject unexpected executable content.
- [ ] 03.7 Implement privacy-preserving audit trail, PII/genotype redaction, minimal telemetry disabled by default, and private disclosure workflow for unexpected relationship findings.
- [ ] 03.8 Implement revocation/deletion: stop new jobs, cancel affected pending jobs, invalidate dependent cache/runs, restrict derived access, track retention and backup expiry. Document limitations of already exported copies and immutable backups.
- [ ] 03.9 Verify rules for research involving deceased persons' data and living-relative contributions in intended jurisdiction before external sharing; do not imply legal compliance from technical controls alone.

**Acceptance:** Cross-workspace ID guessing, direct artifact URLs, queue tampering, stale consent, path traversal, malformed archive and unauthorized export tests fail closed; encrypted restore succeeds; owner approves real-data onboarding. **Blocking gate for any real family sample.**

### WP-04 — Genomic artifact store, marker catalogs and genetic maps

**Owner:** genotype/storage. **Dependencies:** WP-01; WP-00 contracts. **Outputs:** artifact IO, indexed variant schema, map lookup, fixtures, benchmarks.

- [ ] 04.1 Implement streaming artifact ingestion and verification, immutable content hashes, atomic temp-to-final publish, garbage-collection policy and workspace scope.
- [ ] 04.2 Implement canonical marker keys and catalog versions, sorted per chromosome; preserve rsID aliases, build and allele annotations.
- [ ] 04.3 Build portable reference encoder/decoder for diploid biallelic calls; separate phase, partial-copy, quality and provenance masks.
- [ ] 04.4 Implement chunk index and bounded reads by chromosome/interval, matrix transpose where useful, missing-mask operations, validated checksums and metadata compatibility checks.
- [ ] 04.5 Build import/export round trips with PLINK and BCF/VCF; explicitly handle PLINK coding, A1/A2 interpretation, 1-based coordinates and ambiguous alleles.
- [ ] 04.6 Ingest approved physical/genetic maps (male/female/sex-averaged) with build, map version, unit and hash; validate monotonic positions, interpolation and unmapped intervals.
- [ ] 04.7 Create scalar reference kernels and benchmark before optimizing with bitwise operations, SIMD, Rayon or mmap. Use encrypted-storage-safe IO; plaintext scratch must be scoped and cleaned.
- [ ] 04.8 Compare BCF/PLINK/PGEN/native block layouts on synthetic workload; document CPU, memory, disk, throughput and access patterns. Avoid speculative format complexity if standard formats meet the targets.

**Acceptance:** Randomized round-trip calls and masks match reference; corrupt files rejected; catalog mismatch detected; boundary conversions pass; map interpolation test passes; reproducible benchmark records actual sizes and performance.

## 10. Genetic data and pedigree work packages

### WP-05 — Consumer DNA ingestion and quality control

**Owner:** genotype/storage. **Dependencies:** WP-03, WP-04. **Outputs:** upload workflow, normalized datasets, QC reports, provider adapters.

- [ ] 05.1 Implement upload session, user-to-person assignment, consent check, checksum, deduplication within authorized workspace, immutable raw artifact and asynchronous ingest job.
- [ ] 05.2 Use `snps` as an initial adapter candidate for AncestryDNA, 23andMe, MyHeritage, FamilyTreeDNA and supported formats [S8]; independently verify provider/version fixtures. Accept only explicitly tested formats; distinguish unknown provider from invalid file.
- [ ] 05.3 Detect assembly from metadata and marker checks. Ask for explicit confirmation or quarantine ambiguous builds; never infer a build from filename alone.
- [ ] 05.4 Normalize chromosome naming, coordinates, missing calls, rsIDs, reference/alternate allele orientation, strand complements and duplicate loci. Handle ambiguous A/T and C/G sites using reliable build/manifest evidence or exclude them; no frequency-only forced flips without documented validation.
- [ ] 05.5 If liftover is needed, retain original coordinates and track chain, orientation and mapping status. Reject ambiguous mappings, reference mismatches and unsupported multiallelic/indel calls from the P0 set.
- [ ] 05.6 For multiple tests of one person, compare overlapping high-quality calls, detect sample swaps/discordance, and retain originals. Build a merged dataset only from approved resolution rules, with conflict masks and provenance.
- [ ] 05.7 Report call rate over eligible assayed loci, counts by exclusion reason, overlap with target catalog, heterozygosity outliers, duplicate markers, chromosome coverage and build confidence. Avoid treating non-assayed loci as assay failures.
- [ ] 05.8 Provide PLINK `bed/bim/fam` export and BCF/VCF normalization using pinned tools; verify genotype/allele ordering by round-trip and synthetic allele flips.
- [ ] 05.9 Protect against malformed lines, enormous files, zip bombs, mixed delimiters, malformed encoding, stale uploads and unauthorized assignment.

**Acceptance:** At least one synthetic fixture per declared supported provider and chip/build case; identical biological genotypes normalize to identical calls at overlapping unambiguous loci; all known strand/build/duplicate conflicts are surfaced; missing data remains missing; raw file digest unchanged; consent and quarantine block downstream processing.

### WP-06 — Pedigree projection, biological QC and evidence eligibility

**Owner:** pedigree + genetics. **Dependencies:** WP-02, WP-05. **Outputs:** inference-ready snapshots, branch inventory, relationship/QC report, sample selection API.

- [ ] 06.1 Project the selected biological relationship hypothesis into a DAG with stable opaque IDs, distinct family IDs, unknown/unobserved parent nodes, sexes where relevant and permitted, and topological ordering.
- [ ] 06.2 Include all relevant untyped intermediate individuals and other biological parents, even when their samples are absent. A childless branch remains in genealogy but contributes no descendant samples.
- [ ] 06.3 Identify directly tested children, eligible grandchildren by untyped child branch, closer collateral relatives, other-parent anchors, and unknown/multi-path relatives; maintain reason codes for inclusion/exclusion.
- [ ] 06.4 Define kinship/IBD QC with a validated estimator (e.g., PLINK2/KING methods as a candidate) and Mendelian-error checks for available trios/duos; account for ancestry, marker overlap and relationship range overlap. Use findings as review flags, not automatic relationship replacements.
- [ ] 06.5 Detect duplicate/identical samples, possible sample swaps, half-sibling assumptions, consanguinity and pedigree collapse. Route ambiguous genetic relationship hypotheses to private owner review.
- [ ] 06.6 Generate per-engine pedigree representations and detect unsupported topology. For nuclear-family HAPI2, group actual full siblings by the same parents; for extended engines, keep the broader graph.
- [ ] 06.7 Freeze sample versions, consent scope, exclusions, graph revision and assumptions in a snapshot. New tests and changed relationships create a new snapshot rather than mutating prior analyses.

**Acceptance:** Synthetic family with missing parents, multiple grandchildren in one branch, untested branches and collateral relatives maps correctly; duplicate evidence not counted as an additional child; multi-path anchors flagged; invalid topology rejected; family-specific exports are reproducible.

### WP-07 — Local DNA matching, IBD and phasing inputs

**Owner:** genetics methods. **Dependencies:** WP-04, WP-05, WP-06. **Outputs:** segment detector adapter, matching service, quality metrics and evidence-ready segment format.

- [ ] 07.1 Benchmark an explainable unphased IBS/segment prototype against a true IBD detector. Use `lineage` only after inspecting its supported methods, accuracy, maintenance and license; do not equate IBS matching with proven IBD.
- [ ] 07.2 Evaluate phased IBD detector candidates (e.g., TPBWT or another validated tool); select based on HAPI-RECAP compatibility, sparse SNP arrays, error tolerance, runtime and license. Use a separately validated population phasing method (e.g., Beagle) when appropriate; do not use imputed genotypes as observed truth.
- [ ] 07.3 Establish reference build, genetic map, shared marker intersection, density/gap mask, missing rate, allowed mismatches, minimum cM and informative-marker thresholds. Record all settings in run manifests; thresholds require empirical calibration.
- [ ] 07.4 Support observed–observed and reconstructed–observed comparisons, with partial-copy and phase uncertainty explicitly propagated. Never count placeholder homozygosity as two known copies.
- [ ] 07.5 Represent IBD1/IBD2 where the engine supports reliable classification; report cM per segment and unique shared span without double-counting overlaps. Separate phased/unphased results and ambiguous segment classes.
- [ ] 07.6 Implement candidate filtering and incremental pair computation. For 100 samples, baseline all-pairs count is 4,950; for 1,000 it is 499,500. Benchmark cost before scaling; use caching/indexes without compromising recall.
- [ ] 07.7 Convert detector output into standardized build/interval/cM/haplotype/provenance records; validate orientation and interval consistency before RECAP.
- [ ] 07.8 Implement one-to-one comparisons, one-to-many matches, match filtering, overlap/triangulation visualization and common-ancestor hypotheses. Label uncertainty and require appropriate multiple-match evidence for triangulation.
- [ ] 07.9 Simulate true shared haplotypes, unrelated pairs, close relatives, endogamy, short coincidental matches, missingness, genotyping errors and differing chip density. Measure recall, precision, boundary error, false positive segment count and shared cM bias.

**Acceptance:** Detector meets pre-registered precision/recall targets on synthetic/approved human validation cohorts; intervals use consistent coordinates; no double-counted segment length; invalid references rejected; newly added sample creates only necessary pair computations where dependencies permit.

## 11. Orchestration and ancestral reconstruction work packages

### WP-08 — Persistent projects, queue, caching and reproducibility

**Owner:** backend/platform. **Dependencies:** WP-02, WP-03, WP-04. **Outputs:** project/run API, durable worker queue, dependency manifests, progress, version comparison.

- [ ] 08.1 Implement target-person reconstruction projects with editable configuration template and immutable runs; explicit selected/approved result version distinct from latest attempted run.
- [ ] 08.2 Job states: `queued`, `leased`, `running`, `succeeded`, `failed`, `cancel_requested`, `cancelled`, `blocked`, `invalidated`; transitions checked transactionally. Run status derived from required job states and validation gates.
- [ ] 08.3 Use database leases/heartbeats, atomic task claim, retry limits and exponential backoff for retryable errors, stale lease recovery, resource limits and safe process termination. Prevent double publication by idempotency key and artifact hash.
- [ ] 08.4 Construct DAG from normalization, QC, pedigree snapshot, IBD, phasing, assignment, extended inference, reconciliation, validation, export. Schedule only when prerequisites succeed; explain blocked tasks.
- [ ] 08.5 Cache immutable intermediates keyed by exact input hashes, engine version, reference resources, parameters, catalog, permission scope and pedigree snapshot as applicable. Never share genetic cache across unauthorized workspaces.
- [ ] 08.6 On new/changed test, relationship, reference, consent or algorithm, compute affected dependencies. Reuse unaffected normalization and pairwise IBD; rerun full inference for connected affected components when global phase dependencies require it. Do not promise purely local updates before correctness tests.
- [ ] 08.7 Capture per-job progress, safe failure reasons, runtime metrics, sanitized logs and manifest. Provide polling/SSE with reconnect behavior.
- [ ] 08.8 Stage outputs in temporary storage, validate schema/checksum, then publish metadata atomically. Failure/cancel never changes the approved result pointer.
- [ ] 08.9 Implement run diff by common catalog and target: new/lost loci, confident genotype changes, parent assignment changes, haplotype block boundaries, confidence shifts, newly added/removed evidence and algorithm/config differences.
- [ ] 08.10 Apply permission checks at scheduling, lease, artifact read, publication and export; revoke/cancel invalid work. Track lineage of derived datasets for consent/deletion policy.

**Acceptance:** Replaying same task does not duplicate canonical results; killing worker during publication preserves prior version; retries/cancellation and lease expiry work; new synthetic grandchild triggers appropriate DAG invalidation; unauthorized/revoked samples cannot produce visible results; previous run remains reproducible and comparable.

### WP-09 — HAPI2 nuclear-family phasing adapter

**Owner:** genetics methods. **Dependencies:** WP-05, WP-06, WP-08. **Outputs:** pinned build, normalized nuclear family inputs, engine output parser, phasing reports.

HAPI2 phases nuclear families with zero, one or two genotyped parents. With both parents absent, parent identities can vary across chromosomes or ambiguous blocks, and different nuclear-family contexts can produce different phases for the same person [S1–S3]. This is the baseline, not a complete extended-pedigree solution.

- [ ] 09.1 Pin upstream commit and submodules; verify license and documented build dependencies (sparsehash and zlib headers at the reviewed revision); build in reproducible isolated worker image.
- [ ] 09.2 Convert normalized loci to PLINK BED/BIM/FAM and ensure both parent IDs are specified consistently for every sibling even when parents are untyped; validate sex/phenotype fields and opaque ID mapping per actual tool contract.
- [ ] 09.3 Run smoke tests for fully typed trio/family, one missing parent, both missing parents, two/three/many siblings, missing markers, errors and ambiguous states. Confirm exact CLI flags against pinned README.
- [ ] 09.4 Produce VCF and JSON (including metadata needed by RECAP); capture inheritance vectors and crossover intervals if supported and scientifically useful. Avoid parsing human-readable logs as primary structured output.
- [ ] 09.5 Decode ambiguity metadata, partial allele availability and phase-block boundaries. **Critical:** the RECAP methods discuss a representation in which a singly reconstructed parental allele can appear as a homozygous placeholder in a VCF. Cross-check JSON/metadata and preserve partial-copy state; never count that placeholder as a confident true homozygous genotype.
- [ ] 09.6 Preserve family-specific phase context and unassigned parental labels (A/B). No joining arbitrary A/B blocks across chromosomes or across independent families without supporting attribution.
- [ ] 09.7 Produce per-family/chromosome report: available siblings/parents, eligible markers, observed error flags, informative loci, ambiguous states, crossover intervals, reconstructed copies and unresolved blocks.
- [ ] 09.8 Benchmark per chromosome and parallel execution, process isolation, input size and failure handling. Compare against a simple Mendelian baseline and masked known parents.

Illustrative upstream command, not an unverified production invocation:

```bash
# Run inside the pinned worker with synthetic inputs only.
./hapi2 -p /work/family -o /work/result --vcf --json
```

- [ ] Verify command, output filenames and required flags at the pinned commit. Automated tests must use the actual adapter and parse actual outputs.

**Acceptance:** Reconstruct a masked parent in synthetic/approved truth families; parse all supported ambiguity states; correct IDs and locus ordering; preserve one-copy vs diploid distinction; both-parent-missing output remains unassigned until WP-10; reproducible artifacts and metrics. For three siblings with neither parent genotyped, report measured limitations rather than extrapolating study averages.

### WP-10 — HAPI-RECAP parental assignment

**Owner:** genetics methods. **Dependencies:** WP-07, WP-09. **Outputs:** IBD-supported assignment of reconstructed blocks, confidence/provenance report, unresolved mask.

HAPI-RECAP combines HAPI2 phasing output with IBD to relatives and, where appropriate, crossover evidence using sex-specific maps to identify parental origins [S2–S3]. A relative linked through only one side may anchor a reconstructed block; the complementary homologous material may thereby be attributed to the other parent. Multi-path relatives require exclusion or specialized validated modeling.

- [ ] 10.1 Pin repository revision; inspect actual Python entry point, license, CLI flags, input JSON and IBD format; document assumptions and examples. Verify the available code rather than relying on guessed flags.
- [ ] 10.2 Phase eligible collateral relatives and detect IBD to candidate parental haplotypes produced by HAPI2. Preserve candidate A/B identities within each original block; apply the method's required IBD detector settings and validate conversions.
- [ ] 10.3 Separate maternal-side anchors (grandmother's siblings' descendants) from paternal-side anchors (grandfather's relatives); use documented genealogy and genetic QC. Grandchildren of both grandparents are not automatically single-side anchors.
- [ ] 10.4 Exclude or explicitly flag IBD evidence shared ambiguously with both candidate parents, related spouses, endogamy/multiple ancestry paths and low-quality segments. Follow upstream algorithm behavior and record any modifications.
- [ ] 10.5 Attribute only supported phase blocks; retain other blocks as `parent_unassigned`. Record direct anchor, complementary inference, map-based support, conflict and confidence type separately.
- [ ] 10.6 If implementing crossover/sex inference, verify recombination maps, locus intervals, likelihood procedure, confidence/LOD interpretation and its calibration. Do not infer a named ancestor solely from a generic sex label if other evidence conflicts.
- [ ] 10.7 Convert engine outputs to canonical datasets, preserving masks, phase sets and evidence source IDs. Ensure single-copy placeholders are not propagated as true homozygotes.
- [ ] 10.8 Compare masked-parent reconstructions under maternal-only, paternal-only, both-side, none, and deliberately ambiguous anchor configurations. Compare accuracy and coverage by number and degree of collateral relatives.
- [ ] 10.9 Test the owner's synthetic family topology with three siblings and incomplete grandchild branches; do not presume performance reported for larger direct sibships transfers to this pedigree.

**Acceptance:** Correct attribution in known synthetic blocks; wrong-side anchors and ambiguous evidence are rejected/flagged; unassigned blocks retained; validation reports parent-label error, diploid accuracy, allele coverage and confidence; named grandmother and grandfather cannot silently exchange chromosome blocks.

## 12. AlphaPeel and extended pedigree research

### WP-11 — AlphaPeel adapter and human-specific adaptation study

**Owner:** genetics methods. **Independent reviewer:** science validation. **Dependencies:** WP-06, WP-08, WP-10 contracts. **Outputs:** reproducible experimental adapter, comparative report, decision to retain/adapt/replace.

AlphaPeel is a Python package using NumPy/Numba, with single-locus, multi-locus and hybrid peeling methods [S4–S5]. It is attractive because it models inheritance across extended pedigrees and emits genotype probabilities, rather than restricting analysis to individual sibships. Its original application domain does not establish fitness for human consumer SNP-array ancestral reconstruction.

#### WP-11.A — Understand and reproduce upstream behavior

- [ ] 11.A.1 Read upstream implementation and paper; document pedigree input conventions, marker positions, genotype encoding, treatment of unknown founders, segregation states, family updates, loop approximations, initialization, iterations, convergence and output modes.
- [ ] 11.A.2 Reproduce documented synthetic examples with pinned Python/NumPy/Numba environment and record exact command, seed, compilation time, wall-clock time and peak RSS.
- [ ] 11.A.3 Determine output genotype probability order, phased probabilities and segregation representation from actual docs/parser; map to canonical REF/ALT order. Validate all three genotype probabilities, normalization, missingness and confidence metadata.
- [ ] 11.A.4 Check whether genotype-only input and consumer-array missingness are supported, and distinguish sample not assayed from missing/no-call. Define one engine-specific input per chromosome when needed to bound resource use.
- [ ] 11.A.5 Inspect actual recombination transition implementation at pinned revision. Determine whether variable map distances, sex-specific transitions, map units, chromosome ends and crossover interference assumptions are supported or need modification. Record code locations and tests.
- [ ] 11.A.6 Inspect founder allele-frequency priors, observation error, missing-data treatment, pedigree loops and convergence limits. Identify which features are configuration changes vs. upstream code modifications.

**Checkpoint A:** Reproduce upstream reference example, parse real output, document limitations and license. Stop if licensing or scientifically essential semantics cannot be established.

#### WP-11.B — Build engine-neutral adapter

- [ ] 11.B.1 Translate full biological pedigree snapshot into AlphaPeel format with ungenotyped intermediate nodes, tested children, grandchildren, collateral relatives and spouses; verify parent ordering and sample ID mapping.
- [ ] 11.B.2 Export biallelic genotypes/likelihoods with explicit missing codes according to pinned format. Exclude unsupported markers rather than silently recode them.
- [ ] 11.B.3 Run pinned adapter in isolated process, enforce resource budgets and capture iteration/convergence metadata; handle partial failure per chromosome.
- [ ] 11.B.4 Import unphased genotype probabilities and phase/segregation results when emitted; preserve raw engine probabilities, label calibration status, normalize only mathematically valid outputs.
- [ ] 11.B.5 Build baseline with no external priors/anchors beyond accepted inputs, then evaluate alternative inputs or constraints independently. Keep inferred ancestor genotypes separate from measured calls; do not feed HAPI output back as independent observations.
- [ ] 11.B.6 Implement output views that expose posterior distributions and unresolved states (e.g., `P(0/0)=0.25, P(0/1)=0.50, P(1/1)=0.25` remains unresolved under any high-confidence threshold).

**Checkpoint B:** Full synthetic eleven-child pedigree runs end-to-end, including missing branches. Output matches documented semantics and every imported probability is traceable.

#### WP-11.C — Human-specific inference research

- [ ] 11.C.1 Evaluate build-aligned human genetic maps and sex-specific transitions. If upstream requires adaptation, first implement isolated map adapter and compare constant-rate vs map-aware behavior using known transmissions.
- [ ] 11.C.2 Evaluate founder allele frequencies from approved reference panels; account for array ascertainment, ancestry mixture, rare variants and LD. Document reference ancestry fit, licenses and privacy. Keep an uninformed/pedigree-only baseline.
- [ ] 11.C.3 Model array-specific error/missingness and duplicate sample discrepancies. Calibrate observation likelihoods on approved truth data; do not hard-code arbitrary global error rate as established fact.
- [ ] 11.C.4 Investigate incorporating IBD-derived constraints without double-counting raw genotype evidence. Prefer a joint model or documented conditional approach; reject naive independent-likelihood multiplication.
- [ ] 11.C.5 Evaluate uncertain/alternative relationships and pedigree loops. If upstream cannot handle them safely, restrict scope, split hypotheses with explicit dependency treatment, or use a different inference engine.
- [ ] 11.C.6 Test extended families with unevenly genotyped branches, multiple spouses, related spouses, disconnected components, half-siblings, and entirely unobserved alleles. Quantify failure modes, convergence and sensitivity to priors.
- [ ] 11.C.7 Compare to HAPI2/RECAP, simple Mendelian constraints, GIGI where available, and founder-prior-only baseline. Report results at matched call rates and error thresholds, not only total inferred calls.
- [ ] 11.C.8 Investigate performance after correctness: chromosome partitioning, sparse informative-marker framework, chunked IO, Numba warm-up, parallel execution and memory profiles. Optimize only validated bottlenecks.
- [ ] 11.C.9 Decide whether to retain upstream unchanged, contribute small changes upstream, maintain a fork, or replace specific kernels with Rust. Preserve original baseline and reproducibility; review license and derivative-work obligations.

**Checkpoint C:** Independent validation report shows where AlphaPeel adds useful information and where it does not. A higher call rate alone does not justify default deployment. If it fails scientific gates, retain a clearly labeled experimental module or remove it from default workflow.

**Acceptance for WP-11:** Adapter is reproducible, uses correct human-pedigree inputs, preserves raw probabilities and uncertainty, reports quantitative results and constraints, and is either approved for bounded research use or explicitly blocked. No claim of human-specific validity without held-out human validation.

### WP-12 — GIGI/MORGAN human pedigree comparator

**Owner:** genetics methods. **Reviewer:** science validation. **Dependencies:** WP-06, WP-08, WP-10 contracts. **Outputs:** alternative imputation pipeline and comparative benchmark.

GIGI was designed to impute missing genotypes in extended human pedigrees. The documented pipeline first estimates inheritance vectors using MORGAN's `gl_auto` and a marker framework, then imputes dense genotypes with GIGI [S6–S7]. Its distribution/license, dependency maintenance and fit to consumer arrays require independent verification.

- [ ] 12.1 Verify acquisition, source/binary licensing and redistribution for both GIGI and MORGAN. If distribution is restricted, require user-provided executable or keep comparator internal.
- [ ] 12.2 Reproduce upstream example with pinned binaries, known input format, map units, marker framework and random seed. Confirm CPU architecture/OS requirements.
- [ ] 12.3 Translate extended biological pedigree and genotype data into expected formats, including untyped individuals, founder priors and selected informative framework markers.
- [ ] 12.4 Run `gl_auto` to sample inheritance vectors and GIGI to infer missing dense genotypes. Record MCMC chains, burn-in, iteration settings, seeds, diagnostics and resource limits according to actual tool requirements.
- [ ] 12.5 Parse genotype probabilities/calls, missing states and evidence metadata into canonical artifacts. Do not convert hard calls into artificial certainty.
- [ ] 12.6 Compare accuracy, coverage, calibration, runtime and sensitivity to marker framework against AlphaPeel and HAPI-based baseline on identical held-out truth.
- [ ] 12.7 Explore GIGI-Pick only as a research comparator for prioritizing additional genotypes after verifying its intended use and assumptions; do not assume a direct solution to test-purchase prioritization.

**Acceptance:** Reproducible comparator on a supported pedigree with documented licensing and constraints; independent assessment of incremental value and failure modes; approved/experimental/blocked status clearly recorded.

### WP-13 — Evidence reconciliation, confidence and ancestral dataset assembly

**Owner:** genetics methods + backend. **Dependencies:** WP-09, WP-10; WP-11/12 for extended mode. **Outputs:** canonical ancestral dataset, conservative/research policies, evidence graph, version-diff metrics.

- [ ] 13.1 Define call-state model: `observed`, `mendelian_determined`, `transmission_supported`, `ibd_attributed`, `statistically_inferred`, `parent_unassigned`, `conflict`, `unresolved`. Model states separately for each allele, diploid genotype, phase and parent identity; multiple evidence classes may apply.
- [ ] 13.2 Define a probability/provenance schema: calibrated vs raw engine posterior, calibration cohort/version, evidence IDs, lineage path, method, mask, assumptions and conflict reasons. An uncalibrated score is never displayed as a calibrated probability.
- [ ] 13.3 Reconcile HAPI nuclear-family contexts across generations via explicit constraints/phase alignment, not arbitrary A/B concatenation. Preserve uncertainty if anchors do not support orientation.
- [ ] 13.4 Combine evidence only with a validated statistical model or documented conservative decision policy. Agreement between algorithms sharing input data is corroboration, not independent validation.
- [ ] 13.5 Implement conflict handling: compare observations, sample QC, alternate pedigree hypotheses, attribution and priors. Flag unresolved conflicts rather than selecting a preferred engine without justification.
- [ ] 13.6 Create three output views from immutable underlying evidence: (a) conservative high-confidence diploid calls and separately retained partial copies; (b) extended research probabilities and inferred calls, clearly labeled; (c) phased haplotype blocks with orientation uncertainty.
- [ ] 13.7 Use separate thresholds for genotype, allele, phase and parent attribution; validate and calibrate by cohort. Initial candidate `max GP ≥ 0.99` is a research threshold only, not a guaranteed 99% correctness claim.
- [ ] 13.8 Compute metric denominators for assayed union, common catalog, eligible locus subset, allele-copy coverage, diploid completeness, parent attribution, phase coverage and imputation contribution. Preserve chromosome-specific metrics.
- [ ] 13.9 Implement evidence query at locus/block and run-to-run diff with comparable catalogs and mask policies. Show additions, reversals, confidence changes and source changes.
- [ ] 13.10 Maintain non-destructive lineage of original samples, derived intermediate artifacts, engine runs, reconciled output and export; invalidate stale/unauthorized results without misrepresenting past computations.

**Acceptance:** One-copy evidence never exports as a true diploid genotype; conflicting engines produce flagged uncertainty; posterior calibration metadata retained; no fabricated calls/probabilities; results traceable to exact run and source evidence; conservative and extended profiles clearly distinguishable and benchmarked separately.

## 13. Scientific validation and quality gates

### WP-14 — Independent validation harness

**Owner:** science validation agent, independent of engine implementation. **Dependencies:** WP-00 and WP-04 contracts; final evaluation requires relevant engine outputs. **Outputs:** test datasets, evaluator, benchmark reports and release recommendations.

#### WP-14.A — Truth datasets and study design

- [ ] 14.A.1 Implement synthetic human-like chromosome simulation with documented founder haplotypes/LD model, random seeds, meiosis/recombination maps and Mendelian transmission. Include separate truth and visible files; preserve true IBD and phase states.
- [ ] 14.A.2 Simulate simple Mendelian trios, full sibships with 2–12 children, one missing parent, two missing parents, unequal grandchild branches, two collateral sibling branches, half-siblings, related spouses, endogamy and pedigree collapse.
- [ ] 14.A.3 Model representative array density and chip overlap, random/structured missingness, strand/build errors, genotyping errors, sample swaps and duplicate test files. Use public/licensed resources only when terms and consent permit; no unauthorized scraping or downloads of identifying genotypes.
- [ ] 14.A.4 Obtain an approved human truth cohort containing genotyped relatives, if possible. Mask known target genotypes and remove all direct and derived copies from inference, phasing reference tuning, parameter selection and cache.
- [ ] 14.A.5 Split calibration and validation by family/related component, not random SNPs alone; avoid data leakage through relatives, shared simulated founders or reference copies.
- [ ] 14.A.6 Pre-register denominator, thresholds, evaluation cohort, marker sets, model tuning procedure and primary comparison. Store blind truth separately from inference workers and review by independent agent.
- [ ] 14.A.7 Use repeated seeds/replicates and family-level uncertainty intervals. Report synthetic versus human results separately; stratify by pedigree structure, sample count, chip overlap, ancestry/reference fit and marker frequency.

#### WP-14.B — Metric definitions

| Metric | Definition / interpretation |
|---|---|
| Assay eligible loci | Versioned marker set that the chosen input/catalog/reference policy supports |
| Allele-copy coverage | Recovered copies divided by 2 × eligible autosomal loci, including separately represented partial copies; empirical evidence distinct from theoretical inheritance coverage |
| Diploid completeness | Number of loci with accepted complete diploid calls / eligible loci |
| Conditional genotype concordance | Exact genotype matches / evaluated nonmissing diploid calls with truth; always report denominator |
| Joint correct-call fraction | Correct complete calls / eligible truth loci; combines coverage and accuracy |
| Nonreference concordance | Concordance at sites involving nonreference alleles under a predeclared convention; prevents common homozygotes masking errors |
| Genotype error rate | Incorrect calls / evaluated called truth loci |
| Phase switch error | Incorrect adjacent heterozygous phase transitions / evaluated transitions, within defined phase blocks after valid orientation alignment |
| Parent attribution accuracy | Correct named-parent assignments / assigned blocks or weighted eligible span; report coverage and block/span definition |
| IBD precision / recall | Correct predicted shared intervals / predicted intervals, and recovered true intervals / true intervals under declared overlap/length criteria |
| Segment boundary error | Error in physical/cM endpoints for matched true segments |
| Calibration | Reliability curves, Brier score and ECE or other declared metric; uncertainty bins and sample counts |
| Runtime / resources | Wall time, CPU time, peak RSS, storage, cold/warm cache, exact hardware/config |

- [ ] 14.B.1 Implement independent scalar evaluator against known truth; verify hand-calculated small examples and randomized property tests.
- [ ] 14.B.2 Report both call rate and concordance; avoid comparing unmatched confidence thresholds without matched-call-rate analysis.
- [ ] 14.B.3 Distinguish true allele identity from phase/origin; report uncertainty around parent labels and partially known diploid states.
- [ ] 14.B.4 Compare reconstructed-ancestor IBD and cM estimates against actual masked ancestor; verify that imputing extra loci does not create systematic false matches.
- [ ] 14.B.5 Evaluate sensitivity to related-spouse/endogamy assumptions, false anchor assignments, ambiguous strand, reference panel mismatch and low-overlap arrays.

#### WP-14.C — Provisional release criteria (must be ratified at G0)

These are candidate gates, not claims about results already obtained. Final numbers require a justified validation design, adequate sample size and owner/science approval.

- [ ] 14.C.1 **Deterministic correctness:** 100% correct expected results on hand-verifiable error-free Mendelian/encoding/coordinate fixtures; invalid inputs and incomplete copy state handled exactly.
- [ ] 14.C.2 **High-confidence genotype accuracy:** propose ≥99% conditional concordance on held-out human truth at the selected conservative policy, with adequate sample counts, confidence intervals, call rate and nonreference concordance reported. Raise/lower threshold only with documented rationale before final blind evaluation.
- [ ] 14.C.3 **Parent attribution:** predeclare precision target (proposed ≥99% for high-confidence assigned span) and minimum useful coverage; ambiguous labels must remain unresolved. Validate per family, not just pooled easy cases.
- [ ] 14.C.4 **IBD:** predeclare minimum meaningful segment definition and acceptable precision/recall, false matches per pair and cM bias; calibrate on representative array overlaps. No universal minimum cM threshold assumed.
- [ ] 14.C.5 **Calibration:** validate predicted confidence bins against observed accuracy; an engine without calibrated probabilities remains explicitly uncalibrated and cannot use numeric probability-based promotion to conservative output.
- [ ] 14.C.6 **Extended engine promotion:** at matched error/precision level, demonstrate statistically and practically useful incremental correct-call fraction or attribution improvement over HAPI baseline. Reject if improvement is mainly population-prior guessing or false IBD inflation.
- [ ] 14.C.7 **No leakage:** verify truth files absent from worker inputs, references, caches and tuning workflow. Maintain reproducible train/calibration/holdout separation.
- [ ] 14.C.8 **Failure policy:** if no adequate human truth cohort is available, release only a clearly labeled synthetic-validated experimental research implementation; do not pass human-validation gate or assert calibrated human accuracy.

**Acceptance:** Independent report contains complete cohort and method descriptions, exact versions, denominators, uncertainty, failures, raw aggregate results and recommendation. Report distinguishes published upstream evidence from this project's measured performance. Lead records the explicit gate decision.

## 14. Modern frontend work packages

### WP-15 — Application shell, family tree and sample workspace

**Owner:** frontend. **Dependencies:** WP-02/03/05 API contracts; synthetic mocks may precede backend integration. **Outputs:** responsive authenticated SPA and complete genealogy/sample workflow.

- [ ] 15.1 Implement React/TypeScript/Vite app shell, design tokens, light/dark theme, accessible navigation, authentication/session handling, error boundaries and loading/empty/error states.
- [ ] 15.2 Create typed API client from OpenAPI; TanStack Query for server data, Zustand only for local UI state; no genotype raw values cached in browser localStorage. Clear sensitive state on logout/session expiry.
- [ ] 15.3 Design people/search workspace, profile details, events and source citations, tree navigation, biological/social edge distinctions, living/deceased privacy display and GEDCOM import preview/conflict review.
- [ ] 15.4 Implement interactive pedigree renderer with bounded graph queries, expandable branches, pan/zoom, relationship paths and selected ancestor focus. Evaluate Cytoscape.js layouts for repeated ancestors and multiple unions; avoid pretending pedigree collapse is a tree without repeats.
- [ ] 15.5 Add DNA status to person cards: no sample, pending, QC failure, authorized normalized, inferred dataset available; never represent reconstructed data as a directly tested badge.
- [ ] 15.6 Implement sample upload wizard: choose person, record consent/purpose, choose local file, preview provider/build, upload progress, QC results, conflict review and restrictions. Consent applies before ingest and further analysis.
- [ ] 15.7 Add sample manager with sorting/filtering, multiple tests per person, original-vs-normalized metadata, permission controls and restricted delete/revoke workflow.
- [ ] 15.8 Add private relationship QC review with safe language, no automatic family-tree rewrite, and an authorized dismissal/correction flow creating a new snapshot.
- [ ] 15.9 Test keyboard navigation, focus, accessible labels, non-color encoding, responsive desktop/tablet behavior and safe error recovery. Provide text/table alternative for graph relationships.

**Acceptance:** E2E user imports synthetic pedigree, creates/edits sourced profile, navigates all eleven child branches, uploads authorized sample, reviews normalization, assigns correct person and sees accurate status; unauthorized UI and direct API access both denied.

### WP-16 — Genome browser and reconstruction workspaces

**Owner:** frontend + science UX reviewer. **Dependencies:** WP-07/08/13 contracts. **Outputs:** ancestor project dashboard, chromosome tracks, evidence drill-down, comparisons.

#### WP-16.A — Project management

- [ ] 16.A.1 Allow creation of target ancestor project from profile; show target and candidate relatives grouped into direct children, untested-child branches, collateral sides, spouses/other parents, excluded or ambiguous relatives.
- [ ] 16.A.2 Display branch count, tested vs untested persons, childless branches and sample permission status. Show exact known inventory, never assume one grandchild per branch.
- [ ] 16.A.3 Provide engine modes: nuclear baseline, extended experimental, comparative benchmark. Explain prerequisites, excluded samples, settings, resource estimate and current validation status.
- [ ] 16.A.4 Launch run with immutable snapshot preview, job DAG/progress, cancellation/retry controls, safe failure messages and access checks.
- [ ] 16.A.5 Present version history, approved result, latest attempt, side-by-side run comparison, metadata and scientific warnings. Failed run cannot replace previous approved result.

#### WP-16.B — Reconstruction dashboard

- [ ] 16.B.1 Display theoretical allele-copy coverage, empirical allele-copy coverage, complete diploid call fraction, high-confidence fraction, parental assignment coverage, phase coverage and imputed fraction as separate metrics, with denominators and threshold tooltips.
- [ ] 16.B.2 Show sample and branch contribution summary, run settings/engine version, benchmark status, and unresolved/conflicting blocks. Use distinct icon/text patterns, not just green/yellow/red.
- [ ] 16.B.3 Build 22-autosome overview with two haplotype tracks per chromosome, reconstructed/partial/inferred/unresolved states, confidence and phase block boundaries. Keep X/Y/MT unavailable or separately labeled until validated.
- [ ] 16.B.4 Show evidence table and export availability; clicking a region navigates to detailed chromosome browser with relevant context.

#### WP-16.C — Interactive chromosome and matching browser

- [ ] 16.C.1 Render zoomable physical-coordinate track with switchable cM scale/labels; include assembly and chromosome reference; reject mixed builds.
- [ ] 16.C.2 Display target haplotype tracks, children, grandchildren grouped by branch, grandmother-side and grandfather-side collateral IBD, recombination intervals and uncertainty bands. Use data-derived positions, not illustrative chromosome shapes in production.
- [ ] 16.C.3 Implement server-side tiled/windowed queries, zoom-dependent aggregation and bounded responses. Do not transfer every locus to frontend by default; use WebGL only if profiling warrants.
- [ ] 16.C.4 Locus inspector: allele calls, partial-copy mask, genotype probabilities, calibration status, evidence paths, engine outputs, conflict explanation, sample QC and provenance links subject to permission.
- [ ] 16.C.5 Build local match list (observed and reconstructed profiles distinct), pairwise track, cM/segment counts, candidate relationships, triangulation hypotheses and false-match cautions for inferred regions.
- [ ] 16.C.6 Provide accessible table fallback, keyboard controls, clear legend, export/report actions and screenshot redaction policy for private identifiers.

**Acceptance:** User creates project, selects eligible relatives, runs synthetic reconstruction, inspects incomplete locus and parent-ambiguous block, compares versions after adding a new grandchild, and sees no unauthorized data in UI/network response. Performance/accessibility targets measured and reviewed.

## 15. Advanced genealogical research work packages

### WP-17 — Ancestor matching and optimal relative testing

**Owner:** genetics methods + frontend. **Dependencies:** WP-07, WP-13, WP-14. **Outputs:** controlled ancestral matching, coverage simulator, evidence-aware testing recommendations.

- [ ] 17.1 Compare conservative reconstructed ancestral genotype/haplotypes against authorized local profiles. Honor missing/partial/ambiguous states, phase uncertainty and compatible marker intersection.
- [ ] 17.2 Validate ancestral match cM and segment accuracy against withheld actual ancestor. Report additional true matches, false positives, lost matches and relationship-range calibration relative to directly tested descendants.
- [ ] 17.3 Separate matches supported by observed transmitted alleles from those driven by statistical imputation. Default to conservative matching; experimental mode explicit and benchmarked.
- [ ] 17.4 Implement relationship hypotheses from genetic and documented pedigree evidence; do not turn a cM value into a single certain relationship or automatically add a relative.
- [ ] 17.5 Implement expected coverage calculator using §2.2. Allow any nonnegative tested-grandchild count per eligible untyped branch; childless branches excluded from test candidate list; avoid arbitrary distribution assumptions.
- [ ] 17.6 Implement forward simulation/gene dropping over the actual pedigree. Condition on known haplotypes/evidence where possible, simulate candidate test results, compute expected reduction in unresolved alleles, parent assignment uncertainty or genotype entropy.
- [ ] 17.7 Consider candidate assay coverage, existing observed relatives, relationship uncertainty, correlated branches, missingness and expected phase/QC benefits. Distinguish marginal allele recovery from improved attribution.
- [ ] 17.8 Rank eligible living, consenting prospective relatives by information gain, optionally per cost supplied by owner. Provide rationale, uncertainty interval and relevant unresolved regions; no automated outreach, purchases or invitations.
- [ ] 17.9 Evaluate recommendations by withholding one already-genotyped relative at a time, predict marginal improvement, restore sample, and compare predicted vs observed information gain. Avoid tuning on test families used for final evaluation.

**Acceptance:** Analytical coverage fixtures pass; same-branch dependence respected; no candidate assigned to childless branch; matched-truth study demonstrates benefit without unacceptable false IBD; rankings cite evidence and limitations, not guessed percentages.

### WP-18 — Research exports and provenance reports

**Owner:** backend + security. **Dependencies:** WP-03, WP-13, WP-14. **Outputs:** authorized export jobs, machine-readable manifests, human-readable quality reports.

- [ ] 18.1 Support BCF/VCF research output with target/sample identifier, build, reference/catalog hash, run version and genotype masks. Respect standards for missing alleles and phasing; retain partial-copy evidence in companion artifact when required by format/tool limitations.
- [ ] 18.2 Export PLINK-compatible or tabular research data only when format can faithfully represent state; leave unsupported/uncertain sites missing rather than making up a diploid call. Document limitations of formats unable to express uncertainty.
- [ ] 18.3 Include `manifest.json`, quality report, consent/use limitations, artifact checksums, engine versions, pedigree snapshot references and evidence summaries. Distinguish raw observations, reconstructed calls, imputation, partial copies and unknowns.
- [ ] 18.4 Optional DTC-style TSV exporter only for explicitly permitted research/interoperability uses, labeled as reconstructed and accompanied by provenance. Do not forge provider headers, invent a test registration, disguise a reconstruction or bypass third-party policy.
- [ ] 18.5 Keep export permission distinct from analysis. Enforce authorized output scope and target identity, audit event, short-lived private downloads and secure file cleanup. Review effects of consent revocation and exported copies.
- [ ] 18.6 Validate outputs with independent parser/tools, exact marker/build semantics, missing calls, phase sets and quality metrics; verify that partial-copy markers cannot become false homozygotes in export round trips.
- [ ] 18.7 For any external genealogy service, check current upload policy and file support at time of export. GEDmatch's research/Lazarus workflow is a comparison option, not a mandatory dependency or guarantee of acceptance; MyHeritage's historical upload policies are not architectural assumptions.

**Acceptance:** Authorized synthetic export matches canonical dataset and manifest; unauthorized export fails; independent parser round-trips supported states; provenance clearly labels reconstructed DNA; no external upload is performed automatically.

## 16. Operations, testing and delivery work packages

### WP-19 — Performance engineering, deployment and disaster recovery

**Owner:** platform/backend. **Dependencies:** WP-01, WP-03, WP-04, WP-08; final tests need integrated features. **Outputs:** benchmark suite, hardened Compose deployment, backup and recovery runbook.

- [ ] 19.1 Establish reference hardware (CPU model/core count, RAM, storage type, OS, container runtime), benchmark fixtures and commands. Measure baseline before optimization.
- [ ] 19.2 Profile upload/normalization, catalog alignment, pairwise matching, nuclear phasing, extended inference, artifact IO, queue latency and browser rendering. Distinguish compute, memory, IO and serialization bottlenecks.
- [ ] 19.3 Benchmark sample-major vs marker-major/chunked representations; optimize bitwise comparisons, SIMD, Rayon and memory mapping only after equivalence tests against scalar reference. Do not trade correctness for speed.
- [ ] 19.4 Implement fair scheduling, resource quotas, concurrent chromosome tasks with safe caps, disk-space admission check and queue backpressure. Determine maximum supported workload from actual runs; publish measured limits.
- [ ] 19.5 Harden Compose: non-root containers, minimal images, pinned digests, restricted mounts/network, TLS, health checks, secure secrets, database not publicly exposed, log rotation, safe upgrade and rollback instructions.
- [ ] 19.6 Implement encrypted, consistent database + artifact backup with version manifests, retention schedule and separate key backup. Test restore to clean host and compare checksums, access controls and approved run history.
- [ ] 19.7 Define operational SLOs, proposed RPO/RTO to approve after recovery exercise, capacity alerts, disk growth forecasts, queue failure alerts and incident response procedure. No external telemetry containing DNA or identities.
- [ ] 19.8 Test disaster cases: worker killed, host restart, DB transaction failure, disk full, corrupt artifact, migration failure, expired credentials, failed backup, interrupted upload, consent revocation mid-job.
- [ ] 19.9 Document production setup, administrator account, reference resource installation with checksums/licenses, upgrade, troubleshooting, backup restore and secure decommissioning.

**Acceptance:** Repeatable clean deployment; resource/performance measurements against approved SLOs; restart and failure tests pass; independent restore verified; security reviewer approves real-data environment; no unsupported scale promises.

### WP-20 — End-to-end integration, release and controlled family pilot

**Owner:** QA/integration + lead. **Dependencies:** relevant preceding packages and gates. **Outputs:** release checklist, test evidence, pilot report and owner handoff.

- [ ] 20.1 Run contract tests between API, storage, worker adapters and frontend; verify migrations and reference versions; package reproducible release.
- [ ] 20.2 Complete synthetic eleven-child workflow: import pedigree, upload three child samples, add grandchildren from selected branches, add both grandmother-side collateral branches and optional grandfather-side anchors, validate branch counts and start reconstruction.
- [ ] 20.3 Verify first baseline output, ambiguity handling, partial-copy representation, conservative matching and labeled export. Compare against held-out grandmother truth.
- [ ] 20.4 Add one more grandchild from an already represented untyped branch and another from a previously unrepresented branch in separate runs. Verify cache invalidation, version differences and expected dependence; no changes to old run.
- [ ] 20.5 Run adversarial cases: wrong-side anchor, mislabeled sibling, discordant chip file, duplicate sample, consent withdrawal, corrupted archive, missing build/map, invalid pedigree and engine timeout.
- [ ] 20.6 Test unauthorized workspace user and direct artifact/job access at every stage; confirm audit/redaction, worker isolation and deletion workflow.
- [ ] 20.7 Review all open issues, dependency licenses, calibration/benchmark reports, UI accessibility, backup/restore and operational instructions. Distinguish experimental engines from approved modes.
- [ ] 20.8 Obtain owner approval for actual family pilot scope, consent and private deployment. Inventory authorized raw files; do not assume all Ancestry matches are downloadable or usable.
- [ ] 20.9 Run first real family project locally, beginning with three tested children and only authorized collateral/grandchild samples. Record actual pedigree/samples, eligible marker set, engine outcomes and limitations. Do not infer ground-truth accuracy without a truth target.
- [ ] 20.10 Review results privately: unresolved segments, parent attribution, conservative vs inferred loci, match quality, candidate future tests and data protection. Record whether additional data are needed, and preserve versioned research history.
- [ ] 20.11 Deliver operator/developer documentation, backup instructions, release notes, validation report, owner decision register and prioritized next backlog.

**Acceptance:** All applicable release gates pass; no critical security/data-integrity defects; scientific claims supported by independent validation; pilot is either completed with authorized files or explicitly blocked by missing data/consent/validation. No fabricated pilot results.

## 17. Cross-cutting test matrix

Each case must have automated coverage where feasible and a traceable test/fixture ID. Science tests must preserve blind truth separation. UI tests must verify server-side authorization, not merely hidden buttons.

| Test ID | Scenario | Required result |
|---|---|---|
| T-001 | Three directly tested siblings, no grandchildren | Coverage model gives 87.5% expected allele-copy coverage; actual reconstruction separately measured |
| T-002 | Two grandkids same branch vs two distinct branches | 92.1875% vs 92.96875% under stated assumptions; childless/empty branches contribute zero |
| T-003 | Grandchild of already-tested child | No increase in theoretical original allele coverage; possible attribution/QC gain |
| T-004 | Two untyped parents, three observed children | No arbitrary A/B parent naming across ambiguous blocks |
| T-005 | One allele copy recovered | Partial mask preserved; no false homozygous call in canonical data/export |
| T-006 | Maternal and paternal anchors independently | Correct block attribution where validated; unresolved others retained |
| T-007 | Same collateral relative related via both sides | Flag/exclude from single-side assumption |
| T-008 | Sibling's descendant carries allele unobserved in target descendants | Statistical evidence only; not a deterministic ancestral call |
| T-009 | Strand flip and ambiguous SNP | Correct verified flip; quarantine unresolved orientation |
| T-010 | Two different assemblies/chip sets | Correct supported normalization; no naive coordinate match |
| T-011 | Duplicate or swapped sample | QC review; duplicate not counted as extra independent meiosis |
| T-012 | Incorrect/uncertain full-sibling hypothesis | Flag for review; no automatic relationship rewrite |
| T-013 | Related spouses/pedigree collapse | Valid DAG accepted; single-lineage assumptions checked |
| T-014 | Cycle or self-parent | Biological hypothesis rejected |
| T-015 | Engine returns invalid probabilities or partial outputs | Reject/quarantine; approved run unchanged |
| T-016 | Candidate engine reports more calls but more false positives | No promotion without passing matched-quality validation |
| T-017 | Engine repeats same evidence | No independent multiplication; record dependence |
| T-018 | New test in untyped branch | New snapshot/run; cache reused only for unaffected authorized inputs |
| T-019 | Reference/parameter/relationship changed | Relevant cache invalidated; past run remains immutable |
| T-020 | Cancel/kill worker mid-publish | No partial published genotype; safe recovery/retry |
| T-021 | Consent revoked while queued/running | Block/cancel affected operations; derived access re-evaluated |
| T-022 | Cross-workspace sample/job/artifact ID guessed | Denied; no genotype/identity leak |
| T-023 | Malicious archive and path traversal | Bounded safe reject |
| T-024 | Backup/restore clean host | Exact metadata/artifact checksums and permissions restored |
| T-025 | VCF/BCF/PLINK round trip | Correct locus, allele, missing and phase semantics within format limits |
| T-026 | Unrelated person matches inferred common alleles | False IBD controlled; no overconfident genealogical claim |
| T-027 | Withheld actual ancestor matching | Compare true cM, segment precision/recall, relationship estimates |
| T-028 | Blind holdout leakage check | No target truth in inputs, references, tuning or cache |
| T-029 | Genome browser with mixed build/unresolved blocks | Reject mismatch; render explicit state and coordinate units |
| T-030 | Export reconstructed data | Labeled research artifact with manifest, permission and audit |
| T-031 | Keyboard-only tree/chromosome navigation | Core operations accessible with tabular alternatives |
| T-032 | Engine version change/rollback | New manifest and run; no silent overwrite |
| T-033 | Browser logout/session revocation | No sensitive cached data accessible in subsequent session |
| T-034 | Disk full/large job/queue overload | Safe failure/backpressure; no corruption |
| T-035 | Prospective test ranking with already typed branch | Marginal contribution correctly distinguishes coverage/phase |

## 18. Release gates and orchestration checkpoints

The lead agent must record `PASS`, `BLOCKED`, `FAIL` or `EXPERIMENTAL ONLY` with evidence. No gate passes by default. Independent review is mandatory for security and scientific gates.

| Gate | Criteria | Required evidence | Unblocks |
|---|---|---|---|
| G0 Architecture | Scope, ADRs, licenses, reference choice, validation preregistration | WP-00 decisions, contracts, review | Foundation and adapter integration |
| G1 Foundation | Runnable application, schema, synthetic pedigree and artifact IO | WP-01/02/04 tests, schema review | Genotype ingestion & UI integration |
| G2 Security | Consent, authorization, encryption, worker isolation, lifecycle and restore | WP-03 + WP-19 security/restore evidence | Real-data ingestion only after explicit owner consent |
| G3 Genetic workspace | Normalization, QC, pedigree eligibility and IBD validated | WP-05/06/07, appropriate WP-14 tests | R1 research workspace |
| G4 Nuclear baseline | HAPI2/RECAP with safe ambiguity/partial handling, immutable runs | WP-08/09/10/13 tests, masked truth | R2 nuclear reconstruction preview |
| G5 Scientific validation | Held-out human truth, confidence and matching metrics meet approved criteria | WP-14 independent report, relevant WP-17 tests | Validated research-grade claim/export policy |
| G6 Extended inference | Incremental benefit and acceptable error/calibration, license | WP-11/12/13/14 comparative report | Default extended inference only if approved |
| G7 Release / pilot | E2E, UX, security, restore, docs, owner consent | WP-15–20, previous applicable gates | Controlled family pilot and approved release |

- [ ] G0 — ADRs approved; issue graph and validation plan ready.
- [ ] G1 — Foundation and synthetic fixtures integrated.
- [ ] G2 — Real-data security approval recorded. Do not substitute synthetic security smoke tests for required review.
- [ ] G3 — Genetic workspace and local IBD accepted.
- [ ] G4 — Nuclear reconstruction safe and reproducible; unresolved output preserved.
- [ ] G5 — Human scientific validation passed, or mark experimental-only if cohort unavailable.
- [ ] G6 — Extended inference promoted only with evidence; otherwise experimental/blocked, while baseline may proceed under its own approved gates.
- [ ] G7 — Release and real family pilot approved; all residual risks documented.

### 18.1 Suggested delegation waves

| Wave | Parallel assignments | Integration checkpoint |
|---|---|---|
| A | Lead WP-00, platform WP-01, science validator WP-14.A design | G0; shared contracts fixed |
| B | Pedigree WP-02, storage WP-04, security WP-03 design, frontend WP-15 mock shell | G1; G2 security implementation proceeds |
| C | Genotype WP-05, backend WP-08, security WP-03 completion, validation fixture generation | G2 before real data; normalized fixtures + queue contracts |
| D | Pedigree WP-06, genetics WP-07, HAPI2 WP-09, frontend WP-15 integration | G3; observed genotype and IBD interfaces |
| E | RECAP WP-10, reconciliation WP-13 baseline, frontend WP-16, validation WP-14 masked tests | G4; nuclear reconstruction end-to-end |
| F | Separate AlphaPeel WP-11 and GIGI WP-12 agents, science validator WP-14, platform WP-19 profiling | G5/G6 decisions; approved engine roster |
| G | WP-17 research features, WP-18 exports, WP-19 hardening, WP-16 finish | G7 candidate; E2E and independent review |
| H | WP-20 controlled integration/pilot, owner handoff | G7 final decision |

This is a dependency sequence, not a calendar estimate or commitment to agent count. The lead can run independent adapters in parallel after contracts and fixtures exist, but must not merge scientific claims before validation.

### 18.2 Example first agent delegation packet

```text
LEAD: Implement WP-00 only; produce ADR register, scope, contracts and dependency lock candidates.
PLATFORM: Start WP-01 against agreed repository skeleton; no actual DNA or external accounts.
SCIENCE-VALIDATION: Design blind synthetic truth generator and evaluation plan (WP-14.A/B).
PEDIGREE: Design WP-02 relational schema and synthetic eleven-child graph against agreed IDs.
GENOTYPE: Design WP-04 canonical marker / partial-copy artifact contracts and scalar fixtures.
SECURITY: Draft WP-03 threat model and consent policy; approve no real uploads until G2.
FRONTEND: Prototype WP-15 shell and tree using synthetic API mocks; no backend assumptions outside contract.
```

- [ ] Lead collects handoffs, resolves interface conflicts and approves the next integration wave.
- [ ] No agent should begin a broad rewrite of another agent's module or silently change scientific assumptions.

## 19. Security and data governance operating policy

### 19.1 Minimum privacy and consent controls

- [ ] Record authority to obtain, store and analyze each relative's raw genotype; a visible public match is not equivalent to permission to use the underlying data.
- [ ] Distinguish purpose-specific authorization for local family research, reconstruction, external matching, sharing and export; default to local-only analysis.
- [ ] Keep living-person identities separate from worker identifiers; restrict access to relationship discoveries and sensitive evidence to authorized owner/researchers.
- [ ] Avoid uploading samples or reconstructed files to external LLMs, public repositories, cloud analytics, or external matching databases without permission and applicable service rules.
- [ ] Encrypt original and derived genetic data, intermediates, backups and temporary files; limit logs to safe operational metadata.
- [ ] Document data retention, revocation, deletion, backup expiry, breach response and portability. Treat derived reconstructed data as sensitive even though the ancestor is deceased.
- [ ] Establish review policy for unexpected parentage, close relationships or other sensitive findings. Never send unsolicited notifications or publish discoveries automatically.
- [ ] Review applicable law and contractual obligations before collaboration or commercialization; this plan does not constitute a legal compliance assessment.

### 19.2 Threat model table

| Threat | Primary mitigation | Verification |
|---|---|---|
| Unauthorized access to raw genotypes | Tenant/sample authorization, encryption, short-lived scoped artifact reads | T-021/022/033 |
| Credential/key theft | Least privilege, secure secret storage, rotation, TLS, encrypted backups | Security review and recovery exercise |
| Cross-project cache leakage | Workspace/permission-scoped immutable cache, no raw data in job messages | T-018/021/022 |
| Malicious upload or adapter execution | Bounded parsing, sandbox, no network egress, non-root | T-023/034 |
| Incorrect family attribution | Pedigree hypothesis review, IBD QC, holdout validation, uncertainty | T-004/006/007/012 |
| Misrepresentation of inferred data | Explicit measured/reconstructed state, masks, labeled exports | T-005/015/030 |
| Accidental data loss | Immutable versions, checksums, encrypted consistent backup | T-020/024/032 |
| Disclosure via debugging or AI agents | Synthetic fixtures, redacted logs, private repository, no raw uploads to external tools | CI scanning and manual review |

## 20. Risk register and unresolved decisions

| ID | Risk | Severity | Mitigation / decision owner |
|---|---|---|---|
| R-01 | Three typed siblings and uneven grandchild branches leave unresolved target alleles | High scientific | Preserve missing state; prioritize eligible tests; report actual coverage; science lead |
| R-02 | Grandfather-side vs grandmother-side segments cannot always be assigned | High scientific | Single-side IBD anchors, explicit ambiguity, independent validation; genetics lead |
| R-03 | AlphaPeel model not validated for human consumer arrays | High scientific | Research-only until WP-11/14 and G6 pass; no default promotion |
| R-04 | GIGI/MORGAN availability/licensing or aging dependencies | Medium/high | Verify pinned releases/license; optional comparator; lead |
| R-05 | Wrong sample identity, undocumented half-siblings, related spouses | High scientific/privacy | QC and private review; preserve alternate hypotheses; pedigree/security |
| R-06 | Heterogeneous SNP platforms/builds reduce shared markers | Medium/high | Reference-aware normalization and exclusions; storage/science |
| R-07 | Inferred homozygotes or arbitrary phase orientation generate false matches | High scientific | Partial-copy and phase masks, conservative export, held-out matching |
| R-08 | Statistical engine agreement creates false confidence | High scientific | Calibrate on independent truth, avoid double-counting evidence |
| R-09 | Reference resources/panels incompatible or poorly matched | Medium/high | License, ancestry/array fit, sensitivity analyses, pedigree-only baseline |
| R-10 | Leakage of family genetic data through uploads/logs/cache | Critical | G2, isolated worker, encryption, consent, synthetic fixtures, audit |
| R-11 | Premature optimized native format or rewrite wastes effort | Medium | Scalar correctness first, measured profiling, standard-format baseline |
| R-12 | Excessive inference cost on extended pedigrees | Medium/high | Profile, bounded jobs, chromosome partitioning, explicit topology limits |
| R-13 | Inadequate licensed human truth data | High scientific | Synthetic-only experimental label; block human calibration claims |
| R-14 | Third-party service policies change | Medium | Local-first; verify current policy at export; no dependency on external matching |
| R-15 | Agent drift/scope creep and incompatible interfaces | Medium | Stable IDs, contracts, independent reviews, small PRs and integration gates |

### 20.1 Owner decisions still open

- [ ] Product/repository name and project license.
- [ ] Private source repository location, ownership and authorized collaborators.
- [ ] Deployment target, hardware budget, hosting preference and network-access model.
- [ ] Exact authorized DNA sample inventory (counts per branch, providers/builds, consent), including grandfather-side references and grandchildren's other parents.
- [ ] Reference genome/build, human genetic maps and approved founder/reference panels after discovery.
- [ ] Scientific validation cohort access, acceptable error/coverage tradeoff and matching thresholds.
- [ ] Data retention, deletion, backup and research collaboration/export policy.
- [ ] Whether to prioritize genealogy features beyond core tree/evidence management after R1.
- [ ] Whether to distribute experimental engines or require optional user-supplied binaries.

## 21. Definition of product completion and future roadmap

### 21.1 MVP completion checklist

- [ ] User can deploy self-hosted application and create a private authenticated workspace.
- [ ] User can import a family tree, edit sourced biological/social relationships and view tested/untested branches.
- [ ] User can assign authorized raw DNA files to people; normalization, QC and immutable storage work across declared providers.
- [ ] User can compare local samples, view validated IBD segments and inspect supporting evidence.
- [ ] User can create a persistent grandmother reconstruction project and execute HAPI2/RECAP baseline with explicit uncertainty, partial copies and provenance.
- [ ] Adding another authorized test creates a new reproducible run while keeping previous versions; UI compares them.
- [ ] User can inspect genotype, phase and attribution confidence separately, understand unresolved loci and export labeled research data under policy.
- [ ] Scientific, security, performance, backup and E2E reports exist; any unvalidated mode is labeled experimental and not marketed as validated human reconstruction.

### 21.2 Post-MVP research roadmap

- [ ] Promote AlphaPeel/GIGI extended-pedigree methods only after G6 approval; improve missing-allele inference with human-specific priors and verified recombination models.
- [ ] Build native Rust inference kernels for measured bottlenecks, with reproducibility and equivalence to baseline and held-out validation. Do not port entire engines simply for language consistency.
- [ ] Add evidence-aware optimal-testing prioritization and simulated expected information gain across the pedigree.
- [ ] Support validated X chromosome inheritance, PAR, Y/mtDNA workflows with different ploidy and transmission rules; keep haplogroup/lineage inference separate from autosomal reconstruction.
- [ ] Explore genome-wide statistical imputation, rare variants and sequencing only with appropriate reference resources, assay models and distinct validation. Consumer arrays alone do not reconstruct all three billion base pairs.
- [ ] Add advanced genealogical sources/events, mapping, timelines and collaboration with strict privacy and sample permissions.
- [ ] Evaluate native pedigree-wide graphical inference, conditional IBD models, efficient chromosome HMM/peeling hybrids and additional human pedigree tools after benchmark evidence supports the direction.
- [ ] Evaluate local matching at larger scale with candidate indexes, workload-driven storage/transposition and isolated worker pools; consider distributed scheduling only if single-node limits are measured.

## 22. Technical references and verification register

These sources support the scientific/tool choices; architecture, performance goals, package breakdown and proposed human adaptations are design recommendations, not results from these publications. Primary HAPI, AlphaPeel, GIGI and `snps` documentation was checked during preparation on 2026-12-02. Implementation agents must recheck exact revisions, usage and licenses, especially for unverified candidate dependencies.

| Ref | Source | Relevance / status |
|---|---|---|
| S1 | [HAPI2 upstream repository](https://github.com/williamslab/hapi2) and [README](https://github.com/williamslab/hapi2/blob/master/README.md) | Nuclear families, PLINK inputs, family-specific phasing, JSON/VCF outputs and ambiguity semantics; checked |
| S2 | [HAPI-RECAP repository](https://github.com/williamslab/hapi-recap) | Python tool combining HAPI2 and IBD evidence; repository checked; detailed CLI/license to verify |
| S3 | Qiao et al., [Reconstructing parent genomes using siblings and other relatives](https://pmc.ncbi.nlm.nih.gov/articles/PMC11118276/), DOI [10.1101/2024.05.10.593578](https://doi.org/10.1101/2024.05.10.593578) | Human reconstruction method, attribution, crossover maps, masking experiments and partial-copy representation; checked |
| S4 | [AlphaPeel repository](https://github.com/AlphaGenes/AlphaPeel), [documentation](https://alphapeel.readthedocs.io/en/latest/), [genotype probability format](https://alphapeel.readthedocs.io/en/latest/file_formats/data_file_formats/geno_prob.html) | Pedigree inference, Python/NumPy/Numba, MIT license, probability outputs; checked |
| S5 | Whalen et al. (2018), [Hybrid peeling for fast and accurate calling, phasing, and imputation with sequence data of any coverage in pedigrees](https://doi.org/10.1186/s12711-018-0438-2) | Algorithm reference; cited by upstream; detailed study review required in WP-11 |
| S6 | [GIGI official software](https://faculty.washington.edu/wijsman/progdists/gigi/software/GIGI/GIGI.old.html) | MORGAN `gl_auto` inheritance-vector inference followed by GIGI imputation; checked |
| S7 | Cheung, Thompson & Wijsman (2013), [GIGI: An approach to effective imputation of dense genotypes on large pedigrees](https://pmc.ncbi.nlm.nih.gov/articles/PMC3617386/) | Human pedigree comparator; full paper review in WP-12 |
| S8 | [snps repository](https://github.com/apriha/snps) | DTC format ingestion, build detection/remapping and QC; checked |
| S9 | [lineage candidate repository](https://github.com/apriha/lineage) | Candidate comparison/visualization component; capabilities, availability and license to verify before adoption |
| S10 | [PLINK 2 documentation](https://www.cog-genomics.org/plink/2.0/) | QC, genotype interoperability, relationship metrics; verify command/version |
| S11 | [bcftools/htslib](https://www.htslib.org/) and [VCF/BCF format specifications](https://github.com/samtools/hts-specs) | Genomic interchange, allele normalization and format correctness; verify versions |
| S12 | [Beagle](https://faculty.washington.edu/browning/beagle/beagle.html) | Optional population phasing/imputation comparator; verify reference terms and license |
| S13 | [HAPI-DNA online tool](https://hapi-dna.org/hapi/) | Limited one-missing-parent comparison workflow; not a backend dependency; checked |
| S14 | [GEDmatch Lazarus overview](https://www.gedmatch.com/education/the-lazarus-tool-how-to-bring-dna-back-from-the-dead/) | External research comparator and conceptual workflow; verify current policies before use |
| S15 | [GEDCOM specification](https://gedcom.io/) | Genealogy interchange; not internal data model; verify supported versions |
| S16 | [Axum](https://github.com/tokio-rs/axum), [SQLx](https://github.com/launchbadge/sqlx), [PostgreSQL](https://www.postgresql.org/), [React](https://react.dev/), [Vite](https://vite.dev/) | Proposed engineering stack; pin and verify compatibility in WP-00/01 |

### 22.1 Reference audit checklist

- [ ] Store primary research bibliographic details, source URL, retrieval date and relevant limitations in `docs/science/references.md`.
- [ ] Record engine commit/tag, dependency versions, license text, required citations, build instructions and reproducible image digests.
- [ ] Record reference genome, chain and map checksums, format, assembly, use terms, map units and applicability.
- [ ] Update scientific claims only when new evidence supports the change; preserve prior run provenance.
- [ ] Recheck current external genealogy service policies before any proposed export; no automatic third-party submission.

## 23. Final implementation mandate

Build the platform as a durable family research system, not a one-time genotype script. Start with secure data ingestion and a rigorously validated HAPI-based baseline; add extended human-pedigree inference only through reproducible comparative experiments. The user must be able to return over years, associate new authorized DNA files with existing family members, regenerate ancestral reconstructions, compare versions, and understand why each inferred allele or segment is supported or unresolved.

**The success criterion is increasing reliable, auditable ancestral genetic information, not maximizing the percentage of filled SNPs at the expense of accuracy.**

- [ ] Lead agent initializes issue board and assigns Wave A.
- [ ] All subsequent agents use this document's work-package IDs and gate evidence requirements.
- [ ] Implementation begins only after scope, resource and privacy decisions required for the relevant stage are approved.
