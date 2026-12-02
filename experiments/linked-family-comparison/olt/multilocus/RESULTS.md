# AlphaPeel across all 22 chromosomes of the fictional Olt family

Multilocus AlphaPeel recovered **2,354 correct complete genotypes across 2,458 comparison sites** in Elena’s 83-person high-participation cohort. The published single-locus analysis recovered 1,091. Requiring genotype probability ≥0.90, multilocus called 2,405 sites complete (97.84% coverage) and agreed with the simulated target at 97.88% of those calls. The published single-locus fit agreed with 98.02% of its 1,113 complete calls. This is a large gain in coverage on one synthetic genome.

Adding Elena’s spouse and both parents produced **2,430 correct complete calls among 2,431** in the 86-person optimistic cohort. Elena remained absent from all genotype inputs. The same 2,458 sites were scored in every row. All 2,464 catalog sites were available to the inference runs, subject to each contributing assay’s original omissions and no-calls. [Counts and paired comparisons](summary.json) · [All chromosome results](per_chromosome.csv)

| Cohort | Model | Complete / 2,458 | Correct among complete | Correct complete / all | One-copy calls (correct) | Unresolved | Correct argmax / all |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 83 | Published single-locus | 1,113 (45.28%) | 1,091/1,113 (98.02%) | 44.39% | 1,258 (1,256) | 87 | 2,130 (86.66%) |
| 83 | Chromosome-separated single-locus control | 1,145 (46.58%) | 1,105/1,145 (96.51%) | 44.96% | 1,235 (1,230) | 78 | 2,118 (86.17%) |
| 83 | Multilocus, simulator-matched map | 2,405 (97.84%) | 2,354/2,405 (97.88%) | 95.77% | 53 (53) | 0 | 2,402 (97.72%) |
| 83 | Multilocus, physical-coordinate sensitivity | 2,404 (97.80%) | 2,353/2,404 (97.88%) | 95.73% | 53 (53) | 1 | 2,402 (97.72%) |
| 86 | Published single-locus | 2,087 (84.91%) | 2,066/2,087 (98.99%) | 84.05% | 352 (351) | 19 | 2,342 (95.28%) |
| 86 | Chromosome-separated single-locus control | 2,087 (84.91%) | 2,066/2,087 (98.99%) | 84.05% | 352 (351) | 19 | 2,342 (95.28%) |
| 86 | Multilocus, simulator-matched map | 2,431 (98.90%) | 2,430/2,431 (99.96%) | 98.86% | 26 (26) | 1 | 2,457 (99.96%) |
| 86 | Multilocus, physical-coordinate sensitivity | 2,431 (98.90%) | 2,430/2,431 (99.96%) | 98.86% | 26 (26) | 1 | 2,457 (99.96%) |

## Where the calls changed

In the 83-person cohort, multilocus added 1,315 complete calls relative to the published single-locus fit. Of these, 1,272 were correct. It lost 23, of which 12 had been correct. Among 1,090 markers with a complete call in both analyses, the predicted genotype agreed at **1,077/1,090 (98.81%)**. For the 86-person cohort, multilocus added 361 complete calls, all correct, and lost 17 previously correct ones. Both methods called 2,070 positions, agreeing at **2,050/2,070 (99.03%)**. Correctness compares a called genotype with held-out truth. Between-method concordance compares the two calls to each other.

The upstream founder-phase heuristic can choose a heterozygous anchor afresh when each chromosome starts a new fit. Splitting the single-locus run increased its complete count by 32 for the 83-person cohort and reduced conditional correctness. Holding that split fixed, switching the method alone raised complete calls from 1,145 to 2,405; 1,103 of 1,121 double-called genotypes agreed. Both single-locus configurations gave the same counts in the 86-person cohort. All fits used the original five cycles, default founder phasing, six-decimal output, and the fixed 0.90 thresholds. One-copy calls apply only to sites without a complete call.

## Which map entered inference

The simulator uses real hg19 annotation positions at an illustrative uniform 1 cM/Mb. It converts each physical gap to a simulated homolog-switch probability using Haldane’s function. AlphaPeel 1.4.0 accepts uneven marker positions through `-map_file`. Its installed map setup first normalizes positions to the assayed chromosome span and then multiplies successive relative gaps by `-rec_length`. The derived value goes directly into its transition array. With raw bp and the physical span in Morgans, that linear rule would give four chromosomes at least one switch fraction exceeding 0.5.

The primary adapter uses only the catalog positions and the simulator’s published map convention. It encodes cumulative interval switch probabilities as internal integer coordinates and passes their total as `-rec_length`. It has no input for realized crosses, inheritance states, target genotypes, or prediction outcomes. Across 2,442 intervals, the largest discrepancy between the upstream float32 transition and the simulated switch probability was 1.94 × 10⁻⁸. Chromosomes fit independently; no artificial connection crosses a chromosome end. [Frozen study protocol](PROTOCOL.md)

The sensitivity fit supplied the ordinary physical positions in the upstream map column and held each chromosome’s total expected switch count fixed. This reallocates the same total probability in proportion to base-pair gaps. Its largest per-interval probability was 0.438. Against the primary multilocus results, 2,404 of 2,404 shared complete calls agreed in the 83-person cohort, and all 2,431 shared calls agreed in the 86-person cohort. [Sensitivity protocol](physical/PROTOCOL.md) · [Primary receipts](receipts.json) · [Sensitivity receipts](physical/receipts.json)

The Olt simulator has intact transmitted haplotypes, independent founders, error-free observed alleles, known biological parentage and exceptionally high participation in both arms. These results measure unordered genotypes at the 2,458 scored panel sites in seed 74001. Accuracy for unassayed DNA, accuracy in other families, and confidence calibration in real people require separate evidence.

## Replay

From this checkpoint folder, specify the repository fixture and an independently supplied Python environment containing AlphaPeel 1.4.0. The scorer uses the shared public fixture routines. The worker receives an observer-only temporary workspace. Each fit uses one numerical thread. The two prediction archives, original array input hashes, chromosome-level raw output hashes and package versions accompany this report.

```sh
FIXTURE=/path/to/Project-Dacia/fixtures/synthetic/olt
ENGINE=/path/to/alphapeel-1.4.0/venv/bin/python
WORK=$(mktemp -d)
mkdir -p "$WORK/output/physical"
PYTHONDONTWRITEBYTECODE=1 python prepare.py "$FIXTURE" "$WORK/inputs"
"$ENGINE" fit.py "$WORK/inputs" "$WORK/output"
"$ENGINE" fit.py "$WORK/inputs" "$WORK/output/physical" --physical-coordinates
PYTHONDONTWRITEBYTECODE=1 python score.py "$FIXTURE" "$WORK/output"
cmp target_predictions.csv.gz "$WORK/output/target_predictions.csv.gz"
cmp physical/target_predictions.csv.gz "$WORK/output/physical/target_predictions.csv.gz"
cmp summary.json "$WORK/output/summary.json"
```

A fresh rebuild of the inputs and a second external-engine process reproduced all 132 full output hashes, both compressed target panels, all per-chromosome counts and the aggregate summary byte for byte. [Replay checks](replay.json)

A scoring-only replay can run `python score.py "$FIXTURE" .` against the saved target panels. Source links for the operator-supplied 1.4.0 distribution and its CLI are published by the upstream project. [AlphaPeel usage](https://alphapeel.readthedocs.io/en/v1.4.0/usage.html) · [AlphaPeel distribution](https://pypi.org/project/AlphaPeel/1.4.0/)
