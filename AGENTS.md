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

## Readable interface and tree workspace (WP-15 / PRO-20)

- Use the shared `--text-*` roles in `apps/web/src/styles.css` for all visible interface text. At a standard 16px browser default the minimum is 18px, controls are 19px, and body text, inputs, table values and tree names are at least 20px. Keep the role hierarchy and respect larger browser font preferences. Wrap content, enlarge its container or provide scrolling when space is limited.
- Give the demo and each study a directly reachable full-page tree. Open to the whole pedigree with the focal person's relatives nearby. The default canvas must use at least 95% of the viewport width and 80% of desktop or 75% of phone/tablet height. Keep the center unobstructed and open search and profile details on demand. Preserve keyboard navigation, the relationship table and panning. At overview scale use a single zoomable map with a visible location rectangle, a keyboard return to readable cards and a searchable directory.
- Vite checks typography on startup, edits and production builds. Run `pnpm --dir apps/web check:ui` and the Chromium suite in `tests/web/test_readability.py` when changing the UI. Extend its route/state coverage when adding a screen. The **UI readability / Typography and tree workspace** workflow runs on pushes and pull requests. Keep both source and rendered checks passing before merging UI changes.

### Forbidden UI Patterns

- Never use `text-xs`, `text-[10px]`, `text-[11px]`, `text-[12px]`, or `text-[13px]`, including responsive/state prefixes and template literals. Font-size utilities and arbitrary font sizes are forbidden; use the shared rem typography roles. Do not lower the existing 18px note, 19px control or 20px body floors to the 14px absolute audit minimum.
- Never render static metadata as a decorative pill: no `rounded-full` plus tinted backgrounds for counts, statuses, categories or labels. Use plain text and spacing. `ActionTag` requires an actual `onClick` or `onRemove` action; it has no decorative or soft variant. Avatars and non-text graphics are not metadata badges.
- Never nest bordered content cards. Use one `Surface` section and borderless `variant="inset"` groups, whitespace or a single divider inside it. Form controls and separately positioned dialogs/popovers keep their own interactive boundaries.
- Use `Text` with only `body`, `label`, `heading` or `mono` variants for shared text primitives. No `xs`/`sm` size prop, local font-scale override, CSS transform or zoom may shrink visible text below its semantic role. Keep native headings, labels, tables and buttons semantic.

### Font-scaled tree geometry

- Measure the tree's rem unit with `getBoundingClientRect().width / 16` and observe both the measuring element and viewport with `ResizeObserver`. Recompute after browser root-font and viewport changes, including changes after mount.
- Store layout coordinates, centering targets and remembered zoom locations in unscaled layout units. Convert at the DOM boundary with the current measured unit and zoom. Any viewport centering, layout/ElkJS coordinate conversion, fit calculation or zoom calculation must use that unit; a mount-only centering effect is forbidden.
- Verify focal-card containment, non-overlapping node cards and selection/fit/return navigation at 100%, 150% and 200% root font size, both before navigation and after the tree has mounted. Test all full-page family-tree routes and keep the global rendered text/pattern audit passing. Add failing fixtures for new guard rules.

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
