# Synthetic fixtures

`pedigree.json` is a deterministic, topology-only fixture containing fictional labels and synthetic IDs. Regenerate and compare it with:

```sh
python3 scripts/generate_synthetic_pedigree.py | diff -u fixtures/synthetic/pedigree.json -
```

The API includes this JSON at compile time and validates its synthetic marker, schema, identifiers, labels, and relationships before serving it. At startup it also writes the fixture to a PostgreSQL demo table; the UI reads it through the API. This is demonstration data only, not scientific truth or a genetic dataset.

No real persons, family identifiers, genotypes, or provider downloads belong here. Independent hidden-truth simulations, error injection, and fixture manifests for scientific validation remain separate WP-14 work; do not treat this basic demo fixture as that validation evidence.
