# Olt synthetic confirmation for seed 74010

The frozen protocol compared paired chromosome-level fits for one fresh synthetic gene drop using the original Olt pedigree, 22 maps, observer memberships, assay missingness and 2,458-site validation mask. The scorer used seed 74010 dosages after the 88 fits produced the frozen prediction archive. [Protocol](PROTOCOL.md) · [Fresh input manifest](fresh-input-manifest.json) · [Fit receipts](receipts.json)

| Relatives | Fit | Accepted complete calls | Correct accepted complete calls | Correct among accepted | Correct among all 2,458 sites |
|---:|---|---:|---:|---:|---:|
| 83 | Chromosome single-locus | 1,164 | 1,112 | 95.53% | 45.24% |
| 83 | Matched-map multilocus | 2,431 | 2,295 | 94.41% | 93.37% |
| 86 | Chromosome single-locus | 2,088 | 2,057 | 98.52% | 83.69% |
| 86 | Matched-map multilocus | 2,413 | 2,413 | 100.00% | 98.17% |

At the 0.90 threshold, the 83-relative multilocus fit gained 1,280 complete calls, including 1,181 correct calls, and lost 13 complete calls, of which 12 had been correct. The two methods disagreed at 40 sites where both called a complete genotype. The 86-relative fit gained 364 correct complete calls and lost 39 complete calls, of which 21 had been correct. The methods disagreed at 13 sites where both called. These measurements describe one fresh simulated genome under this pedigree and observation design. [Summary](summary.json) · [Per-chromosome breakdown](per_chromosome.csv)

All 44 fresh observer matrices had different content hashes from their seed 74001 counterparts, with the same observers and matched transition maps. The maximum verified transition error was `1.94e-8`. The fresh target dosage hash, comparison mask hash and frozen prediction hash are recorded separately. [Frozen predictions](target_predictions.csv.gz) · [Scoring receipt](summary.json)

Run from the repository root using Python 3.12.14 with AlphaPeel 1.4.0, NumPy 2.2.6, Numba 0.61.2 and llvmlite 0.44.0. The original Olt fixture was frozen at `1a3ca048595fbef30ae5479fe62300de25afb460`.

```sh
replay=$(mktemp -d /tmp/dacia-olt-74010-replay.XXXXXX)
checkpoint=experiments/linked-family-comparison/olt/fresh-genome
python -B "$checkpoint/run.py" --fixture fixtures/synthetic/olt \
  --work "$replay/work" --out "$replay/output"
for name in fresh-input-manifest.json target_predictions.csv.gz receipts.json summary.json per_chromosome.csv; do
  cmp "$checkpoint/$name" "$replay/output/$name"
done
```
