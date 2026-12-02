# ADR-015 — Immutable observations and dependency invalidation

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Backend / genetics | Security, science and QA | WP-00, WP-03, WP-05, WP-06, WP-08, WP-13 |

## Context and options

People can have discordant tests and revised relationships. A new observation, engine, map or consent decision can change what may be computed, reused or accessed.

In-place replacement makes historical comparisons ambiguous. Full recomputation is simpler but expensive. Immutable versions and explicit input dependencies support safe reuse where independence has been demonstrated.

## Proposed decision and consequences

Preserve original tests and each normalized version. Build merged observation sets only through an explicit conflict policy with source provenance. Freeze selected relationship and sample revisions, resources, engine, evidence, parameters and authorization scope for every run. Track approved and latest-attempt pointers separately.

A changed relationship can affect an entire connected phase context. A revoked source restricts descendant artifacts, queues, cache, read and export. Serialize revocation and canonical publication on the same authorization generation. Validate its value inside the transaction that advances the approved pointer. Historical metadata can describe a past computation subject to retention and access policy.

## Migration and rollback

Publish corrected data as new versions; move an approved pointer only after validation and current authorization. Revert a selection to an eligible prior version. Consent withdrawal remains effective across such a rollback.

## Evidence and open decision

The synthetic schema shows pinned profile revisions and sealed graph alternatives. Derived genetic lineage, cache invalidation and consent propagation await the respective packages.

Backend and science to demonstrate duplicate/swap handling, conservative invalidation, an unchanged past run and reproducible diffs. Security to test withdrawal during publication, cached reads and restore.

[Master plan §§5.1–5.3, 10–12, 19](../plan.md) · [Discovery register](../discovery.md) · [Pedigree SQL prototype](../../prototypes/pedigree/README.md)
