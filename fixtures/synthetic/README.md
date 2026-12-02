# Synthetic fixtures

`pedigree.json` is a deterministic, topology-only fixture containing fictional labels and synthetic IDs. Regenerate and compare it with:

```sh
python3 scripts/generate_synthetic_pedigree.py | diff -u fixtures/synthetic/pedigree.json -
```

The API includes this JSON at compile time and validates its synthetic marker, schema, identifiers, labels, and relationships before serving it. At startup it also writes the fixture to a PostgreSQL demo table; the UI reads it through the API. This is demonstration data only, not scientific truth or a genetic dataset.

Keep private pedigree records, personal identifiers, measured genotypes and actual provider downloads outside this directory. Independent hidden-truth simulations, error injection, and fixture manifests for scientific validation remain separate WP-14 work; do not treat this basic demo fixture as that validation evidence.

## Historical example

The [Wallachian family dataset](wallachia/README.md) pairs the publicly sourced medieval genealogy of Vlad III Țepeș with 56 simulated DNA reports, a GEDCOM file and a sample manifest. It is a standalone repository example. The interactive development demo uses the fictional topology fixture above.
