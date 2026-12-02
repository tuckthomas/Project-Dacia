# Synthetic fixtures

`pedigree.json` is a deterministic, topology-only fixture containing fictional labels and synthetic IDs. Regenerate and compare it with:

```sh
python3 scripts/generate_synthetic_pedigree.py | diff -u fixtures/synthetic/pedigree.json -
```

The API includes this JSON at compile time and validates its synthetic marker, schema, identifiers, labels, and relationships before serving it. At startup it also writes the fixture to a PostgreSQL demo table; the UI reads it through the API. This is demonstration data only, not scientific truth or a genetic dataset.

Keep private pedigree records, personal identifiers, measured genotypes and actual provider downloads outside this directory. Independent hidden-truth simulations, error injection, and fixture manifests for scientific validation remain separate WP-14 work; do not treat this basic demo fixture as that validation evidence.

## Family reconstruction studies

The **Research reports** library opens each family in a plain-language **Family guide**. Switch to **Technical report** for the study design and detailed results. Both editions include a PDF download. The interactive pedigree is available in either view.

| Family | What the example tests | Repository data |
|---|---|---|
| Vlad III Țepeș of Wallachia | A masked father with two sons and a wider set of relatives | [Wallachian historical pedigree and simulated DNA](wallachia/README.md) |
| Countess Claudine Rhédey of Transylvania | Three children with one father, followed by the addition of the father and the target’s own parents | [Transylvanian historical pedigree and simulated DNA](transylvania/README.md) |
| Elena Popescu of Olt | A fictional Romanian family with eleven child branches, uneven testing across generations, and a separate comparison that adds the older generation | [Popescu family, simulated DNA and measured results](olt/README.md) |
