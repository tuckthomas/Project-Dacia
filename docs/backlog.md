# Execution backlog

[Linear Project Dacia](https://linear.app/project-dacia/project/project-dacia-4915ffa890e9) is the active dependency board. Each Linear issue contains the original checklist and acceptance criteria from [plan §8–16](plan.md). Existing GitHub issues are retained as historical references; do not duplicate new work or maintain two competing status queues. Status in Linear takes precedence over this snapshot.

| ID / issue | Deliverable | Owner role | Integration prerequisites | Priority |
|---|---|---|---|---|
| [WP-00 / PRO-5](https://linear.app/project-dacia/issue/PRO-5/wp-00-discovery-and-architecture-approval) · [GH #1](https://github.com/tuckthomas/Project-Dacia/issues/1) | Discovery, licenses, ADRs, execution contracts | Lead | None | P0 |
| [WP-01 / PRO-6](https://linear.app/project-dacia/issue/PRO-6/wp-01-repository-build-system-and-development-runtime) · [GH #2](https://github.com/tuckthomas/Project-Dacia/issues/2) | Repository, CI, baseline Compose | Platform | 00 | P0 |
| [WP-02 / PRO-7](https://linear.app/project-dacia/issue/PRO-7/wp-02-native-genealogy-and-pedigree-domain) · [GH #3](https://github.com/tuckthomas/Project-Dacia/issues/3) | Native pedigree/database/GEDCOM | Pedigree | 00, 01 | P0 |
| [WP-03 / PRO-8](https://linear.app/project-dacia/issue/PRO-8/wp-03-security-identity-consent-and-data-lifecycle) · [GH #4](https://github.com/tuckthomas/Project-Dacia/issues/4) | Authorization, consent, security lifecycle | Security | 00, 01, 02 contracts | P0 |
| [WP-04 / PRO-9](https://linear.app/project-dacia/issue/PRO-9/wp-04-genomic-artifact-store-marker-catalogs-and-genetic-maps) · [GH #5](https://github.com/tuckthomas/Project-Dacia/issues/5) | Genomic storage and coordinate/map layer | Storage | 00, 01 | P0 |
| [WP-05 / PRO-10](https://linear.app/project-dacia/issue/PRO-10/wp-05-consumer-dna-ingestion-and-quality-control) · [GH #6](https://github.com/tuckthomas/Project-Dacia/issues/6) | DNA ingestion, normalization and QC | Genotype | 03, 04 | P0 |
| [WP-06 / PRO-11](https://linear.app/project-dacia/issue/PRO-11/wp-06-pedigree-projection-biological-qc-and-evidence-eligibility) · [GH #7](https://github.com/tuckthomas/Project-Dacia/issues/7) | Pedigree graph projection and eligibility QC | Pedigree | 02, 05 | P0 |
| [WP-07 / PRO-12](https://linear.app/project-dacia/issue/PRO-12/wp-07-local-dna-matching-ibd-and-phasing-inputs) · [GH #8](https://github.com/tuckthomas/Project-Dacia/issues/8) | Local matching, phasing interfaces, IBD | Genetics | 04, 05, 06 | P0 |
| [WP-08 / PRO-13](https://linear.app/project-dacia/issue/PRO-13/wp-08-persistent-projects-queue-caching-and-reproducibility) · [GH #9](https://github.com/tuckthomas/Project-Dacia/issues/9) | Persistent jobs, snapshots, projects, cache | Backend | 02, 03, 04 | P0 |
| [WP-09 / PRO-14](https://linear.app/project-dacia/issue/PRO-14/wp-09-hapi2-nuclear-family-phasing-adapter) · [GH #10](https://github.com/tuckthomas/Project-Dacia/issues/10) | HAPI2 adapter and baseline | Genetics | 05, 06, 08 | P0 |
| [WP-10 / PRO-15](https://linear.app/project-dacia/issue/PRO-15/wp-10-hapi-recap-parental-assignment) · [GH #11](https://github.com/tuckthomas/Project-Dacia/issues/11) | HAPI-RECAP attribution | Genetics | 07, 09 | P0 |
| [WP-11 / PRO-16](https://linear.app/project-dacia/issue/PRO-16/wp-11-alphapeel-adapter-and-human-specific-adaptation-study) · [GH #12](https://github.com/tuckthomas/Project-Dacia/issues/12) | AlphaPeel extended-pedigree research | Genetics | 06, 08, 10 contracts | P1 |
| [WP-12 / PRO-17](https://linear.app/project-dacia/issue/PRO-17/wp-12-gigimorgan-human-pedigree-comparator) · [GH #13](https://github.com/tuckthomas/Project-Dacia/issues/13) | GIGI/MORGAN human comparator | Genetics | 06, 08, 10 contracts | P1 |
| [WP-13 / PRO-18](https://linear.app/project-dacia/issue/PRO-18/wp-13-evidence-reconciliation-confidence-and-ancestral-dataset) · [GH #14](https://github.com/tuckthomas/Project-Dacia/issues/14) | Evidence reconciliation, calibrated outputs | Genetics | 09, 10; 11, 12 for extended | P0/P1 |
| [WP-14 / PRO-19](https://linear.app/project-dacia/issue/PRO-19/wp-14-independent-validation-harness) · [GH #15](https://github.com/tuckthomas/Project-Dacia/issues/15) | Independent scientific validation harness | Validation | 00, 04 contracts; engines for final tests | P0 |
| [WP-15 / PRO-20](https://linear.app/project-dacia/issue/PRO-20/wp-15-application-shell-family-tree-and-sample-workspace) · [GH #16](https://github.com/tuckthomas/Project-Dacia/issues/16) | Frontend shell, tree and sample workspace | Frontend | 02, 03, 05 API contracts | P0 |
| [WP-16 / PRO-21](https://linear.app/project-dacia/issue/PRO-21/wp-16-genome-browser-and-reconstruction-workspaces) · [GH #17](https://github.com/tuckthomas/Project-Dacia/issues/17) | Genome browser, reconstruction UX | Frontend | 07, 08, 13 API contracts | P0 |
| [WP-17 / PRO-22](https://linear.app/project-dacia/issue/PRO-22/wp-17-ancestor-matching-and-optimal-relative-testing) · [GH #18](https://github.com/tuckthomas/Project-Dacia/issues/18) | Matching reconstructed ancestors, test prioritization | Genetics | 07, 13, 14 | P1 |
| [WP-18 / PRO-23](https://linear.app/project-dacia/issue/PRO-23/wp-18-research-exports-and-provenance-reports) · [GH #19](https://github.com/tuckthomas/Project-Dacia/issues/19) | Research exports, reproducibility reports | Backend | 03, 13, 14 | P0 |
| [WP-19 / PRO-24](https://linear.app/project-dacia/issue/PRO-24/wp-19-performance-engineering-deployment-and-disaster-recovery) · [GH #20](https://github.com/tuckthomas/Project-Dacia/issues/20) | Performance, production deployment, disaster recovery | Platform | 01, 03, 04, 08; other features for final run | P0 |
| [WP-20 / PRO-25](https://linear.app/project-dacia/issue/PRO-25/wp-20-end-to-end-integration-release-and-controlled-family-pilot) · [GH #21](https://github.com/tuckthomas/Project-Dacia/issues/21) | E2E, release, controlled family pilot | QA/lead | 02–10, 13–19; 11–12 for R3 | P0 |

## Status and waves
- Wave A: WP-00 ready for discovery; WP-01 scaffold preparation and WP-14.A validation design can proceed against provisional contracts. G0 integration remains blocked pending review.
- Wave B–H: see plan §18.1; do not integrate before prerequisites pass. Independent research and mock design may proceed where permitted.
- Agents are role assignments, not actual GitHub user assignments. Do not claim a sub-agent has run without an actual execution record.
- All epics open at migration; WP-00 and WP-01 In Progress, remaining 19 Backlog. Use live Linear status and evidence, not percentage-complete guesses.
- Hard integration prerequisites are native blocking relations. Contract-only, validation-dependent and optional extended-engine prerequisites remain related links and explicit descriptions so baseline work is not incorrectly blocked. One primary milestone per issue; plan §18 governs all applicable gates.

## Gate state
| Gate | Initial state | Evidence needed |
|---|---|---|
| G0 | BLOCKED | Approved ADRs, pinned candidates, licenses, validation protocol |
| G1 | BLOCKED | Verified runnable foundation and synthetic fixtures |
| G2 | BLOCKED | Independent security/consent/restore review; owner authorization |
| G3 | BLOCKED | QC, pedigree eligibility and IBD validation |
| G4 | BLOCKED | Nuclear reconstruction and masked truth tests |
| G5 | BLOCKED | Held-out human validation and matching calibration |
| G6 | EXPERIMENTAL ONLY | Comparative validation and license approvals |
| G7 | BLOCKED | E2E, security, scientific and release approvals |

Source of truth for criteria: plan §18. Update only with test/approval evidence.
