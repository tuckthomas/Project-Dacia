# Synthetic development checkpoint

Draft PR [#23](https://github.com/tuckthomas/Project-Dacia/pull/23) builds on [#22](https://github.com/tuckthomas/Project-Dacia/pull/22). The latter contained an API liveness route, an idle worker, an unconnected database and a two-generation generator. The demo now reads a generated, four-generation pedigree from PostgreSQL. Its observable contract is in [OpenAPI](../../api/demo.openapi.json).

| Work package | Delivered for review | Evidence |
|---|---|---|
| PRO-5 / WP-00 | Fifteen proposed ADRs, source and license audit, owner’s BYOE evaluation direction, local engine capability discovery | [Decisions](../adr/README.md), [inventory](../science/engine-inventory.md), [discovery CLI](../../engines/adapters/README.md), [notices](../../engines/registry/NOTICES.md) |
| PRO-6 / WP-01 | Locked development stack, database-backed readiness, synthetic fixture, repeatable CI and source SBOM | Six Rust API tests include migration rollback and fixture tamper rejection. The same stored row and fixture checksum survived database and API restarts. [Runbook](development.md) |
| PRO-7 / WP-02 | Isolated PostgreSQL schema trial with citations, typed relationships and immutable published snapshots | Separate implementation and review runs covered RLS, five concurrency cases, rollback and fresh reapply. [Schema and measurements](../../prototypes/pedigree/README.md) |
| PRO-8 / WP-03 | Consent/lineage decision prototype and development threat model | Nine synthetic tests cover workspace restrictions, expiration, revocation and publication. [Threat model](../security/development-threat-model.md) |
| PRO-9 / WP-04 | Provisional marker catalog and lossless partial-copy contract | Scalar vectors test missing copies, allele evidence order, phase and probability checks. [Contract](../../prototypes/markers/README.md) |
| PRO-19 / WP-14 | Independent blinded-study design and scalar evaluator | Eleven tests cover hand-counted metrics, seeded panels and descendants in the same transmission branch. [Evaluation design](../science/validation.md) |
| PRO-20 / WP-15 | Read-only profile browser, interactive graph and table | Eight Chromium tests passed on the native and Compose stacks. The mobile fit-to-view regression is covered. [Browser suite](../../tests/web/README.md) |

## Decisions and continuation

1. **Reconcile Linear.** Attach this PR and the owner’s [ADR-011 direction](../adr/ADR-011-distribution.md) to PRO-5. Link the evidence above on the corresponding issues. The Linear connection was unavailable during this checkpoint. Leave issue and gate status for independent acceptance.
2. **Review G0.** Reviewers should sign or return individual ADRs, approve reference/map semantics and terms, and ratify study cohorts, metric denominators and thresholds. The owner still needs to select the core license after review, private deployment controls, retention, and target hardware. A [rights-holder inquiry](recap-rights-inquiry.md) is prepared. The beta can proceed without HAPI-RECAP.
3. **After applicable contract approval**, move the reviewed pedigree schema into versioned application migrations in PRO-7. Implement authenticated, workspace-scoped people and relationship operations with cross-workspace denial tests before enabling writes in the UI. Until then, the executable schema trial and read-only demo use separate database schemas.
4. **Science and release.** Future adapter tests must preserve single-copy information and unresolved parental orientation. Have an independent evaluator check leakage before a blinded run. Human validation, real-data use, and public release each require their own evidence and approval.

Generate the source-level SPDX dependency inventory with `bash scripts/sbom.sh > project-dacia.spdx.json` from a committed checkout. This covers detected packages in the source distribution. Runtime images, externally supplied engines and reference data each need their own artifact-specific inventory and license review before distribution.
