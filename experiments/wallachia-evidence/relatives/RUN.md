# Reproduce the family comparison

The experiment uses the checked-in Wallachian fixture generator. It adds a third simulated child and uses the same simulated maternal founder who actually contributed to each existing son. The baseline engine input contains only the original 18 profiles. Each extra observation uses the same MyHeritage-style panel as the sons. Every arm of a repeat uses the same extended pedigree, haplotypes and assays. This separates the impact of observing DNA from the impact of adding a relationship to the tree. [Frozen protocol](PROTOCOL.md)

From this directory, set `DACIA_REPO` to an absolute path to the checkout and `ALPHAPEEL_PYTHON` to the interpreter of your separately installed AlphaPeel 1.4.0. The study used Python 3.12.14, NumPy 2.2.6, Numba 0.61.2 and llvmlite 0.44.0. Allocate an empty private scratch directory. The commands below write results there and do not install any engine.

```sh
work=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1
python3 family_study.py prepare --repo "$DACIA_REPO" --work "$work" --results "$work/results"
"$ALPHAPEEL_PYTHON" family_study.py infer --repo "$DACIA_REPO" --work "$work" --results "$work/results"
python3 family_study.py score --repo "$DACIA_REPO" --work "$work" --results "$work/results"
python3 summarize_family.py "$work/results/by_seed.csv" "$work/results/summary.csv"
"$ALPHAPEEL_PYTHON" founder_sensitivity.py "$work" "$work/results/founder_sensitivity.csv"
```

The 78 fits use 13 genomes (one replay plus 12 fresh repeats) and six arms. The additional 13 sensitivity fits disable the default founder-phasing option for the baseline only. That sensitivity test was added after investigating the original false call. Each fit receives only the fixed pedigree and an arm-specific file of observed relatives. A separate scoring step reads both the probabilities and the previously withheld comparison truth. The original replay verifies every observed input report byte for byte against the published fixture.

The compressed `site_evidence.csv.gz` produced by the scoring command includes 191,448 comparable site records. Use `direct_known_letters` for alleles compelled by the observed children and available co-parent genotypes under the simulation assumptions. Read `prob_0`, `prob_1`, `prob_2` as AlphaPeel probabilities for zero, one or two alternate alleles. `called_at_0.90_alt_dosage` is empty when no complete genotype meets the cutoff. `display_status` distinguishes directly established complete, model-predicted complete, directly established partial and unresolved sites. The independent checker verifies that direct support stays visible at sites where the model supplies a full prediction. [Per-repeat counts](by_seed.csv) · [Pooled counts](summary.csv) · [Baseline sensitivity](founder_sensitivity.csv)
