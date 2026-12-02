# ADR-012 — Research export identity and permissions

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Backend / security | Owner and independent science | WP-00, WP-03, WP-13, WP-18 |

## Context and options

Some interchange formats lose one-copy or phase uncertainty. External matching services can impose additional restrictions. Authorization for local analysis does not authorize a transfer.

Rich VCF/BCF with a companion manifest can carry research provenance. Flat genotype tables are easier to exchange but lose some states. Restrict a format to states it can represent faithfully and preserve the rest in a labeled companion.

## Proposed decision and consequences

Label measured, reconstructed and imputed data explicitly. Version the export policy, masks, catalog, target, run and permitted use. Require an export-specific consent check over contributing samples and a private auditable download. Keep external service decisions explicit with current terms.

Unrepresentable diploid calls remain missing in the main file. A companion records partial copies and evidence. Previously downloaded copies require separately documented withdrawal procedures.

## Migration and rollback

Disable an exporter or increase its format version on an incompatible change. Regenerate from an authorized immutable run and retain the old export record under retention policy.

## Evidence and open decision

Plan WP-18 documents format limits and rejects commercial test impersonation. No service permission or compatibility has been established by this ADR.

Owner to approve file classes, external-use restrictions and withdrawal handling. Science and security to test independent round trips for partial calls, refusal after revocation and private audit records.

[Master plan §§1.1–1.2, 15, 19](../plan.md) · [Discovery register](../discovery.md)
