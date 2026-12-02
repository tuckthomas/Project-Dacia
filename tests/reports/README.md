# Research report integrity checks

Run from the repository root after the report JSON and PDF assets have been generated.

```sh
python3 -B -m unittest discover -s tests/reports -v
```

The standard-library checks rescore the original Wallachia headline and the 12-seed comparison, compare the Transylvania and Olt report counts with their source scenarios, and validate the pedigree projections. They check the signatures and embedded JSON SHA-256 digests of all six PDFs and confirm that the two previous PDF files match their technical editions. With `pdftotext` and `pdfinfo` available, the suite also checks edition-specific covers and text, searchable `Țepeș` spelling, page numbering and table values. The PDF text test reports a skip when the Poppler tools are unavailable.

Compare the existing Wallachia and Transylvania studies with the commit before the edition and Olt work.

```sh
git diff --exit-code 95d6661746fa9f065a82045d001b7b2b37475f95 \
  -- fixtures/synthetic/wallachia fixtures/synthetic/transylvania experiments/wallachia-evidence
```

The [browser checks](../web/README.md) cover homepage navigation, family switching and actual PDF downloads from the running application.
