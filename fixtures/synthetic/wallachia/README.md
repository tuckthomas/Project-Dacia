# Vlad III Țepeș and the dynasties of Wallachia

Explore a medieval family across ten generations, then compare what two consumer-style DNA downloads would look like for the same simulated person. The names and family relationships come from public historical sources. **Every DNA call is invented.** No one in this pedigree was tested for this example.

## Start with the tree

Import [wallachia.ged](wallachia.ged) into a GEDCOM 7 reader. It includes 28 profiles and the 26 parent–child relationships supported by the cited sources. For example, five generations lead from Basarab I to Vlad III, and four descend through Mihnea cel Rău to Mihnea Turcitul. The tree follows two of Vlad’s brothers through their grandchildren, and his second cousin Basarab II through his son and grandson. These are selected lines of descent. The JSON also records two competing accounts of Vladislav II’s father. Both are excluded from the GEDCOM and the DNA simulation. [Pedigree JSON](pedigree.json) · [Claim-by-claim historical sources](SOURCES.md)

## Try the DNA examples

| Try this | Files |
|---|---|
| Compare two formats for Vlad III’s synthetic sample | [AncestryDNA-style TSV](dna/ancestry/synthetic-vlad-iii.txt) · [MyHeritage-style CSV](dna/myheritage/synthetic-vlad-iii.csv) |
| Follow the same format down the direct line | [Mihnea cel Rău](dna/ancestry/synthetic-mihnea-cel-rau.txt) · [Mircea, his son](dna/ancestry/synthetic-mircea-iii.txt) |
| Use relatives as a demonstration input set | Use only the 18 paths in `observed_cohort.input_files` in the [manifest](manifest.json). This list selects one report per relative and leaves Vlad III and his ancestors out. |

Each of the 28 people has two unphased reports derived from the same simulated genome. The AncestryDNA-style text file has a tab-delimited header and two allele columns. A missing call is `0` in both columns. The MyHeritage-style file has four quoted CSV columns and a combined `RESULT`. A missing call is `--`. Each report starts with a simulation notice. The alternate report for one person is a format comparison. Counting both as independent samples would double-count that person.

The example has 2,217 markers per TSV and 2,092 per CSV, with 1,845 sites shared across formats before no-calls. These small panels exercise parser differences, partial overlap and missing data. Commercial chip manifests and full-scale DNA downloads have different coverage. Use the files locally for demonstrations and tests. Public target files and known seeds make this dataset unsuitable for blinded accuracy claims.

## How the files were made

- The marker catalog contains 2,464 public dbSNP build 151 SNP identifiers with one-based GRCh37/hg19 positions and forward-strand alleles. The selection uses 28 distinct sites in each of four windows per autosome. The script places windows across stained chromosome bands and filters for single-base, biallelic, forward-strand records with matching reference alleles. Only locus annotations are retained. [Frozen marker catalog](markers.tsv) · [Selection code](panel_source.py) · [UCSC hg19 dbSNP 151 Common track](https://genome.ucsc.edu/cgi-bin/hgTrackUi?db=hg19&g=snp151Common)
- The generator uses seed `1476`, invented allele frequencies and an illustrative recombination map. Children inherit a chromosome copy from each recorded parent. A missing parent contributes a separate simulated founder for that child. For example, Vlad and his recorded paternal siblings share their documented father in the simulation. Their missing mothers introduce no assumed shared maternal DNA. The model supports examples of inheritance and file parsing. Its founder frequencies and recombination assumptions do not describe medieval populations.
- The manifest maps stable person IDs to file paths, marker and no-call counts, SHA-256 hashes and the target-relative demonstration cohort. [Manifest](manifest.json)

## Reproduce or verify

The checked-in data can be used directly. Run these checks offline from the repository root.

```sh
python3 scripts/generate_wallachian_dna.py --check
python3 scripts/export_wallachian_gedcom.py --check
python3 -B -m unittest discover -s tests/wallachia -v
```

Omit `--check` to regenerate the DNA reports and GEDCOM from the frozen inputs. To independently refresh the marker source, run `python3 fixtures/synthetic/wallachia/panel_source.py > /tmp/wallachia-markers.tsv` and compare the result with the committed catalog. [Test coverage](../../../tests/wallachia/README.md)

The masked-target experiment traces what the 18 observed relatives establish about Vlad, then tests the effects of observing a third child, a mother or additional markers. [Experiment and reproducible results](../../../experiments/wallachia-evidence/README.md)
