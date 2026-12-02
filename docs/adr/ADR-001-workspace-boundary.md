# ADR-001 — Workspace and identity boundary

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Lead / pedigree | Owner and security | WP-00, WP-02, WP-03, WP-08 |

## Context and options

A researcher needs to keep independent trees, including living and untested people, without coupling local identity to a file format. The owner has confirmed standalone deployment and private source.

A global tree would force identity reconciliation across researchers. A database per workspace isolates storage but multiplies backups and upgrades. Workspace keys in one PostgreSQL database support transactional checks and independent trees on one node.

## Proposed decision and consequences

Use stable opaque person IDs scoped to a workspace. Keep identifying revisions and external GEDCOM mappings separate. Require the workspace in foreign keys and authorization checks. A change in a source document's IDs goes through merge review. The prototype maps distinct trusted PostgreSQL principals to workspace memberships. Before using pooled connections, bind the authenticated actor and authorized workspace in the transaction and verify identity reset across checkouts.

Cross-tree import requires an explicit mapping and permission decision. A researcher can select an earlier profile revision when reproducing a pedigree.

## Migration and rollback

Retain original document identifiers and a mapping log. Moving a workspace to its own database should preserve IDs, snapshot lineage and restrictions.

## Evidence and open decision

The synthetic SQL prototype checks workspace-scoped references and restricted-role reads and writes. Application-level permissions, sample consent and cross-workspace copy policy await WP-03.

Owner to confirm whether one installation serves multiple separate workspaces and who can administer each. Security to review cross-workspace reads, writes, indirect lookups and backup restoration.

[Master plan §§1.1, 3.3, 5.1, 19](../plan.md) · [Discovery register](../discovery.md) · [Pedigree SQL prototype](../../prototypes/pedigree/README.md)
