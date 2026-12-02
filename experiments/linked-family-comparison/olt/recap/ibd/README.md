# Observed-only IBD evidence for the Olt family

IBDseq reported zero segments at its default settings in both Olt cohorts. Disabling LD thinning while retaining the minimum LOD of 3 produced 79 candidate parent–relative matches in the 83-person arm and 94 in the 86-person arm. Every candidate crossed at least one unmeasured interval longer than 8 cM. These outputs let the RECAP comparison test how sensitive parental assignment is to the detector and marker spacing. [Study protocol](PROTOCOL.md) · [Machine-readable results](summary.json)

| Olt cohort | Eligible one-side donors | Unrelated observed controls | Markers after default thinning | Default segments | Gap-supported segments | Unthinned segments | Unthinned slot/control matches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 83 people | 14 | 23 | 463 / 2,464 | 0 | 0 | 79 | 0 |
| 86 people | 16 | 23 | 505 / 2,464 | 0 | 0 | 94 | 0 |

Nine children provided the shared, both-parents-masked HAPI2 reconstruction. Slots 101 and 102 each represent a locally inferred parent. The detector used a slot's genotype only at sites with two available alleles and no HAPI2 site flags. This yielded 1,983 and 1,972 usable sites, respectively. Each relative or control contributed their preselected genotype report from the cohort. The larger cohort added Elena's two parents as eligible donors. The controls were observed founders unrelated through the recorded pedigree to the focal couple and to each other. Elena's target assay, true inheritance and simulated phase were withheld. The shared HAPI2 input and all other required genetic records are synthetic. [Parent phase](../hapi2-parent-phase.json.gz) · [Cohort membership, assay hashes and control counts](members.tsv.gz)

Each autosome contains four islands of 28 markers. The longest island spans 0.484347 cM. The 66 gaps between them span 8.231763–78.018196 cM. The conservative sensitivity fit independently within each island and yielded zero segments. In the unthinned analysis, the 79 and 94 parent–relative calls all exceeded 9 cM. Twenty-four and 29, respectively, also spanned at least one HAPI2 parent-ambiguity code. The markers cannot establish continuous sharing within any of the long gaps. The synthetic recombination map assigns 1 cM/Mb to both sexes. The two sex maps have identical values and supply no crossover evidence for naming a parent. [83-person candidate table](../rich_extended-donor-candidates.tsv.gz) · [86-person candidate table](../best_case-donor-candidates.tsv.gz)

## What the packet contains

The two candidate tables record all observed eligible slot–relative calls, their LODs, donor IDs, chromosome-local inclusive marker indices, physical and genetic endpoints, jointly called marker counts, crossed gaps and HAPI2 ambiguity flags. The membership table records each eligible donor and each negative control, including people with zero matches. The batch table covers all 264 Java invocations. Each row identifies its arm, sensitivity, chromosome or island, marker counts, raw segment count, checked input hashes and raw `.ibd` output hash. The summary also records combined output, map and shared phase hashes. [Detector batch receipts](batches.tsv.gz) · [Summary](summary.json)

The versioned packet shares the phase and candidate files with the enclosing RECAP analysis. The runner regenerates unphased VCFs, raw detector outputs, per-contig logs, the three maps and 132 Feather files into an operator-selected directory. The program executables and full runtime archives stay outside this packet. [Preparation and conversion](build_evidence.py) · [Evidence verifier](check_evidence.py)

## Verify or replay

From the repository root, verify the deposited results with the Python standard library. This checks the fixture and phase hashes, observer masks, numeric IDs, all candidate coordinates, controls, per-contig receipts, and totals for each arm. A full rerun also checks every raw detector result against the recorded hash and the generated Feather rows against the candidate tables.

```sh
packet=experiments/linked-family-comparison/olt/recap/ibd
python3 "$packet/check_evidence.py"
```

For a replay, use an isolated Python environment with `pyarrow==19.0.1`, Java and a separately obtained IBDseq r1206 JAR. The original run used CPython 3.12.14 and OpenJDK 21.0.13. The JAR SHA-256 is `6b750f46f5557e8c5e2f612449d34510c14392d427632ee850de5e96e5d0c2e1`. The runner accepts the committed gzip-compressed parent phase by default. An equivalent operator-supplied JSON file can be passed with `--phase /path/to/parent_phase.json`. The expected uncompressed SHA-256 is `4fce20cb1bcbf2090025478983bfcbbd9e73ce324a3ff2112d7e35ec53dd308e`.

```sh
packet=experiments/linked-family-comparison/olt/recap/ibd
work=$(mktemp -d)
python3 "$packet/build_evidence.py" --jar /path/to/ibdseq.r1206.jar --output "$work"
python3 "$packet/check_evidence.py" --replay "$work"
```

IBDseq r1206 is the University of Washington unphased diploid IBD likelihood detector. Its distribution specifies Apache License 2.0, with MIT terms for some components. Qiao et al. used phased data and TPBWT. This experiment tests a different detector on a small related sample. No threshold was selected from comparisons to Elena's genotype. The r1206 execution logs record its actual `ibdtrim=0.0` default. The runner passes no threshold override. [IBDseq distribution and license](https://faculty.washington.edu/browning/ibdseq.html) · [Browning and Browning](https://doi.org/10.1016/j.ajhg.2013.09.014) · [Qiao et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC11118276/)
