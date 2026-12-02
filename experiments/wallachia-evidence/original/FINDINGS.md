# What produced the original 71 calls?

**Seventy sites have a direct Mendelian explanation.** At each, one typed son was REF/REF and the other ALT/ALT. Each son had to receive one allele from the masked father, forcing his unordered genotype to be REF/ALT. All 70 matched the public simulated target. The 71st call was wrong. Its high probability depended on AlphaPeel’s default choice of phase at a heterozygous marker near the middle of the input. Disabling that choice removed the call. [71 original calls](original_71.csv) · [Full panel and controls](all_sites.csv)

## Reports and denominators

The original five-cycle AlphaPeel 1.4.0 single-locus run used one simulated vendor report per observed relative, 18 in total. **Both sons supplied MyHeritage-style CSVs.** Mihnea cel Rău and Vlad, son of Vlad III, had different untyped co-parents. Their common assay design reports 2,092 of 2,464 markers, omitting the same 372 for both. Mihnea had 2,056 called markers and 36 explicit no-calls. Vlad had 2,046 and 46. Both had calls at 2,010 markers, and one had a call at each of the remaining 82 assayed markers.

The masked target had 2,452 nonmissing comparison genotypes across his two public reports. Twelve catalog markers lacked comparison truth. Of the 2,452 scorable sites, 71 cleared the original ≥0.90 threshold (2.90%), and 70/71 matched (98.59% conditional concordance). Correct high-confidence calls covered **70/2,452 = 2.85%** of scorable sites. None of the 12 unverifiable sites cleared the threshold. These figures describe one public simulation with seed 1476.

| Sons’ observations | All 2,464 sites | Scorable | Originally ≥0.90 | Logical constraint on the father |
| --- | ---: | ---: | ---: | --- |
| Opposite homozygotes | 70 | 70 | 70 | Both allele values, unphased. Mihnea was REF/REF at 40 and ALT/ALT at 30. |
| Same homozygote | 585 | 584 | 0 | At least one copy of the shared allele. Both sons could have inherited the same paternal copy. |
| Homozygote and heterozygote | 932 | 929 | 1 | One copy of the homozygous son’s allele. The other son’s opposite allele could come from his mother. |
| Homozygote and unavailable | 46 | 46 | 0 | One copy of the homozygous son’s allele. |
| Neither son homozygous, including unavailable | 831 | 823 | 0 | All three paternal genotypes remain possible. |

An exact check applied diploid Mendelian transmission across all 48 people in the original pedigree using all 18 genotype reports. It verified that the graph of individuals and trio constraints was acyclic, then propagated the allowed genotypes to convergence. At every site the target’s feasible set equaled that from his sons alone. On the 2,452 scorable sites, **70** complete genotypes were forced, **1,559** sites yielded exactly one forced allele (769 REF, 790 ALT), and **823** yielded neither. This gives 1,699/4,904 forced allele values (34.65%). On the full catalog the counts are 70 complete, 1,563 partial and 831 unconstrained, or 1,703/4,928 copies (34.56%). All 2,452 comparison genotypes belonged to their feasible set.

These deductions assume the specified parentage and the simulator’s zero genotype-error model. A forced allele value carries no homolog, phase or grandparent-of-origin assignment. A descendant through Mihnea can carry only copies Mihnea received along that path. Relatives in Vlad’s sibling lines share ancestors with Vlad, and an allele inherited by a sibling need never have reached Vlad. Their joint observations can still change the relative probabilities of feasible genotypes.

## Controlled AlphaPeel runs

Each run used the same pedigree, founder ALT frequency of 0.5, genotype-error probability 0.0001, five cycles, 2,464 markers and six-decimal unphased output. Ablations set excluded relatives’ input cells to missing while retaining every person, relationship and marker. The rotated runs shifted every person’s marker columns left by 200, then mapped every output back to its original marker ID. All rows use the same 2,452 target comparison calls and choose the lower ALT dosage for a tied maximum. [Aggregate results and hashes](summary.json)

| Inputs and setting | Correct argmax / 2,452 | ≥0.90 calls | Correct ≥0.90 |
| --- | ---: | ---: | ---: |
| Original 18 relatives | 1,547 | 71 | 70 |
| Two sons only | 1,334 | 71 | 70 |
| Remaining 16 relatives, sons masked | 1,285 | 0 | — |
| All 18, founder phase disabled | 1,548 | 70 | 70 |
| Two sons only, founder phase disabled | 1,334 | 70 | 70 |
| All 18, rotated order, default founder phase | 1,547 | 70 | 70 |
| All 18, rotated order, founder phase disabled | 1,548 | 70 | 70 |

The original and sons-only ≥0.90 sets are identical, including the wrong site. With only the remaining 16 relatives the largest target probability at a scorable locus was 0.631564. Adding their reports to the sons’ reports changed 508 incorrect argmax choices to correct ones and 295 correct choices to incorrect ones (net +213 correct). These are paired site counts. Attributing the difference separately to each correlated relative would require further controls.

## Why rs73303335 was wrong

At chromosome 12 position 16,059,066 (REF T, ALT A), Mihnea was T/A and the other son T/T. The T/T son proves the father carried T. Mihnea could have received A from his mother. The exact pedigree supports father T/T **or** T/A. The comparison genotype was T/T.

| Run | P(T/T) | P(T/A) | P(A/A) |
| --- | ---: | ---: | ---: |
| All 18, original order | 0.000202 | 0.999596 | 0.000202 |
| Two sons only | 0.000135 | 0.999663 | 0.000202 |
| Other 16 only | 0.374957 | 0.500016 | 0.125027 |
| All 18, founder phase disabled | 0.599974 | 0.400006 | 0.000020 |
| Two sons only, founder phase disabled | 0.499949 | 0.500000 | 0.000051 |
| All 18, rotated order | 0.599974 | 0.400006 | 0.000020 |

The installed 1.4.0 implementation chooses a heterozygous locus near the middle of the input for each eligible genotyped founder and strongly favors one ordered heterozygote there. Its definition includes a genotyped individual lacking a genotyped ancestor. Mihnea qualifies even though his father has a pedigree record. In original order his chosen heterozygote was **rs73303335, marker 1,233 of 2,464**. The T/T son’s forced T and this arbitrary assignment of Mihnea’s phase explain the model’s confident T/A prediction. The unphased reports do not establish that assignment. The code paths inspected were `tinypeel/peeling/peeling_info_module.py` (`apply_founder_phase_penetrance`, `get_het_midpoint`) and `tinypeel/tinyhouse/Pedigree.py` (`getGenotypedFounderStatus`). Changing only `-no_phase_founder` directly tested the effect on the target.

After rotation, both sons’ selected heterozygote was **rs57705220** (original marker 1,433, rotated marker 1,233). With default settings, 6/2,464 target probability vectors changed after restoring marker IDs. The original miss disappeared and **no new ≥0.90 call appeared** at the new midpoint. With founder phase disabled, **0/2,464** restored vectors changed at six-decimal precision. The perturbation moved with the midpoint. The threshold-crossing error was specific to the original marker configuration.

## Original maximum-probability distribution

| Maximum GP | Catalog loci | Scorable | Correct argmax |
| --- | ---: | ---: | ---: |
| Below 0.50 | 278 | 275 | 124 |
| [0.50, 0.60) | 963 | 957 | 496 |
| [0.60, 0.70) | 664 | 662 | 448 |
| [0.70, 0.80) | 468 | 467 | 392 |
| [0.80, 0.90) | 20 | 20 | 17 |
| [0.90, 0.99) | 0 | 0 | — |
| [0.99, 0.999) | 0 | 0 | — |
| [0.999, 1.00] | 71 | 71 | 70 |

The 71 accepted maxima ranged from 0.999596 to 0.999871. The largest unaccepted scorable maximum was 0.857094. The high tail combines Mendelian identification and one model-induced error. Calibration requires independent families and predeclared thresholds.

## Reproduce

Use Python 3.12 and the public fixture from Project Dacia commit `770d159ffe13d9789bf9f5a5ee576b9afc0c88bf`. Use a separately installed AlphaPeel 1.4.0 executable with NumPy 2.2.6, Numba 0.61.2 and llvmlite 0.44.0. The analysis script uses the Python standard library. Supply an empty working directory, the public fixture directory, an output directory and the executable. It builds the three original engine inputs from the 18 allowlisted reports and public pedigree, reproduces the baseline, verifies all four original SHA-256 hashes, and runs the six controls in a new temporary directory. It reads simulated target comparison reports only after all engine predictions exist.

```sh
python3 trace_original.py ./rebuilt-original /path/to/Project-Dacia/fixtures/synthetic/wallachia ./audit \
  --engine /path/to/trial-env/bin/AlphaPeel --rebuild-original
```

A fresh rebuild from the public fixture reproduced the four original files, all six full control probability files and both evidence CSVs byte for byte. Log hashes vary with working paths. To reuse the original evidence archive, omit `--rebuild-original` and point the first argument at the extracted directory. The four required files are `input/all.geno`, `input/all.map`, `input/family.ped` and `alpha-single.geno_prob.txt`. The script also accepts `--completed-runs DIRECTORY` for an existing set of six controls. CSV dosages are 0=REF/REF, 1=REF/ALT and 2=ALT/ALT. Empty observations are unavailable, with separate columns for each son’s assay absence and explicit no-call. The three probability columns for each treatment follow REF/REF, REF/ALT, ALT/ALT order. [Portable analysis script](trace_original.py)
