# HAPI2 and HAPI-RECAP on the fictional Olt family

Both study arms used 2,464 GRCh37 autosomal markers and the same **2,458 eligible comparison sites** at seed 74001. The re-scoring script independently checks the source mask against the union of Elena’s two fictional assays and the [original Olt study](../../../../fixtures/synthetic/olt/PROTOCOL.md). Predictions, parental source links and independent anchor decisions were fixed before the target calls were opened. The study used no human samples.

## Observed outcomes

| IBDseq settings and RECAP implementation | 83 observers | 86 observers |
| --- | --- | --- |
| Published defaults, unmodified RECAP | No detector segments. Exit 1 before VCF output. | No detector segments. Exit 1 before VCF output. |
| Gap-split detector sensitivity, unmodified RECAP | No detector segments. Exit 1 before VCF output. | No detector segments. Exit 1 before VCF output. |
| Private empty-input compatibility sensitivity | Both detector inputs completed and wrote header-only VCFs. Zero calls. | Both detector inputs completed and wrote header-only VCFs. Zero calls. |
| No LD thinning, unmodified RECAP | 79 candidate segments, 15 linked blocks, 1,655 raw VCF rows | 94 candidate segments, 14 linked blocks, 1,543 raw VCF rows |

The four unmodified empty-input runs reported `ValueError: No objects to concatenate` during IBD merging. The private compatibility sensitivity preserves the original frame and its dtypes when either IBD concatenation has no groups. The reconstruction algorithm and input rows were unchanged. The derivative has SHA-256 `e82a80269367b3440ad0cc4dcb5e675e5018b2aaba44459eb5f32b7100d66512` and is kept separately under the authorized local research license. Failed upstream runs retain their original status and have undefined accuracy.

## No-LD-thinning sensitivity

| Measurement | 83 observers | 86 observers |
| --- | ---: | ---: |
| Raw VCF rows on eligible sites | 1,651 | 1,540 |
| Two / one / zero source copies in VCF sample 102 on eligible sites | 1,396 / 58 / 197 | 1,303 / 52 / 185 |
| Literal sample 102, correct / genuinely two-copy | 1,337 / 1,396 (95.77%) | 1,266 / 1,303 (97.16%) |
| Label-invariant calls that RECAP emitted, correct / complete | 645 / 649 (99.38%) | 601 / 605 (99.34%) |
| Calls with independently supported named orientation, correct / complete | 0 accepted | 572 / 575 (99.48%) |
| Accepted label-invariant or independently assigned calls, correct / eligible | 645 / 2,458 (26.24%) | 1,173 / 2,458 (47.72%) |

The literal diagnostic scored VCF sample 102 as emitted. The evaluator verified each VCF record against the logged source-slot orientation and the original HAPI2 JSON. A one-copy allele duplicated by RECAP’s VCF writer is still one source copy. The unchanged raw VCF and the adjacent source mask expose this distinction. Same-genotype anonymous parents allow a label-invariant call when both have two source copies and HAPI2 recorded a null site code. On all eligible sites, the standalone shared HAPI2 phase had 928 such calls. The RECAP sensitivity emitted only the subset shown in the table.

Male and female maps are identical at the simulator’s illustrative 1 cM/Mb. Thus crossovers give both parental orientations the same likelihood. The pinned script selects its swapped global orientation at a tie. Four clusters of 28 markers per chromosome leave gaps of 8.23–78.02 cM, while the longest intact cluster spans under 0.5 cM. Every no-thinning detector candidate bridged a gap longer than the required 6 cM overlap for RECAP assignment. In the 83-observer arm, one of the 15 linked blocks had conflicting raw candidate sides and 14 suggested a single side before the gap check. All 15 lacked qualifying contiguous evidence. The raw VCF can therefore contain a named sample field without independent support for the parent label.

In the 86-observer arm, the observed spouse and Elena’s two observed parents supplied a separate marker-local check. This accepted a unique maternal slot when both HAPI2 parent pairs were complete, the site code was null, the two dosages differed, the pairs could produce every called child genotype, and exactly one orientation agreed with Ion’s measured genotype where present and with Mendelian transmission from Elena’s measured parents. At sites with a missing grandparent call, either allele was allowed from that grandparent. This rule used one preselected array per observer and reoriented 23 candidate calls relative to the literal VCF. The independent check was restricted to the measured marker and propagated no orientation across a block. It is a separate assessment of hypotheses produced by the exploratory run.

## Software and input provenance

The pinned HAPI2 v1.97 run masked both parent genotypes and used the nine direct children present in both study arms. Its 22 crossover files contained 230 validated events at a five-informative-marker threshold. Every marker ID and physical endpoint matched the Olt catalog. The parent JSON matched the prior independently scored nine-child run. Putting the typed spouse directly in that HAPI2 family removes the anonymous-parent flip markers required by the unmodified RECAP path, and the pinned HAPI2 build also raised its internal state assertion on nine chromosomes with that input. The shared both-parents-masked phase avoids incorporating Ion’s genotypes before the local anchor assessment.

The IBDseq r1206 detector compared anonymous HAPI2 slots with 14 or 16 one-sided observed relatives, along with 23 unrelated observed founders as negative controls and for allele-frequency estimation. Each default and no-thinning process handled one chromosome, and each gap-split process handled one 28-marker cluster. IBDseq works from unphased calls. The upstream RECAP study used a phased IBD pipeline and different ascertainment. The [detector evidence](ibd/) records this alternative input method and the controlled change to its LD-thinning setting. [Upstream method](https://doi.org/10.1101/2024.05.10.593578)

HAPI-RECAP was developed by 23andMe, Inc., © 2024. The owner authorized the private evaluation under its qualifying non-commercial research terms. The exact private installation was verified against the pinned revision and license digest. This packet contains only synthetic results, Dacia-written analysis, and provenance receipts. Upstream code, patches, binaries and runtime traces stay in the private installation. [Pinned RECAP terms](https://github.com/williamslab/hapi-recap/blob/a8b0807c3c19f1c6c505154c3ac9cc47d382e7d6/LICENSE.txt) · [Pinned HAPI2](https://github.com/williamslab/hapi2/tree/9571f3e7b7d8a8245cac7f53c8231e63132d377b)

## Verify the portable results

From the repository root, run `python3 -B experiments/linked-family-comparison/olt/recap/verify.py` with Python 3.10 or later. The verifier uses the standard library and accesses the tracked synthetic fixture through paths relative to its own location. It checks uncompressed artifact SHA-256s, reproduces both literal and observed-anchor counters, validates sample-to-source-slot links and the donor gap diagnostics, and asserts the status of all ten recorded runs. It does not execute any upstream software.

The three `*.vcf.txt.gz` artifacts contain the original VCF text as emitted. They can be decompressed to `.vcf` files for independent inspection. Use the corresponding source-mask CSV to distinguish two source copies from the VCF’s repeated one-copy placeholders and to identify marker-local assignments.

[Results](results.json) · [Pinned version, input digest and run receipts](receipts.json)
