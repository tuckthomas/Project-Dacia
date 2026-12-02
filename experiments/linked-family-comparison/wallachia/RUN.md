# Reproduce the Wallachian comparison

The scripts use the public Project Dacia Wallachian generator, the versioned six-arm simulation in `experiments/wallachia-evidence/relatives/family_study.py`, and the published whole-panel single-locus summary. The script verifies the original 18-person matrix and 48-row engine pedigree against their frozen SHA-256. It reconstructs each of the two sons’ previously unobserved mothers from the original gene drop, and uses the earlier experiment’s fictional third child and that child's distinct mother in the augmented pedigree. None of these additional genotypes or identities is historical evidence. All historical labels refer to a teaching genealogy with simulated DNA.

The experiment ran with a separately supplied AlphaPeel 1.4.0 Python environment, Python 3.12.14, NumPy 2.2.6, Numba 0.61.2 and llvmlite 0.44.0. No engine or upstream source is included here. From this checkpoint folder, choose two new, private subdirectories inside a temporary workspace.

```sh
REPO=/path/to/Project-Dacia
ENGINE=/path/to/alphapeel-1.4.0/venv/bin/python
RUN=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 python prepare.py "$REPO" "$RUN/study"
"$ENGINE" fit.py "$RUN/study/inputs" "$RUN/panels" --seeds 1476 22001 22002 22003 22004 22005 22006 22007 22008 22009 22010 22011 22012
python score.py "$REPO" "$RUN/study" "$RUN/panels" "$RUN/score"
cmp by_seed.csv "$RUN/score/by_seed.csv"
cmp fresh_pooled.csv "$RUN/score/fresh_pooled.csv"
cmp per_chromosome.csv "$RUN/score/per_chromosome.csv"
cmp paired_methods.csv "$RUN/score/paired_methods.csv"
cmp paired_cohorts.csv "$RUN/score/paired_cohorts.csv"
```

To re-score without installing or running AlphaPeel, use the archived `panels` directory instead of `"$RUN/panels"`. Every seed’s two target assay calls, when available, must agree. The earlier family-study generator writes a union comparison vector with a missing code where neither has a call. Only the scorer reads these vectors. The worker reads the sibling `inputs` directory, which contains only pedigree and marker information, selected observations, and the run plan. The preparation includes a digest check of every original observer report. Each full-panel model has the same 2,464 markers. Each split model sees 112 markers and fits each chromosome independently. The reproducibility scripts require a Project Dacia checkout with the Wallachia evidence study.

The two whole-array single baselines in seed 1476 have special labels. `historical_18` uses the pedigree originally modeled in the published 71-call analysis. `baseline` uses the same 18 assays on the augmented fixed intervention pedigree. For each independently simulated seed only the augmented-family baseline was planned. Its additional two pedigree nodes have no assay genotypes in that arm. Confirm the full-output digest on the original single 48-row pedigree, and the published complete-call counts, correct calls, argmax-correct counts and denominators for the augmented-study comparators. If the earlier study’s prepared scratch directory is available, add `--archived-work /path/to/previous/work` to the scorer to verify all 78 archived target GP tables, observed inputs and the 13 truth vectors against their originals.

[Study protocol](PROTOCOL.md) · [Input preparation](prepare.py) · [Engine worker](fit.py) · [Scorer](score.py)

The distinct post-archive confirmation uses its own input plan and subset of seeds. Run it in a new directory as follows, or use its stored panels to re-score.

```sh
PYTHONDONTWRITEBYTECODE=1 python prepare.py "$REPO" "$RUN/new" --prospective
"$ENGINE" fit.py "$RUN/new/inputs" "$RUN/new-panels" --seeds 33001
PYTHONDONTWRITEBYTECODE=1 python score.py "$REPO" "$RUN/new" "$RUN/new-panels" "$RUN/new-score" --seeds 33001
cmp prospective/by_seed.csv "$RUN/new-score/by_seed.csv"
```
