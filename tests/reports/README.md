# Research report integrity checks

Run from the repository root after the report JSON and PDF assets have been generated.

```sh
python3 -B -m unittest discover -s tests/reports -v
```

The standard-library checks rescore the original Wallachia headline and the 12-seed comparison, check the Transylvania source scenario and validate the pedigree projections. They also confirm the PDF signature and embedded SHA-256 digest of the corresponding report JSON. With `pdftotext` and `pdfinfo` available, the suite checks cover text, the searchable `Țepeș` spelling, page numbering and table values. The PDF text test reports a skip when the Poppler tools are unavailable.

The existing Wallachia fixture and experiment can be compared with their pre-report commit using the following command. It covers both tracked data and source files in the two protected directories.

```sh
git diff --exit-code 89f277929dafa243bc20bb35a7291ab8f8b2e194 \
  -- fixtures/synthetic/wallachia experiments/wallachia-evidence
```

The [browser checks](../web/README.md) cover homepage navigation, family switching and actual PDF downloads from the running application.
