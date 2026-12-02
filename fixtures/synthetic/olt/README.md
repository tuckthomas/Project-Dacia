# Elena Popescu and the Olt family

Elena Popescu is a fictional Romanian grandmother born in 1932. She and Ion have eleven children. Ten have children of their own, with 3, 1, 4, 2, 3, 1, 5, 2, 1 and 4 children in birth order. Their youngest child, Costel, has none. The pedigree also follows Elena’s siblings Ilie Stoica and Ana Ionescu, Ion’s brother Marin, several of their descendants, and some of Elena’s great-grandchildren. It contains 95 people born between 1883 and 2014 and 132 biological parent–child links. Six people are named Elena Popescu and six are named Ion Popescu. The target’s ID is `synthetic-olt-elena`. Each sample and every pedigree record carries a stable ID.

The fixture contains **190 compressed synthetic DNA files**, one AncestryDNA-style array and one MyHeritage-style array for each person. The genealogy and genotypes were invented for this example. Only the marker identities, reference positions and alleles use public reference data. All relationships marked supported in the JSON are true by construction within the invented family. The GEDCOM includes each fictional birth year. [Pedigree](pedigree.json) · [GEDCOM 7](olt.ged) · [Assay manifest and exact cohort members](manifest.json) · [Marker catalog provenance](../wallachia/README.md)

## What the relatives establish

The primary example observes 83 family members while holding out Elena, her husband and both of her parents. The model called a complete genotype at **1,113 of 2,458** comparison positions (45.3%). Of those, **1,091 were correct** (98.0%). A second calculation asked which answers the sampled relatives actually permitted under error-free Mendelian transmission. It determined both copies at 337 positions, one copy at 1,863, and neither at 258. Of the 1,113 confident model calls, **336** also had a uniquely feasible genotype. At the other 777 positions the model selected among multiple feasible genotypes.

Each row adds observers to the previous row and holds the target genome, selected array for each returning observer, and comparison markers fixed. A complete model call requires genotype probability ≥0.90. A partial model call requires probability ≥0.90 of at least one copy of its nominated allele at a site without a complete call. Partial correctness compares only the allele claimed.

| Inputs | Observed | Mendelian complete / one copy / neither | Model complete | Correct among complete | Model one copy (correct) | Model unresolved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Three children | 3 | 94 / 1,781 / 583 | 94 (3.8%) | 94/94 (100.0%) | 1,782 (1,782) | 582 |
| Add grandchildren of seven untyped children | 16 | 94 / 1,781 / 583 | 586 (23.8%) | 559/586 (95.4%) | 1,368 (1,361) | 504 |
| All grandchildren, their other parents and collateral descendants | 50 | 94 / 1,781 / 583 | 775 (31.5%) | 749/775 (96.6%) | 1,392 (1,381) | 291 |
| High participation, including nine children and Elena’s siblings | 83 | 337 / 1,863 / 258 | 1,113 (45.3%) | 1,091/1,113 (98.0%) | 1,258 (1,256) | 87 |
| Optimistic addition of Ion and Elena’s parents | 86 | 1,290 / 1,140 / 28 | 2,087 (84.9%) | 2,066/2,087 (99.0%) | 352 (351) | 19 |

The 13 new grandchildren in the second arm add information about their untyped parents. At the measured markers the extra observations changed model probabilities while leaving the sets of directly established alleles unchanged. In the 83-person arm, the highest-probability genotype regardless of confidence was correct at 2,130/2,458 positions (86.7%). That denominator includes all 87 positions where even a one-copy model call missed the confidence threshold.

Eight independently simulated families with the same pedigree, 83 selected observers and fixed assay masks produced 1,126–1,186 complete default calls (45.8–48.3%). Correctness among those called ranged from 98.4% to 99.1%. The exact complete count varied from 337 to 393 across these eight additional seeds. At seed 74001, switching off AlphaPeel’s founder-phase heuristic yielded 1,110 complete calls with 1,090 correct in the 83-person arm. Each seed and both engine settings are published. [All scenario and seed results](result.json)

## Reproduce the example

From the repository root, these Python 3.10+ commands verify all genealogy and assay bytes, re-create observed engine inputs, and re-score all 26 stored target probability panels.

```sh
python fixtures/synthetic/olt/generate.py --check
python fixtures/synthetic/olt/experiment.py --check
```

Removing `--check` from the first command generates the family and its synthetic reports. To rerun inference with an existing, separately supplied AlphaPeel 1.4.0 environment, pass its Python executable. This invocation recomputes and compares both the target results and the full engine-output hashes against the recorded run. Keep that environment outside the repository.

```sh
python fixtures/synthetic/olt/experiment.py --engine-python /path/to/alphapeel-1.4.0/venv/bin/python --check
```

The worker uses a private temporary directory containing a pedigree with Elena’s node, observed dosage rows and the run plan. Elena never appears in an engine genotype row. It runs the upstream entry point under one numerical thread, extracts the three target probability rows, and records input, output and panel digests for each run. Scoring starts after all panels are frozen. The original run used Python 3.12.14, NumPy 2.2.6, Numba 0.61.2 and llvmlite 0.44.0. The output hashes allow a replay to detect differences across environments. [Frozen protocol](PROTOCOL.md) · [Fit worker](fit.py) · [Experiment and scorer](experiment.py) · [Mendelian constraint solver](direct.py)

## Reading the data

- `manifest.json` records filenames, SHA-256 of compressed and uncompressed bytes, assay call counts and every selected observer. Decompress one report with `gzip -dc fixtures/synthetic/olt/dna/ancestry/synthetic-olt-b01.txt.gz`. Each report labels its simulation and reference assembly in its header.
- `markers.tsv` contains 112 public dbSNP151 sites per autosome at one-based GRCh37/hg19 coordinates. Founder ALT probabilities are independently drawn from a uniform distribution on [0.2, 0.8). Meioses use recombination across marker gaps at an illustrative 1 cM/Mb. Founders have no population linkage disequilibrium. These assumptions and an absence of genotype error simplify the example.
- The simulator knows Elena’s two copies at every one of the 2,464 markers. Her two arrays together report calls at 2,458. Only those 2,458 enter every numerator and denominator above. The six other markers have no called comparison genotype in either array. The assay masks are identical across study seeds. The realized genotypes and their feasible sets can change.
- `target_predictions.csv.gz` contains primary probabilities for all five cohorts. `replicate_predictions.csv.gz` contains the independent rich-arm probabilities. Each has one row per catalog marker and columns for both model settings. The p0, p1 and p2 columns refer to zero, one and two ALT copies, respectively. Values are the six-decimal engine outputs.
- `direct_evidence.csv.gz` contains the primary target comparison mask, its simulated ALT dosage on comparison sites, and an exact feasible-dosage mask for each cohort. A mask is the sum of 1 for possible dosage 0, 2 for dosage 1 and 4 for dosage 2. Among comparison sites, every true genotype remained feasible.
- `result.json` gives both model variants, all counts, named cohorts, the fixed comparison-mask hash, run receipts and input/output digests. Labels are for display. Always join records by their stable IDs. Eight additional seeds are generated from the same specification without redistributing another eight copies of every provider file.

The error-free inheritance calculation constrains unordered genotypes at individual markers. A confidence threshold and correctness on selected simulated calls do not establish parental origin, chromosome-scale sequence reconstruction or performance for a real family. The very high participation and access to Ion’s file and both of Elena’s parents’ files in the optimistic arm are study assumptions.
