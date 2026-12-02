# Olt family imputation with GIGI and MORGAN

With 1,000 sampled inheritance vectors, GIGI made complete genotype calls at **816 of 2,458** scored positions for the 83-observer cohort. **770 of 816** matched the withheld synthetic target. Adding her husband and both parents produced **919 complete calls**, with **909 correct**. These counts use a genotype-probability threshold of 0.90 at the same comparison positions as the Olt AlphaPeel study.

| MORGAN sampling profile | Observers | Complete calls / 2,458 | Correct among complete | One-copy calls (correct) | Unresolved | Zero compatible vectors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First chain, 100 vectors | 83 | 536 (21.8%) | 508/536 (94.8%) | 49 (49) | 1,873 | 1,867 |
| First chain, 100 vectors | 86 | 585 (23.8%) | 576/585 (98.5%) | 14 (14) | 1,859 | 1,859 |
| Second chain, 100 vectors | 83 | 516 (21.0%) | 494/516 (95.7%) | 58 (58) | 1,884 | 1,877 |
| Second chain, 100 vectors | 86 | 601 (24.5%) | 595/601 (99.0%) | 10 (10) | 1,847 | 1,847 |
| Second chain, 1,000 vectors | 83 | 816 (33.2%) | 770/816 (94.4%) | 111 (111) | 1,531 | 1,514 |
| Second chain, 1,000 vectors | 86 | 919 (37.4%) | 909/919 (98.9%) | 20 (20) | 1,519 | 1,519 |

At 1,000 vectors, **1,514** sites in the 83-observer arm and **1,519** in the 86-observer arm had zero vectors compatible with all observed genotypes. GIGI gave no genotype probability distribution at those positions. Among the remaining sites in the 83-observer arm, another 17 had insufficient probability for even a one-copy claim. All 88 framework loci had at least one compatible vector in both arms.

## Support behind complete calls

| Observers | Compatible vectors (of 1,000) | Scored sites | Complete calls | Correct among complete |
| ---: | --- | ---: | ---: | ---: |
| 83 | 1–9 | 417 | 379 | 348/379 (91.8%) |
| 83 | 10 or more | 527 | 437 | 422/437 (96.6%) |
| 86 | 1–9 | 429 | 421 | 414/421 (98.3%) |
| 86 | 10 or more | 510 | 498 | 495/498 (99.4%) |

The MCMC seed affected which dense-marker genotypes passed the 0.90 threshold. At 100 retained vectors, both independent chains called a complete genotype for 413 sites with 83 observers and disagreed on 20 of these calls. They called another 123 sites in the first chain only and 103 in the second only. At 86 observers, both chains made 498 complete calls and disagreed on two. With 1,000 versus 100 retained draws from the same second chain, 481 sites were called completely by both at 83 observers and 595 at 86 observers. All those overlapping calls agreed.

GIGI generated fewer complete calls than linked-marker AlphaPeel in this family under the recorded settings. Its compatible-vector filter rejects many sampled transmission patterns once the observed relatives’ dense genotypes constrain the whole pedigree. A sparse four-SNP framework per chromosome and 1,000 autocorrelated samples leave substantial Monte Carlo uncertainty. The two cohort comparisons use one simulated family and a fixed neutral founder prior. [Full protocol, software authors and replay](PROTOCOL.md) · [All counts, support histograms and paired comparisons](summary.json) · [Results by chromosome](per_chromosome.csv) · [Matched AlphaPeel analysis](../multilocus/RESULTS.md)

The University of Washington tools used here were MORGAN 3.4 gl_auto (Elizabeth A. Thompson and colleagues) and GIGI 1.06.1 (Charles Y. K. Cheung, Elizabeth A. Thompson and Ellen M. Wijsman). [MORGAN](https://sites.stat.washington.edu/thompson/Genepi/MORGAN/Morgan.shtml) · [GIGI and its research publication](https://faculty.washington.edu/wijsman/progdists/gigi/software/GIGI/GIGI.html)
