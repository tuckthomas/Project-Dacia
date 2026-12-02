# Wallachian fixture checks

Run from the repository root with Python 3.10 or later.

```sh
python3 -B -m unittest discover -s tests/wallachia -v
```

The tests use the checked-in public historical pedigree, frozen marker annotations and simulated sample files. They require no network or third-party Python packages.

- The historical graph checks document ancestry, descendants and collateral lines, verify that source IDs resolve, and keep competing Vladislav II parentage out of the supported graph. The GEDCOM check compares the exported edges and source references with that supported graph.
- The sample checks parse both export formats, validate manifest hashes and input mapping, and compare shared calls across providers. At mutually called sites they check transmission against each available supported parent and each complete supported trio. A second run removes the disputed edges and checks for identical genotypes.
- The regeneration check compares a fresh temporary run with the checked-in files. It verifies that `--check` reports modified, missing or unlisted outputs and leaves the files as found.

The tests exercise fixture integrity and simulated inheritance. Claim interpretation depends on the cited historical sources, and the public target files are available to anyone running the tests.
