# Independent verification of the Wallachian evidence study

The checks below use Python 3.10 or later and the standard library. They read the synthetic inputs, frozen outputs and comparison genotypes produced by the [relatives](../relatives/PROTOCOL.md) and [density](../density/PROTOCOL.md) protocols. The original trace also uses the earlier Wallachian engine trial archive. The checkers do not run AlphaPeel or estimate model probabilities.

From this directory, set `FIXTURE` to the original repository's `fixtures/synthetic/wallachia` directory and `PRIOR_ARCHIVE` to the earlier trial's `evidence.zip`. Set `RELATIVES_WORK`, `DENSITY_WORK` and `REPLAY_WORK` to the generated scratch directories for the relatives run, the primary and sensitivity density runs, and the fresh density replay. Set `ORIGINAL_CONTROL_WORK` to the scratch directory for the original trace control runs if available.

```sh
python3 -B -m unittest discover -s . -v

python3 -B verify_relatives.py "$RELATIVES_WORK" \
  --fixture "$FIXTURE" --prior-archive "$PRIOR_ARCHIVE" --results ../relatives

python3 -B verify_density.py "$FIXTURE" "$DENSITY_WORK" ../density \
  --replay-work "$REPLAY_WORK"

python3 -B verify_original.py "$FIXTURE" "$PRIOR_ARCHIVE" ../original \
  --control-work "$ORIGINAL_CONTROL_WORK"
```

Omit `--replay-work` or `--control-work` to check the corresponding primary results alone. The relatives checker supports `--inputs-only` in place of `--results` before inference has run.

## Deterministic Mendelian evidence

The checker starts with the three feasible masked-parent genotypes at each biallelic site. For each called child, it keeps only target genotypes whose transmitted allele can combine with an available co-parent allele to reproduce the child. In this zero-error model, a missing co-parent call allows either transmitted allele and a missing child call adds no restriction. Empty intersection means conflict. One remaining genotype determines both copies. Otherwise the checker counts the allele copies shared by every remaining genotype.

A heterozygote can transmit either allele, so any feasible homozygote in the direct-child model is also compatible with a heterozygote. A deterministic full call therefore requires evidence of both transmissions. Repeated observations requiring the same allele can raise a model probability for a homozygote while guaranteeing only one copy. The nine unit tests include the exhaustive one-child truth table, opposite transmissions, conflicts, missing data and changing denominators.

## Audit results

- **Relatives.** The checker matched all 78 seed-arm summaries and all 191,448 comparable site rows. It independently verified the frozen 2,464-site panel, the byte-identical passive observations and the seed-1476 replay against the published fixture. Each seed kept the same comparison mask across all six arms. The 12 fresh seeds contributed 29,456 comparison sites per arm. There were zero Mendelian conflicts and no observed target genotype fell outside its feasible set. [Relatives verification](relatives-verification.json)
- **Original threshold result.** Two children alone determine the heterozygous genotype at 70 of the 71 original AlphaPeel calls above the threshold. At the remaining locus, `rs73303335`, the children guarantee one REF copy. The early model assigned 0.999596 probability to the heterozygote and the comparison was homozygous REF. The original trace and six controls agree with the raw outputs. Removing the founder phase anchor or rotating input marker order kept the 70 correct threshold calls and dropped the incorrect one. [Original verification](original-verification.json)
- **Density.** The checker independently verified 144 input, truth and prediction hashes per configuration, 24,192 identical shared observer-anchor values, the saved anchor projections against full engine output and the 24 seed-arm summaries. The 12 seeds were 22001–22012 in the primary run, exploratory founder-phase sensitivity run and fresh primary replay. The replay matched the primary bytes. Each arm was scored at the same 1,344 anchor sites across the 12 seeds. [Density verification](density-verification.json)

| AlphaPeel run | Arm | Complete model calls | Correct complete | Posterior partial calls | Compatible partial |
|---|---|---:|---:|---:|---:|
| Primary | Sparse | 145 | 115 | 1119 | 1099 |
| Primary | Dense | 96 | 61 | 1172 | 1132 |
| Founder phase disabled | Sparse | 67 | 58 | 1209 | 1185 |
| Founder phase disabled | Dense | 94 | 63 | 1174 | 1141 |

The density partial calls describe posterior allele presence at the specified threshold. The relatives partial calls describe allele copies guaranteed by the direct-child observations in the zero-error model. Each measure uses its own stated evidence rule.
