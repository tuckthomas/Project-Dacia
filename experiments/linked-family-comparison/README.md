# Comparing ancestral DNA reconstruction in three synthetic families

We hid each target’s synthetic genotypes and used relatives’ files to predict them. The single-site experiment treats each marker separately. The linked experiment follows nearby markers along each chromosome. Both AlphaPeel 1.4.0 runs kept the same 0.90 cutoff for calling a complete pair. The predictions cover a sparse, clustered teaching panel on all 22 autosomes. Each row uses positions for which the target had a comparison answer.

| Target and available relatives | Correct pairs with published single-site model | Correct pairs with linked model | Correct / accepted linked pairs |
|---|---:|---:|---:|
| Vlad, 18 relatives including two sons with different mothers | 70 / 2,452 (2.9%) | 115 / 2,452 (4.7%) | 115 / 172 (66.9%) |
| Claudine, three children | 120 / 2,454 (4.9%) | 128 / 2,454 (5.2%) | 128 / 134 (95.5%) |
| Claudine, children and their father | 462 / 2,454 (18.8%) | 591 / 2,454 (24.1%) | 591 / 638 (92.6%) |
| Claudine, children, their father and both her parents | 1,037 / 2,454 (42.3%) | 1,802 / 2,454 (73.4%) | 1,802 / 1,804 (99.9%) |
| Elena, 83 relatives | 1,091 / 2,458 (44.4%) | 2,354 / 2,458 (95.8%) | 2,354 / 2,405 (97.9%) |
| Elena, same relatives plus her spouse and both parents | 2,066 / 2,458 (84.1%) | 2,430 / 2,458 (98.9%) | 2,430 / 2,431 (99.96%) |

The single-site control also ran chromosome by chromosome. For Claudine’s three children it made exactly the same complete calls as the linked fit, across all three genomes. Splitting the original single-site run by chromosome accounts for the difference between 120 and 128 correct calls on her original genome. Her six-person cohort recovered 70.3% and 71.8% correctly in two fresh simulations. [Claudine’s results, controls and replay](transylvania/RESULTS.md)

In Vlad’s original case the linked method added 139 complete predictions and dropped 38 that the single-site method had accepted. Among the additions 82 were correct. Among those it dropped 37 were correct. Across 12 fresh simulations of the 18-relative cohort, correct complete recovery rose from 4.4% to 7.4%, while correctness among accepted linked calls was 78.8%. With an additional child and one child’s mother, correct recovery rose from 13.2% to 31.6%. A separate fresh genome used seed 33001. [Vlad’s full results and per-site data](wallachia/RESULTS.md)

Elena’s additional confirmation used seed 74010 and the same 2,458 comparison positions. The linked method correctly recovered 93.4% with 83 relatives and 98.2% with 86. [Elena’s original comparison](olt/multilocus/RESULTS.md) · [Fresh-genome confirmation](olt/fresh-genome/RESULTS.md)

## Two other engines on Elena’s original genome

All three methods received the same underlying fictional family resource and were scored on the same 2,458 withheld sites. Each method used the relatives and marker information its design could accept. “Correct / all sites” measures how much of the panel was recovered correctly. “Correct / called” measures how often a complete prediction was right when the method made one.

| Method | 83 relatives, correct / all sites | 83 relatives, correct / called | 86 relatives, correct / all sites | 86 relatives, correct / called |
|---|---:|---:|---:|---:|
| Linked AlphaPeel | 2,354 / 2,458 (95.8%) | 2,354 / 2,405 | 2,430 / 2,458 (98.9%) | 2,430 / 2,431 |
| GIGI/MORGAN, 100 sampled inheritance patterns | 508 / 2,458 (20.7%) | 508 / 536 | 576 / 2,458 (23.4%) | 576 / 585 |
| GIGI/MORGAN, 1,000 sampled patterns | 770 / 2,458 (31.3%) | 770 / 816 | 909 / 2,458 (37.0%) | 909 / 919 |
| HAPI2 + RECAP, unthinned markers and independently assignable pairs | 645 / 2,458 (26.2%) | 645 / 649 | 1,173 / 2,458 (47.7%) | 1,173 / 1,180 |

**GIGI/MORGAN.** MORGAN sampled inheritance patterns using four framework markers per chromosome. GIGI then tested those patterns against the relatives’ measured alleles at each marker. In the larger run every pattern was incompatible at 1,514 sites with 83 relatives and 1,519 with 86. Those sites carry no prediction. The 100-draw and 1,000-draw runs used different seeds. A third GIGI pass compared the two depths on the same chain. The results depend on the framework, sampling and this particular observed family. [GIGI study and software attribution](olt/gigi/PROTOCOL.md) · [Counts by compatible draws and chain agreement](olt/gigi/summary.json)

**HAPI2 + HAPI-RECAP.** HAPI2 reconstructed two anonymous parents from the same nine full siblings in both cohorts. We supplied RECAP with measured collateral relatives’ segment matches from IBDseq, a detector that accepts unphased data. The published RECAP study used TPBWT with phased data. Default IBDseq returned no candidate segments in either cohort. Unmodified RECAP stopped on this input before producing a VCF. A separate private run that handled empty inputs returned zero sites. Both outcomes have undefined call accuracy. [HAPI2 and RECAP experiment](olt/recap/README.md) · [IBD study inputs and protocol](olt/recap/ibd/README.md)

Keeping nearby markers in the detector produced 79 and 94 candidate segments, and unmodified RECAP completed in both cohorts. Every candidate crossed a gap of at least 8.23 cM where no marker was measured. The table counts an emitted genotype only when it contains two distinct reconstructed copies and either parent would have the same pair, or the measured family uniquely identifies Elena at that marker. With 83 relatives, 649 complete pairs qualified, all through the first rule. With 86 relatives, 605 qualified through the first rule and 575 through the second. We never used the hidden answer to choose which parent was Elena. RECAP returns allele calls directly. The 90% model probability threshold applies to AlphaPeel and GIGI. [RECAP counts including literal output and independent assignment](olt/recap/results.json)

## Reproducibility

Each family directory records the simulated inputs, target masking, operator-supplied software, exact counts, and the commands used for replay. The primary linked runs used marker distances and the simulator’s published chromosome-switch probabilities. They did not use the target’s genotype or the actual transmitted chromosomes during inference. Accuracy on these markers describes these simulated pedigrees and gives no measurement of sequence between markers or independently calibrated confidence for a real family.

The UI and its two PDF editions read the compact comparative tables derived from the retained scores. Check the summary and published views from the repository root.

```sh
python3 -B experiments/linked-family-comparison/build_summary.py --check
python3 -B scripts/build_example_reports.py --check
python3 -B -m unittest discover -s tests/reports -v
```
