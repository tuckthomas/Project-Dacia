# ADR-004 — Reference assembly and coordinate conventions

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Storage / genetics | Owner and independent science | WP-00, WP-04, WP-05, WP-07 |

## Context and options

Consumer arrays can share an rsID while reporting alleles at different positions or orientations. Engines and maps can depend on a particular human assembly.

GRCh37 may align with legacy inputs and some tools. GRCh38 is the plan's candidate for new canonical catalogs. Parallel isolated catalogs avoid ambiguous conversion but increase benchmark, storage and compatibility work.

## Proposed decision and consequences

Propose GRCh38, subject to resource availability and rights. Carry assembly, chromosome, one-based variant position and validated REF/ALT in each key. Use zero-based half-open intervals for tracks. Preserve the source key, strand, mapping chain, FASTA digest and mapping outcome.

Quarantine ambiguous mappings, missing resources and reference mismatches. Tool-specific GRCh37 datasets retain distinct catalog IDs and require a documented conversion boundary.

## Migration and rollback

Changing the default creates new catalogs, maps and derived datasets. Keep prior resource hashes and source coordinates for reproducibility. Never reinterpret persisted positions under a new assembly.

## Evidence and open decision

The plan specifies locus and interval conventions. Synthetic conversions can test indexing arithmetic. No reference accession, human map or rights decision is ratified here.

Owner and science to choose the exact assembly accession/patch, FASTA, chain and sex-specific or average map releases after terms review. Verify single-base boundaries, allele flips, multi-hit mappings and map units.

[Master plan §§5.2, 9–10](../plan.md) · [Discovery register](../discovery.md)
