# Claudine Rhédey linked-marker results

All three synthetic gene drops used the published 3-, 4- and 6-relative cohorts, the same assay missingness, and the same 2,454 nonmissing target comparison positions. Every fit retained all 2,464 catalog markers across 22 autosomes. The published input hashes and all three published whole-panel results reproduced when rescored. The fresh gene drops use prospectively fixed seeds 1477 and 1478. [Protocol](PROTOCOL.md) · [Summary](summary.json)

Counts are correct complete calls divided by accepted complete calls at GP ≥0.90. The rightmost column divides the linked fit's correct complete calls by all 2,454 scorable positions.

| Seed | Typed relatives | Published whole-panel single | Chromosome single | Matched-map multilocus | Linked correct / scorable |
|---:|---:|---:|---:|---:|---:|
| 1476 | 3 | 120 / 120 | 128 / 134 | 128 / 134 | 5.22% |
| 1476 | 4 | 462 / 462 | 462 / 462 | 591 / 638 | 24.08% |
| 1476 | 6 | 1,037 / 1,037 | 1,037 / 1,037 | 1,802 / 1,804 | 73.43% |
| 1477 | 3 | — | 102 / 103 | 102 / 103 | 4.16% |
| 1477 | 4 | — | 390 / 390 | 476 / 498 | 19.40% |
| 1477 | 6 | — | 1,032 / 1,032 | 1,725 / 1,733 | 70.29% |
| 1478 | 3 | — | 124 / 128 | 124 / 128 | 5.05% |
| 1478 | 4 | — | 442 / 442 | 608 / 631 | 24.78% |
| 1478 | 6 | — | 1,078 / 1,078 | 1,761 / 1,765 | 71.76% |

With only the three children, the matched single and multilocus fits returned the same complete calls in all three gene drops. Adding the co-parent yielded 86–166 additional correct complete calls with linkage across the three paired fits. Conditional correctness in those fits was 92.63%, 95.58% and 96.35%, respectively. The corresponding chromosome-single calls agreed with truth at all accepted sites.

With six relatives, linkage yielded 683–765 additional correct complete calls per seed. Conditional correctness was 99.89%, 99.54% and 99.77%. Across these seeds the linked fit added 687–769 complete calls while removing up to 10 previously accepted calls. Every previously accepted complete call retained by both methods had the same genotype in these runs. These counts describe simulated inheritance on one pedigree, one marker panel and one set of assay masks. [Whole-panel and paired counts](summary.json) · [Chromosome scores](per_chromosome.csv)

The artificial map represents adjacent Haldane switch probabilities from the simulator's 1 cM/Mb assumption. The ordered hashes of all 22 matched maps equal the prior Olt reference, and validation against the installed upstream map reader measured a maximum absolute transition error of `1.94e-8`. The probability archives were frozen before loading the published target files and generating the scored target dosages. Fit receipts bind each seed to its observer-only input manifest, and the three masked truth hashes are distinct. [Seed 1476](seed-1476/receipts.json) · [Seed 1477](seed-1477/receipts.json) · [Seed 1478](seed-1478/receipts.json)

## Replay

Use Python 3.12.14, AlphaPeel 1.4.0, NumPy 2.2.6, Numba 0.61.2 and llvmlite 0.44.0. The runner looks first for `../olt/multilocus/fit.py` relative to its own directory. It also supports `--shared-fitter /path/to/fit.py` and verifies the file's SHA-256 against the version used to generate the checked results. Run from the repository root and use a fresh scratch directory. [Runner](run.py)

```sh
replay=$(mktemp -d /tmp/dacia-rhedey-linked-replay.XXXXXX)
python -B experiments/linked-family-comparison/transylvania/run.py \
  --fixture fixtures/synthetic/transylvania --work "$replay/work" \
  --out "$replay/output"
```

A clean replay using that relative layout reproduced all three input manifests, fit receipts, prediction archives and the chromosome-score CSV byte for byte.
