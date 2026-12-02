# Project Dacia — agent operating instructions

## Mission and authority
Build an independent, self-hosted genetic genealogy and ancestral genome reconstruction platform. The controlling implementation specification is [docs/plan.md](docs/plan.md), version 1.0. Read it in full before assigning or implementing work. This file operationalizes the plan; it does not override it. For unresolved conflicts, stop and record a decision request in WP-00.

- Repository: `tuckthomas/Project-Dacia`; **private** until the owner explicitly approves an early-beta public release. No visibility, access, license or publication changes without approval.
- Start with the modular Rust/Axum/PostgreSQL backend, isolated computational workers and React/TypeScript/Vite frontend proposed in the plan. GEDCOM is an interchange format; neither webtrees nor Gramps is a dependency.
- Genetic inference is research-grade. HAPI2 + HAPI-RECAP are baseline candidates; AlphaPeel and GIGI/MORGAN are experimental comparators until validation and license gates pass. Never silently fabricate a missing call, phase, result or test.
- **No real genetic data, pedigree identifiers, family records, secrets or private test files in Git, hosted CI, model prompts, external services or logs.** Use generated synthetic fixtures only. Do not enable actual uploads until G2, sample-specific authorization and private deployment approval.
- No medical, forensic identity, or paternity determinations; do not submit reconstructed genotypes as measured commercial tests.

## Work tracking and source of truth
- [Linear Project Dacia](https://linear.app/project-dacia/project/project-dacia-4915ffa890e9) is authoritative for issue status, dependencies, milestones, priorities, assignments and agent handoffs. GitHub is authoritative for code, PRs, test evidence and versioned specs.
- Consult [docs/backlog.md](docs/backlog.md) for the WP-to-PRO mapping. Before work, read the corresponding Linear issue, its blockers and milestone. Create subtasks in Linear, not duplicate GitHub issues. Existing GitHub issues are historical cross-references.
- Include the Linear identifier and stable WP ID in new branch names, commits and PR descriptions (e.g. `PRO-6/wp-01-bootstrap`, `PRO-6 WP-01: ...`). Use a non-closing reference such as `Refs PRO-6` until independent acceptance; do not use automatic closure before gate evidence.
- Record actual progress, PR links, test results and blockers in Linear. Review and reconcile manually until native GitHub synchronization is installed and verified. Do not assume merging a PR passes a scientific or security gate.
- No real genetic data, family identifiers, credentials or private samples in Linear. Do not change workspace or repository access without approval.

## Start here
1. Read [master plan](docs/plan.md), [issue backlog](docs/backlog.md), [discovery register](docs/discovery.md), and [ADR register](docs/adr/README.md).
2. Inspect the linked work package, requirements, owner role, prerequisites, acceptance tests and relevant gates. Do not treat a checkbox or proposal as evidence of completion.
3. Keep `main` as the only long-lived branch. When a change needs a PR, use one short-lived branch off `main` and target `main`. All agents contributing to the change share that branch. Put related follow-ups in the same PR, then merge and delete the branch before starting the next PR. Coordinate parallel edits and shared contracts with the lead.
4. Follow the plan §7 assignment and handoff templates. Include allowed paths, inputs, outputs, security restrictions, review role, stop conditions and dependencies.
5. Record commands actually executed, pass/fail results, exact dependency revisions, reproducible seeds, limitations and artifacts. If tests cannot run, say so. Never self-certify scientific or security acceptance.
6. Lead agent integrates changes only after applicable prerequisites and independent review. Do not close issues or tick gates based solely on code being present.

## Roles and path ownership (initial)
| Role | Primary paths | Required review |
|---|---|---|
| Lead | docs/plan.md, docs/adr/, docs/backlog.md | Owner / architecture |
| Backend | apps/api/, crates/domain/, crates/persistence/, crates/orchestration/, api/ | Security, QA |
| Pedigree | crates/pedigree/, migrations/ (coordinated), pedigree fixtures | Science, backend |
| Genotype/storage | crates/genotype-io/, crates/genotype-core/, crates/genetic-maps/, schemas/ | Science, backend |
| Genetics methods | crates/ibd/, crates/inference/, engines/adapters/ | Independent science |
| Scientific validation | docs/science/, tests/science/, synthetic truth fixtures | Lead, independent reviewer |
| Frontend | apps/web/ | UX/accessibility, backend |
| Security/platform | apps/worker/, crates/authz/, infra/, scripts/, docs/security/ | Backend, lead |
| QA | tests/, benchmarks/, release checklists | Lead |

Separate observed calls, inherited coverage, reconstructable genotypes, inferred calls, and unresolved values. Maintain immutable input/output manifests, source and coordinate conventions, consent-aware dependency invalidation, and independent held-out truth. A private repo is not a secure storage location for DNA.

## Execution and review checklist
- [ ] Relevant WP issue, scope and dependency status identified.
- [ ] ADR/contract decisions approved or explicitly provisional; no unapproved integration.
- [ ] Changes isolated; no credentials or human genotypes.
- [ ] Unit, integration, failure and permission tests recorded as appropriate.
- [ ] Docs, migrations and compatibility updated.
- [ ] Independent reviewer identified; gate evidence attached; no unsupported claims.
- [ ] Handoff and downstream effects recorded.

## Handoff template
```markdown
## WP-XX.Y handoff
- Status / commit / PR:
- Implemented requirements:
- Changed files and migrations:
- Contract changes and compatibility:
- Commands executed and test results:
- Scientific/benchmark artifacts:
- Security review / synthetic fixture confirmation:
- Known gaps, assumptions and regressions:
- Blocking dependencies or owner decisions:
- Next integration action / reviewer:
```

When unavailable, mark a gate BLOCKED rather than inventing sub-agents, reviews, test outcomes, or approvals.
