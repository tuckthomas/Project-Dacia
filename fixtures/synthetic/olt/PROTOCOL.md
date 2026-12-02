# Olt family study protocol

Fixed before generating the assay data and reading target genotypes. Every family member, relationship, date and genotype is invented. The single-locus comparison uses the existing 2,464 biallelic dbSNP151 annotations (112 on each autosome, GRCh37/hg19). Coordinates and alleles come from the pinned Wallachia catalog.

Generate the family at seed 74001. Repeat only the high-participation arm on seeds 74002 through 74009 inclusive. Each seed redraws artificial per-marker ALT frequencies, founders and meioses. Assay content and no-call masks depend on sample ID and provider, so the same positions are available across seeds. The target has two underlying simulated copies at every marker. Score only the union of target positions called by the two simulated assays. Keep these files out of the inference process and verify primary comparison dosages against the underlying gene drop after freezing all predictions.

| Arm | Selected profiles | Design |
| --- | ---: | --- |
| sparse_children | 3 | Three of Elena and Ion’s eleven children |
| grandchildren | 16 | Add thirteen grandchildren whose seven linking parents are untyped |
| extended_relatives | 50 | Add all remaining grandchildren, the ten other parents of her grandchildren and collateral descendants on both sides |
| rich_extended | 83 | Add six more children, great-grandchildren, siblings and additional partners. Elena, Ion and her parents remain masked |
| best_case | 86 | Add Ion and Elena’s two parents. This optimistic availability assumption is explicit |

Use one simulated array per observed person. Keep the same array and calls when that person stays in a larger arm. Every arm uses the same complete pedigree. Rooted at Elena, its nuclear-family factor graph must be connected and acyclic. Compute exact feasible target genotypes at each marker by propagating sets of possible unphased dosages through that graph. A uniquely feasible dosage fully determines the genotype. When all feasible dosages contain at least one copy of the same allele, count one copy. Otherwise count neither. Reject inconsistent data. This evidence assumes accurate calls, accurate biological relationships, no mutation and Mendelian transmission. It does not determine parental origin.

Run AlphaPeel 1.4.0 in single-locus mode with five cycles and six probability decimals. Run both its default and a second fit with only the founder-phase heuristic disabled. Use one computational thread and reset wrapper RNGs to 100 before each fit. Treat the first maximum as the argmax, tally ties, and use the rounded probabilities as printed by the engine. A complete model call requires a maximum genotype probability of at least 0.90. For the remainder, the higher of P(at least one REF) and P(at least one ALT) must reach 0.90 for a one-copy model call. Report complete coverage, correct/complete, partial calls and correct partial calls, unresolved loci and compatibility against direct evidence. Store per-seed counts and target probabilities, exact assay IDs and digests, engine inputs, target-panel and full-output hashes. The five main arms and eight repeat-rich arms each have two model settings. All inference finishes before scoring.

The primary presentation is rich_extended at seed 74001 using the default engine setting. The optimism arm, heuristic sensitivity and all eight independent replicates are reported whatever their outcomes. None of these synthetic scenarios measures typical participation, population-specific accuracy or valid inference for real customers.
