# What relatives told us about the simulated Vlad III

Project Dacia tested why AlphaPeel 1.4.0 crossed its 90% probability threshold at only 71 of 2,452 scorable sites in the [Wallachian fixture](../../fixtures/synthetic/wallachia/README.md). The names and family structure come from historical sources. Every genotype used here is simulated.

## Why 71 sites crossed the threshold

At 70 sites, Vlad’s two modeled sons had opposite pairs of identical letters. One son with A/A must get an A from his father. Another son with G/G must get a G from him. Together the two sons determine that Vlad carried A/G. The same logic applies to the other letter combinations in the panel. An independent check of the full pedigree found exactly those 70 complete genotypes under the simulation’s error-free inheritance rules.

| What the observed family directly establishes | Original sites | Share of 2,452 |
|---|---:|---:|
| Both letters | 70 | 2.9% |
| One letter, with the other still open | 1,559 | 63.6% |
| Neither letter individually determined | 823 | 33.6% |

For example, at rs112855002 the sons carried G/G and A/A. Vlad had to carry G/A. At rs73303335 the sons carried T/T and T/A. The only letter their father had to carry was T. AlphaPeel nevertheless assigned T/A a probability of 99.96%. The simulated answer was T/T. Its default phasing option fixes the orientation of a heterozygous marker near the middle of the panel for certain typed people whose parents are untyped. Switching this option off lowered the probability of T/A to 40.0% and preserved all 70 correct calls. Reordering the independent markers also removed the false call. With the option off, reordering produced identical probabilities to six decimal places at every site.

None of the 71 were borderline. All 71 exceeded 99.95% model probability, and the next-highest site reached only 85.71%. Giving the engine just the two sons reproduced the same 71 high calls. Giving it the other 16 relatives yielded zero high calls. The wider family still improved lower-confidence guesses. At maximum probability across all 2,452 sites, the sons alone gave 1,334 correct answers and all 18 relatives gave 1,547. The two sons also share the same simulated array design. It omits 372 of the 2,464 catalog sites for both. [Evidence at the 71 sites](original/original_71.csv) · [All original sites](original/all_sites.csv)

## Who helped in repeated simulations

We generated 12 fresh sets of genomes on the same tree and held Vlad out in every run. In each repeat we observed the same original 18 relatives, then revealed the DNA of a hypothetical third child, an existing child’s simulated mother, or their combination. Every arm for a given repeat used identical underlying genotypes, panel and comparison sites. The third child and each unlisted mother are simulation devices. They add no historical claims.

A correct high-confidence call means the engine assigned at least 90% to a complete two-letter genotype and that genotype matched the withheld synthetic answer. Across repeats there were 29,456 scorable site observations per arm.

| Additional DNA observed | Correct high-confidence calls | Correct full calls per 100 scorable sites | Correct among high-confidence calls |
|---|---:|---:|---:|
| Original 18 only | 1,297 | 4.4 | 99.6% |
| A third child | 2,692 | 9.1 | 99.7% |
| Mihnea’s simulated mother | 2,222 | 7.5 | 99.8% |
| The other son’s simulated mother | 2,251 | 7.6 | 100.0% rounded (2,251/2,252) |
| Both sons’ simulated mothers | 3,469 | 11.8 | 100% (3,469/3,469) |
| A third child and Mihnea’s simulated mother | 3,877 | 13.2 | 99.8% |

Each of the five additions improved the number of correct confident calls in every repeat. The largest gain from a single added person came from the third child when pooled across these families. The two-person combination of a third child and one mother gained 7.6 to 10.3 correct complete calls per 100 sites across individual repeats. Looking at the original simulation separately, the baseline gave 70 correct high calls, the third child gave 213, the first mother gave 127, and the child plus that mother gave 299.

We also repeated the **baseline** with the default founder-phasing option disabled. Among the 12 fresh simulated families, the default gave 1,302 calls, including five wrong answers. Switching the option off removed 10 calls, five right and five wrong. All 1,292 remaining calls matched the simulated genotypes. This sensitivity check supports examining confidence from this setting in single-locus runs. [Per-family results](relatives/by_seed.csv) · [Pooled counts](relatives/summary.csv) · [Phasing sensitivity](relatives/founder_sensitivity.csv)

## Did denser markers help?

The density experiment kept the same relatives and the same genetic material within each repeat. We ran chromosome 22 with 112 original sites, then with those sites plus 1,008 new markers across the same interval. We scored only the original 112 sites in each of 12 fresh simulations. The target truth and observed relatives’ genotypes at those shared sites were identical in each pair. This experiment uses multilocus inference, so neighboring sites can contribute evidence. Its simulated genomes are generated separately from the single-locus family experiment above.

| Setting | Correct full calls with 112 markers | Correct full calls with 1,120 markers |
|---|---:|---:|
| Default phasing | 115 of 145 high calls | 61 of 96 high calls |
| Founder-phasing option off | 58 of 67 high calls | 63 of 94 high calls |

Each column scored 1,344 site observations per setting. Under the default, denser markers reduced correct full calls from 8.6 to 4.5 per 100 comparable sites. With the phasing option off, correct full calls changed from 4.3 to 4.7 per 100, while agreement among high calls fell from 86.6% to 67.0%. Density gave no consistent improvement in this experiment. The original marker set is clustered, only one chromosome was tested, the simulated founders lack real population-level correlations between adjacent markers, and sites inherited together are correlated. These experiments show why a reported probability of 90% needs checking against held-out answers. [Density results by repeat](density/per_seed.csv) · [Alternative setting](density/sensitivity/per_seed.csv)

## How to read and reproduce the evidence

The family scoring script emits a per-site CSV with separate columns for directly supported letters, model probabilities and comparison truth. The display distinguishes a directly determined pair, a model-predicted pair, one directly established letter and an unresolved site. A site with a model prediction also retains its directly supported letter(s). The density study separately labels a model probability that at least one letter is present. That is a different claim from a letter required by direct inheritance. These rules assume error-free observations and the simulated pedigree. Real assignments would need separate validation of genotype errors, pedigree accuracy and confidence calibration.

- [Original 71-site audit](original/FINDINGS.md)
- [Relative interventions and site-level output](relatives/RUN.md)
- [Paired density experiment](density/RUN.md)
- [Independent checks](qa/README.md)

The scripts use a separately installed AlphaPeel and do not add it to the application's dependencies. This research example reports synthetic results.
