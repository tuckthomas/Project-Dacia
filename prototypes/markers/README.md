# WP-04 marker and partial-copy contract

Proposed under PRO-9 and PRO-5 WP-00.6 for FR-04 and NFR-02/03/12. The Python reference covers SNP identity, intervals, scalar allele masks and optional raw genotype probabilities. All examples use a hand-authored synthetic assembly. G0 and G1 require science, storage and backend review before integrating a format. [Plan §§5.2, 9 and 18.2](../../docs/plan.md)

## Marker identity and comparability

A catalog declares a versioned assembly and canonical forward strand. Each key consists of that assembly, numbered autosome 1–22, one-based position, REF and ALT. Each allele must be a different single A/C/G/T base. A position at base 1 spans [0, 1) internally. Sort by numeric chromosome and position. Quarantine repeated sites, including records with different ALTs at the same position, before building a P0 catalog. Store rsID aliases, original build/coordinate, source alleles, strand and resolution evidence in a separately versioned annotation artifact. Provenance distinguishes a verified forward-strand A/T SNP from an ambiguous strand that must be excluded. A production normalizer must check REF against the pinned assembly resource.

The test digest is SHA-256 of compact ASCII JSON with no line terminator. The array contains the literal `dacia.marker-catalog.v0`, the assembly version and the ordered array of `[chromosome,position1,ref,alt]` rows. Compare catalog hashes before comparing call arrays. An intersection across catalogs requires an explicit key-checked reindexing artifact. Pin the ordered sample index, annotation digest, reference manifest, mask policy and workspace-scoped dataset versions alongside the catalog. The fixture shares no sample index with a worker. [Scalar model](scalar.py) · [Test vectors](synthetic.json)

## Copy, genotype and evidence records

| Field | Meaning in this proposal |
|---|---|
| Ploidy and alleles | P0 uses exactly two slots. 0 means REF, 1 means ALT, and null means unknown. For unphased records sort known indices first, followed by nulls. This ordering has no biological interpretation. For phased records preserve local haplotype slot order. |
| `diploid_code` | Internal two-bit integer 0 = 0/0, 1 = 0/1, 2 = 1/1, 3 = incomplete or missing. Both slots must have accepted allele values under the frozen dataset/view policy for a complete code. The code alone cannot distinguish imputation, observation or inherited support. |
| `known_mask` and `alt_mask` | Bit 0 refers to slot 0, bit 1 to slot 1. An ALT bit requires the matching known bit. Count known bits for accepted copy count under that policy. Count inherited support only from eligible copy evidence. Inconsistent diploid codes and masks are invalid. |
| Missing reason | A zero-copy projection requires one of `unresolved`, `not_assayed`, `no_call`, `conflict` or `excluded`. Preserve original observations, competing evidence and reason-specific QC before projection. |
| `phase_set` | Nullable, scoped by dataset, pedigree/family context and chromosome. A non-null ID permits within-block slot order. Parent identity requires a separate assignment with supporting evidence. |
| Parent assignment | Each block references the source nuclear family, local candidate, orientation and evidence IDs. Encode unassigned, supported or conflicting attribution. Keep unresolved blocks outside named-parent datasets until supported. |
| Evidence | Sort each unphased allele together with its evidence IDs. Link each accepted copy, diploid decision, phase and assignment to its evidence IDs and source artifact/version. Record observed, Mendelian, transmission, IBD or statistical support, original raw calls/scores, dependencies, QC reasons, and any calibration version. Distinguish measured and reconstructed dataset kinds even for identical alleles. |
| GP | Optional three finite numbers in REF/REF, REF/ALT, ALT/ALT order, each in [0,1], sum within 1e-6. This tolerance applies to the scalar fixture. Store method, raw/calibrated status, provenance and any calibration cohort. Do not promote a hard call to GP or a GP to evidence of transmission. |

For one known ALT and unknown phase, the scalar is (3, 1, 1). For two known ALT copies it is (2, 3, 3). For a known ALT on only the second local haplotype it is (3, 2, 2) plus the local phase-set ID. All three are distinct. Production encoding must preserve the masks and metadata as well as the two-bit diploid code. T-005 covers exactly this distinction. [Upstream VCF projection hazard](../../docs/science/engine-inventory.md)

VCF can express 1/. and .|1 with appropriate metadata. PLINK BED cannot represent partial genotypes or local phase. A two-copy-only consumer receives missing at a partial site and a companion copy mask where the policy permits. Check BIM A1/A2 against REF/ALT and explicitly translate BED's bit mapping. Full VCF/BCF and PLINK round trips (T-025) remain WP-04.5 work.

## Segment and artifact boundary for review

A segment identifies both dataset versions, optional local haplotype IDs, assembly, catalog hash, chromosome, zero-based half-open bp interval, class (IBS, IBD1, IBD2 or unclassified), gap mask, supporting run and evidence IDs. A start or end in cM also requires the map digest, build, sex/averaged model and interpolation rule. Preserve original endpoints and units. Convert an upstream inclusive first/last marker-index pair by catalog lookup before deriving a bp interval. For allelic or map gaps without a supported bridge, split or leave the interval unmapped. For ambiguous or contradictory parent anchors retain the original evidence with unresolved assignment.

An eventual indexed layout needs a versioned magic/header, format version, assembly and catalog digest, sample-order digest and counts, ploidy/model, block index and bounds, codec, byte order, payload length and checksum. Readers validate lengths, offsets, catalog identity and masks before exposing calls. The Python scalar is a logical reference. Physical packing, atomic encrypted storage, binary reader limits, map interpolation, interoperability, and throughput measurements belong to integrated WP-04 after contract review.

## Reproduce the design checks

From the repository root with Python 3.10 or later, run the following command.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s prototypes/markers -v
```

Eight tests passed on Python 3.12.14. The fixed fixture covers 12 hand-specified call cases and three loci. A reversed heterozygote keeps its synthetic transmission and imputation evidence attached to the correct copies after canonicalization and decoding. Additional tests enumerate all eight nonempty ordered diploid slot patterns over REF, ALT and missing, and reject mismatched catalogs, malformed masks, invalid probabilities and unsupported loci. The fixture is deterministic and uses no random seed. This is encoding evidence for T-005 and portions of T-010/T-015/T-029. Error calibration and reconstruction accuracy need independent WP-14 evaluation.
