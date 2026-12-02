# A masked reconstruction of Countess Claudine Rhédey

This example asks how much more can be recovered when three children's other parent and then the target's own parents become available. The historical pedigree links Claudine Rhédey to her husband, their three children and the next generation of the Teck family. Every DNA call in this directory was simulated. The sources support the family relationships. [Pedigree](pedigree.json) · [Historical evidence](SOURCES.md) · [GEDCOM 7](transylvania.ged)

## What the relatives established

Claudine's two synthetic reports supplied comparison calls at **2,454 of the 2,464 catalog loci**. Every stage below uses these same loci. The direct rule enumerates the target genotypes that remain consistent with all typed family members under error-free Mendelian inheritance.

| Relatives providing simulated calls | Direct complete | Exactly one allele established | Neither allele established | Correct complete AlphaPeel calls / complete calls at GP ≥0.90 |
|---|---:|---:|---:|---:|
| Three children | 119 (4.85%) | 1,786 | 549 | 120/120 |
| Three children and their father | 462 (18.83%) | 1,733 | 259 | 462/462 |
| Three children, their father and both of Claudine’s parents | 1,037 (42.26%) | 1,325 | 92 | 1,037/1,037 |

Adding the children's father resolved 343 further complete genotypes. Adding Claudine's parents resolved another 575. The direct one-allele statements also matched the simulated truth at every scored locus where they were made. Disabling AlphaPeel's founder-phase heuristic reduced the children-only complete count to 119 and left the other two complete counts unchanged. The one additional children-only default call had only one allele established by the direct constraints. These counts describe a single error-free simulation. Equality to truth here provides no independent human calibration. [Measured results](result.json)

At **rs17162987** on chromosome 1, all three children carry T/C. With only those observations, Claudine could have T/T, T/C or C/C. Their father Alexander has T/T, so the children must have received C from her. Claudine's own father László has C/C and her mother Ágnes has T/T. Together they establish T/C, which matches her withheld simulated call. This is the first locus in catalog order that progresses from neither allele established through one allele to a complete genotype. [Input files and IDs](manifest.json) · [Locus coordinates](markers.tsv)

## Files and assay model

Each person has an AncestryDNA-style tab-separated report and a MyHeritage-style CSV. Stable synthetic IDs join the reports to the historical labels in the manifest. Both formats derive from the same simulated diploid genome and use forward-strand alleles on the 2,464-SNP GRCh37/hg19 marker panel shared with the Wallachian example. The vendor masks omit different sites. At uncalled assayed sites the TSV uses 0/0 fields and the CSV uses --. [Manifest and sample paths](manifest.json) · [Marker catalog](markers.tsv) · [Panel provenance](../wallachia/README.md)

Only source-supported biological edges transmit simulated haplotypes. The generator uses seed 1476, independent artificial founder haplotypes, invented per-marker frequencies, and a constant 1 cM/Mb transmission map. The names, historical period and human allele frequencies do not enter allele generation. Consumer-style syntax is provided for local parser tests. These files have no measured historical DNA or consumer-test provenance.

## Reproduce the comparison

Run the checks from the repository root.

```sh
python3 scripts/generate_transylvanian_dna.py --check
python3 fixtures/synthetic/transylvania/study.py --check
```

The first check recreates the catalog, all vendor-style reports, GEDCOM and manifest in memory. Omit `--check` to write them. The second check verifies report hashes and recomputes every score from published target probability rows and the union of the two public target reports. For an independently authorized local AlphaPeel 1.4.0 installation, the following command reruns all six fits in private temporary directories and compares their predictions and results byte for byte with the published files.

```sh
python3 fixtures/synthetic/transylvania/study.py --fit "$ALPHAPEEL_BIN" --check
```

The engine receives the pedigree and genotypes of only the listed relative samples. The scorer opens Claudine's comparison assays after the fits finish. The study uses upstream single-locus peeling, five cycles and six-decimal genotype probabilities. It repeats each stage with only `-no_phase_founder` changed. Each process uses one compute thread. No executable or source from the upstream engine is packaged. [Protocol](PROTOCOL.md) · [Frozen target probabilities](target_predictions.csv.gz) · [Scores, inputs and hashes](result.json)

The recorded runs used CPython 3.12.14, AlphaPeel 1.4.0, NumPy 2.2.6, Numba 0.61.2 and llvmlite 0.44.0 on Linux x86_64. The separately installed AlphaPeel wheel SHA-256 was `84e6d3a56622bbf1ed96acaeff08a8ced0c88faef2fda15175d35b7c45e96699`. The result records the input and full output SHA-256 for each of the six fits. A second run of all six external processes reproduced the published prediction panels and result file byte for byte. [Engine license inventory](../../../docs/science/engine-inventory.md)
