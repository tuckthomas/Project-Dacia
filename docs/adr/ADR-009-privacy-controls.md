# ADR-009 — Deployment trust boundary, keys and retention

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Security / platform | Owner and independent security reviewer | WP-00, WP-03, WP-08, WP-18, WP-19 |

## Context and options

Living-person identities, relationships, inferred genotypes, worker intermediates and backups require protection. Consent can differ across samples from the same person.

A local account system fits an offline host but requires safe recovery and revocation. A private identity provider can centralize those operations but creates a deployment dependency. Filesystem encryption and per-artifact envelopes provide different rotation and deletion properties.

## Proposed decision and consequences

Propose a private single-node topology, least-privilege roles, purpose-specific sample grants, scoped worker credentials, authenticated transport, encrypted artifacts/scratch/backups and redacted logs. Bind derived reads and exports to the effective grants of their contributing samples.

Withdrawal restricts further uses immediately under the chosen policy. Physical deletion and backup expiry need explicit schedules and recovery guarantees. Previously delivered exports require a documented handling policy.

## Migration and rollback

Version policies and keys, rewrap artifacts where supported, rehearse independent key recovery, and reapply revocations when restoring a backup. Keep real-data ingress gated until the owner approves deployment and each sample.

## Evidence and open decision

The schema prototype tests only database workspace checks. The threat model, operational key custody and independent restore exercise require separate evidence.

Owner to select host/network, authentication and recovery, key custody, retention periods, authorized roles and jurisdictional review. Independent reviewer to test isolation, revocation and encrypted restore for G2.

[Master plan §§5.1, 9, 19–20](../plan.md) · [Discovery register](../discovery.md)
