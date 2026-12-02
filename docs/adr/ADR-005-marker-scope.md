# ADR-005 — Marker scope and ploidy

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Genotype / storage | Independent science and backend | WP-00, WP-04, WP-05, WP-09, WP-13 |

## Context and options

Available tools and inheritance assumptions differ for autosomal SNPs, sex chromosomes and multiallelic variants. One inherited allele copy can be known even when its partner is missing.

A universal diploid matrix would misinterpret some regions. A fully general validated inference model would expand the baseline substantially. A limited canonical catalog with explicit extension points provides a testable first interface.

## Proposed decision and consequences

Admit validated biallelic autosomal SNPs to the P0 catalog. Persist ploidy, known-copy mask, call and phase state independently. Record exclusions and original marker identities. Maintain distinct reasons for absent assay coverage, unresolved evidence and an observed no-call.

IBD, export and accuracy calculations must respect the eligible marker denominator. A partial copy stays partial through format adapters.

## Migration and rollback

Introduce new locus/ploidy classes in a versioned catalog with their own validation and migration fixtures. Existing artifacts retain their scope and decoder.

## Evidence and open decision

Plan §5.2 supplies candidate two-bit codes and explicitly calls for independent PLINK translation. A general chromosome model has no project validation evidence yet.

Science and storage to review admission rules, codec mappings and round trips for one known allele, unphased heterozygotes and unsupported chromosomes before G1.

[Master plan §§1.2, 2.1, 5.2](../plan.md) · [Discovery register](../discovery.md)
