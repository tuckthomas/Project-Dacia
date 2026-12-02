# Olt fresh synthetic genome confirmation

Frozen design before fitting. Use synthetic gene-drop seed 74010, chosen as the first unused integer after the previous 74001–74009 series. Keep the fictional pedigree, catalog, both original observer memberships, selected assay formats, and each original observer's missingness pattern fixed. Realize new dosages with `experiment.realize`. Use the existing Haldane-matched transition map preparation and fixed fitting code for all 22 autosomes. Compare paired chromosome-level single-locus and multilocus AlphaPeel 1.4.0 fits for the 83-person `rich_extended` and 86-person `best_case` cohorts.

Inference inputs contain observer dosages only. The target ID appears in the unchanged pedigree so the engine can predict it. The runner writes the new observed-genotype hashes into a separate input manifest and exports frozen target predictions before the validator generates the new withheld target dosages. Only the original target's nonmissing mask is reused, for 2,458 comparison loci. Its prior allele values are discarded.

Score maximum genotype probability at 0.90, then allele-presence probability at 0.90, and report unresolved sites, all-site argmax correctness, and paired complete-call changes. Ties use the existing scorer. Keep the original and fresh experiments distinct when summarizing findings. This adds one independent synthetic inheritance draw on the same design.

From the repository root, the runner expects the pinned prior AlphaPeel environment. Scratch should be a new directory under `/tmp`. Inputs come from the supplied repository checkout and sibling `multilocus` directory. Results go to the selected output directory.

```sh
python -B /workspace/Project-Dacia-checkpoints/olt-engine-comparison/fresh-genome/run.py \
  --fixture fixtures/synthetic/olt \
  --work /tmp/dacia-olt-fresh-74010 \
  --out /workspace/Project-Dacia-checkpoints/olt-engine-comparison/fresh-genome
```
