# Execution backlog

Each epic is a GitHub issue containing the checklist from [plan §8–16](plan.md), including original acceptance criteria. These issues are the initial dependency board; no GitHub Projects board is required to use them.

| ID / issue | Deliverable | Owner role | Integration prerequisites | Priority |
|---|---|---|---|---|
| [WP-00 (#1)](https://github.com/tuckthomas/Project-Dacia/issues/1) | Discovery, licenses, ADRs, execution contracts | Lead | None | P0 |
| [WP-01 (#2)](https://github.com/tuckthomas/Project-Dacia/issues/2) | Repository, CI, baseline Compose | Platform | 00 | P0 |
| [WP-02 (#3)](https://github.com/tuckthomas/Project-Dacia/issues/3) | Native pedigree/database/GEDCOM | Pedigree | 00, 01 | P0 |
| [WP-03 (#4)](https://github.com/tuckthomas/Project-Dacia/issues/4) | Authorization, consent, security lifecycle | Security | 00, 01, 02 contracts | P0 |
| [WP-04 (#5)](https://github.com/tuckthomas/Project-Dacia/issues/5) | Genomic storage and coordinate/map layer | Storage | 00, 01 | P0 |
| [WP-05 (#6)](https://github.com/tuckthomas/Project-Dacia/issues/6) | DNA ingestion, normalization and QC | Genotype | 03, 04 | P0 |
| [WP-06 (#7)](https://github.com/tuckthomas/Project-Dacia/issues/7) | Pedigree graph projection and eligibility QC | Pedigree | 02, 05 | P0 |
| [WP-07 (#8)](https://github.com/tuckthomas/Project-Dacia/issues/8) | Local matching, phasing interfaces, IBD | Genetics | 04, 05, 06 | P0 |
| [WP-08 (#9)](https://github.com/tuckthomas/Project-Dacia/issues/9) | Persistent jobs, snapshots, projects, cache | Backend | 02, 03, 04 | P0 |
| [WP-09 (#10)](https://github.com/tuckthomas/Project-Dacia/issues/10) | HAPI2 adapter and baseline | Genetics | 05, 06, 08 | P0 |
| [WP-10 (#11)](https://github.com/tuckthomas/Project-Dacia/issues/11) | HAPI-RECAP attribution | Genetics | 07, 09 | P0 |
| [WP-11 (#12)](https://github.com/tuckthomas/Project-Dacia/issues/12) | AlphaPeel extended-pedigree research | Genetics | 06, 08, 10 contracts | P1 |
| [WP-12 (#13)](https://github.com/tuckthomas/Project-Dacia/issues/13) | GIGI/MORGAN human comparator | Genetics | 06, 08, 10 contracts | P1 |
| [WP-13 (#14)](https://github.com/tuckthomas/Project-Dacia/issues/14) | Evidence reconciliation, calibrated outputs | Genetics | 09, 10; 11, 12 for extended | P0/P1 |
| [WP-14 (#15)](https://github.com/tuckthomas/Project-Dacia/issues/15) | Independent scientific validation harness | Validation | 00, 04 contracts; engines for final tests | P0 |
| [WP-15 (#16)](https://github.com/tuckthomas/Project-Dacia/issues/16) | Frontend shell, tree and sample workspace | Frontend | 02, 03, 05 API contracts | P0 |
| [WP-16 (#17)](https://github.com/tuckthomas/Project-Dacia/issues/17) | Genome browser, reconstruction UX | Frontend | 07, 08, 13 API contracts | P0 |
| [WP-17 (#18)](https://github.com/tuckthomas/Project-Dacia/issues/18) | Matching reconstructed ancestors, test prioritization | Genetics | 07, 13, 14 | P1 |
| [WP-18 (#19)](https://github.com/tuckthomas/Project-Dacia/issues/19) | Research exports, reproducibility reports | Backend | 03, 13, 14 | P0 |
| [WP-19 (#20)](https://github.com/tuckthomas/Project-Dacia/issues/20) | Performance, production deployment, disaster recovery | Platform | 01, 03, 04, 08; other features for final run | P0 |
| [WP-20 (#21)](https://github.com/tuckthomas/Project-Dacia/issues/21) | E2E, release, controlled family pilot | QA/lead | 02–10, 13–19; 11–12 for R3 | P0 |

## Status and waves
- Wave A: WP-00 ready for discovery; WP-01 scaffold preparation and WP-14.A validation design can proceed against provisional contracts. G0 integration remains blocked pending review.
- Wave B–H: see plan §18.1; do not integrate before prerequisites pass. Independent research and mock design may proceed where permitted.
- Agents are role assignments, not actual GitHub user assignments. Do not claim a sub-agent has run without an actual execution record.
- All epics open. Use issue checklists and linked evidence, not percentage-complete guesses.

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
