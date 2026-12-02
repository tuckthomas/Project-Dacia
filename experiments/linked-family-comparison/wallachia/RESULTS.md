# Multilocus inference on the synthetic Wallachian family

With the original 18 relative reports, AlphaPeel’s linked model called **172 of Vlad’s 2,452 comparison genotypes complete and got 115 right**. The published single-locus model called 71 complete and got 70 right. Linking markers recovered 45 additional correct complete genotypes in total, while the proportion correct among complete calls fell from **98.59% to 66.86%**. The printed ≥0.90 posterior threshold gave substantial overconfidence on this family.

That pattern held across twelve independently simulated genomes from the earlier study. In the original-size cohort, multilocus increased correct complete calls from 1,297 to 2,192 across 29,456 comparable target sites. Accuracy among its complete calls was 78.79%. Giving the model DNA from a third child and the co-parent of the first son brought multilocus to **9,311 correct complete calls in 10,257 attempts**, or 31.61% of all comparison sites and 90.78% agreement among calls. [Twelve-genome estimates](fresh_pooled.csv) · [Individual results](by_seed.csv)

## Original study genome

All rows used seed 1476 and the same target comparison mask. Each complete genotype requires max GP ≥0.90. A partial statement requires ≥0.90 probability that one copy of the nominated allele is present at a site without a complete call. “Correct / all” counts correct complete calls over the full 2,452-site comparison panel.

| Cohort | Model | Complete calls | Correct among complete | Correct / all | One-copy calls (correct) | Unresolved |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Original 18 | Published whole-panel single-locus | 71 (2.90%) | 70/71 (98.59%) | 2.85% | 1,847 (1,830) | 534 |
| Original 18 | Chromosome-separated single control | 78 (3.18%) | 75/78 (96.15%) | 3.06% | 1,855 (1,836) | 519 |
| Original 18 | Multilocus | 172 (7.01%) | 115/172 (66.86%) | 4.69% | 2,165 (2,090) | 115 |
| First co-parent and third child added | Whole-panel single-locus | 300 (12.23%) | 299/300 (99.67%) | 12.19% | 1,835 (1,829) | 317 |
| First co-parent and third child added | Chromosome-separated single control | 311 (12.68%) | 305/311 (98.07%) | 12.44% | 1,828 (1,822) | 313 |
| First co-parent and third child added | Multilocus | 991 (40.42%) | 859/991 (86.68%) | 35.03% | 1,391 (1,370) | 70 |

At 33 original-panel sites both models called a complete genotype and agreed. Multilocus called 139 additional sites complete, with 82 correct; it lost 38 single-locus calls, including 37 correct calls. The original 70 correct single-locus calls were all direct Mendelian consequences of two typed sons with opposite homozygous genotypes. At this seed the direct constraints still establish both copies at 70 positions, one copy at 1,559, and neither at 823. Those observations remain available regardless of the probabilistic model output. For the 20-person arm, the two methods agreed at 262 of 269 double-called sites. [Paired site transitions](paired_methods.csv)

## All six interventions on twelve independent genomes

The fixed augmented genealogy contains two additional unobserved nodes in its baseline arm. The original and augmented baselines had the same complete, correct-complete, partial and unresolved counts on seed 1476. Twelve other seeds use only the augmented pedigree, so the observation changes can be compared within the same family and simulated genome. Each row below represents 29,456 comparison sites pooled across these twelve seeds; the original seed is excluded. “Single” is the published whole-panel configuration.

| Observed cohort | Single correct / called | Multilocus correct / called | Multilocus coverage | Multilocus correct among called | Multilocus correct / all |
| --- | ---: | ---: | ---: | ---: | ---: |
| 18 relatives | 1,297 / 1,302 | 2,192 / 2,782 | 9.44% | 78.79% | 7.44% |
| Add hypothetical third child | 2,692 / 2,699 | 6,903 / 7,880 | 26.75% | 87.60% | 23.43% |
| Add first son’s co-parent | 2,222 / 2,227 | 3,782 / 4,374 | 14.85% | 86.47% | 12.84% |
| Add second son’s co-parent | 2,251 / 2,252 | 3,170 / 3,853 | 13.08% | 82.27% | 10.76% |
| Add both sons’ co-parents | 3,469 / 3,469 | 5,327 / 6,161 | 20.92% | 86.46% | 18.08% |
| Add first son’s co-parent and third child | 3,877 / 3,885 | 9,311 / 10,257 | 34.82% | 90.78% | 31.61% |

In the 18-person arm, multilocus covered 6.07%–12.67% of each repeat’s sites and achieved 72.96%–91.00% correctness among calls. Every seed gained correct complete calls. Nonetheless, choosing the highest-probability genotype at *every* site reduced the pooled number correct from 19,302 to 18,581; each seed failed to improve by this measure. In the 20-person co-parent-plus-child arm, coverage ranged from 29.31% to 40.60%, with 87.46%–93.37% correctness among calls. Per-seed gains in correct complete genotypes as a fraction of the entire comparison panel ranged from 13.29 to 23.81 percentage points. [All seed and chromosome counts](per_chromosome.csv) · [Paired cohort changes](paired_cohorts.csv)

Against chromosome-separated single-locus fits, the pooled 18-person results rose from 1,360 correct in 1,438 complete calls to 2,192 correct in 2,782. The comparable 20-person results rose from 3,941 correct in 4,053 to 9,311 correct in 10,257. This control gives both methods the same per-chromosome opportunity to apply the default founder-phase heuristic.

## A newly drawn genome

After the archived 12-genome comparison, seed 33001 was frozen in a separate protocol and generated for a prospective confirmation. All six arms and model configurations were run on all 22 chromosomes before evaluation. At 2,454 sites, the original-size arm went from **94 correct in 94 complete single-locus calls** to **140 correct in 188 complete multilocus calls** (7.66% coverage, 74.47% conditional correctness, 5.70% correct over all). The 20-person co-parent-plus-child arm went from **339/339** to **779/869** (35.41% coverage, 89.64% conditional correctness, 31.74% correct over all). This seed has its own denominator and is outside the pooled table. [Prospective protocol](prospective/PROTOCOL.md) · [All prospective results](prospective/by_seed.csv)

## Model inputs and verification

All chromosome runs used the same 112 typed catalog markers per autosome, the original assay-specific missingness, and the same five AlphaPeel 1.4.0 cycles, six-decimal output and default founder-phase setting. The chromosome models use a simulation-matched uneven map deriving solely from physical marker positions and the stated 1 cM/Mb map convention. The simulator converts each interval to a homolog-switch fraction using Haldane’s map function. The adapter checks that the installed upstream reader and transmission setup produce the intended probability at every gap. Maximum deviation was 1.94 × 10⁻⁸. No realized inheritance state, target genotype or private data entered any fit.

The scorer reproduced the original 48-row historical pedigree’s complete raw single-locus output digest. All 78 previously archived whole-array target probability panels, cohort dosage matrices and 13 target comparison vectors matched their newly generated counterparts. The recorded study has 3,555 fits in the original and archived-genome comparison plus 270 in the new seed. A fresh rebuild of all inputs and separate engine runtime reproduced all 585 full output hashes for the original seed and one independent archived seed. [Results checks](checks.json) · [Replay hashes](replay.json) · [Reproduction instructions](RUN.md)

These are marker-level unordered genotype predictions for a teaching simulation. At the original seed Vlad’s direct sampled descendants include only two sons. Imperfect ancestry coverage, missing co-parents, array ascertainment, absent founder population linkage disequilibrium and the selected error/phase model limit transfer of these results to other families. The experiment does not estimate real historical DNA or whole-genome sequence.
