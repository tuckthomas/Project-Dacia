# Exploratory founder-phase sensitivity

Recorded after seeing the primary density result and before running this comparison. A separate earlier single-locus study raised a concern about upstream phasing of genotyped founders. Repeat all 24 primary fits and their fixed ≥0.90 scoring rules using the identical frozen inputs, truth, engine, map, cycle count and RNG initialization. Change only the AlphaPeel flag `-no_phase_founder`. This disables the upstream heuristic that seeds phased founder haplotypes using a heterozygous locus. Preserve the primary analysis and report both arms regardless of results. Do not select an arm for promotion.

```sh
"$ALPHAPEEL_PYTHON" fit.py "$work/inputs" "$work/sensitivity" --no-phase-founder
python3 score.py "$work" "$work/sensitivity-results" --fits "$work/sensitivity"
```
