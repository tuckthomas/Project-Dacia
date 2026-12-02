# Did denser testing of the same relatives help?

With AlphaPeel's default founder-phase setting, adding 1,008 loci to the same 18 relatives **reduced the number of correct complete calls from 115 to 61** on the original chromosome 22 markers. Twelve independent simulated families contributed 112 target markers each. Both arms used the same family, target truth and post-mask relative genotypes at those 112 anchors in each replicate. The dense run saw extra synthetic markers between them. [Frozen protocol](PROTOCOL.md) · [Per-seed results](per_seed.csv)

| Primary endpoint across 1,344 target loci | 112-marker input | 1,120-marker input |
|---|---:|---:|
| Complete genotype passing GP ≥0.90 | 145 (10.79%) | 96 (7.14%) |
| Correct among complete calls | 115/145 (79.31%) | 61/96 (63.54%) |
| Correct complete calls / all eligible | 115/1,344 (8.56%) | 61/1,344 (4.54%) |
| One-allele statements at otherwise incomplete loci | 1,119 | 1,172 |
| Correct among one-allele statements | 1,099/1,119 (98.21%) | 1,132/1,172 (96.59%) |
| Neither threshold passed | 80 | 76 |

A one-allele statement means that the model assigned ≥0.90 probability that the target carries at least one copy of the selected allele. It does not identify the inherited homolog, source parent, other allele or phase. Among the original markers, the dense input gained 25 complete calls and lost 74. An additional 11 markers passed in both arms with different genotypes. All 11 occurred in seed 22011. Across the 12 seed pairs, complete-call count changes ranged from −26 to +4 (median −1); three increased, six decreased and three were unchanged. Pooled conditional accuracy at the ≥0.90 threshold fell well below 90% in both arms. [Primary aggregates](summary.json)

## Sensitivity to founder-phase handling

After the primary results were frozen, all pairs were refit after disabling only AlphaPeel's founder-phase heuristic. On the sparse input, 67 complete calls included 58 correct (86.57%). On the dense input, 94 included 63 correct (67.02%). The pooled gain of 27 complete calls included five additional correct calls. Eight seeds lost calls, two gained and two tied. Seed 22011 alone gained 60 complete calls, 32 correct. The sensitivity analysis changes the sign of the pooled call-count difference. Across both settings, the experiment gives no consistent improvement in correct complete recovery from denser observations. [Sensitivity design](SENSITIVITY.md) · [Sensitivity by seed](sensitivity/per_seed.csv) · [Sensitivity totals](sensitivity/summary.json)

## Scope and verification

- The sparse anchors occupy four clusters. Adding interior sites reduces the largest marker gap from 8,232,022 to 24,949 bp. The simulator uses a constant 1 cM/Mb Haldane map. Both AlphaPeel runs use identical physical interval length and recombination settings. Its per-interval transition approximation is evaluated on a different grid in each arm. This comparison measures that combined change in information and numerical representation.
- The target and its ancestors were untyped. Both arms used the same 18 relatives' simulated calls, supported edges, independent unrecorded co-parents and assay masks at all anchors. Founder haplotypes lack population LD, which in real panels can make adjacent added markers redundant or informative through different mechanisms. These percentages apply to one chromosome interval, this pedigree and simulator, 12 seeds, five peeling cycles and a single operating threshold. No probability calibration on human genotypes was performed.
- The 24 primary fits took 22.33 seconds in one warmed process, including initial JIT compilation. Peak RSS was 246,044 KiB. A separate fresh process regenerated all inputs and reran all 24 fits. Input and truth hashes, full engine output, target prediction hashes and the two scored result files matched byte for byte. All 24,192 post-mask observer/anchor entries were identical across the paired panels. The engine received only pedigree, map and observed-relative genotype files. [Receipts](evidence.json) · [Replay](replay.json) · [Reproduction instructions](RUN.md)
