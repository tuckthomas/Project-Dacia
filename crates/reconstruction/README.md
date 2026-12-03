# Native synthetic reconstruction

`reconstruct(family)` recomputes an unordered allele call for each of the 2,464 autosomal markers from the selected observers. Wallachia uses its 18-person manifest cohort, Transylvania uses the six-person `add_target_parents` cohort, and Olt uses the 83-person `rich_extended` cohort. Each runtime snapshot contains the normalized observed genotypes, their file paths and digests, the target node, and supported biological relationships. The target has no observed genotype row. [Snapshot preparation](prepare.py)

The solver groups children by parental pair, represents each missing parent as a distinct untyped founder and propagates feasible ALT dosages up the tree of nuclear families. It rejects loops in the target’s component. At each marker, a singleton feasible dosage supports two allele copies. A shared allele across several possibilities supports one copy. Absence of a forced allele yields unresolved, and an empty feasible set yields conflict. Calls are unphased and assume error-free Mendelian transmission. Every catalog marker contributes one count to the summary, including positions with missing assays. [Implementation](src/pedigree.rs)

The pure Rust entry points are `reconstruct(&str)` and `input_version(&str)`. The method identifier is `mendelian-v1`. The version is SHA-256 over the ASCII domain string `dacia-mendelian-observations-v1` plus a NUL byte, followed by the shared catalog and the family JSON in that order. Each file is preceded by its unsigned 64-bit big-endian byte length. Thus the version binds the marker catalog, underlying observed calls, source digests, cohort and modeled pedigree. Published evaluation tables and target comparison masks are outside these inputs. [API and artifact types](src/lib.rs)

From the repository root, verify the compact snapshots, run the solver tests and print a complete artifact with these commands.

```sh
python crates/reconstruction/prepare.py --check
cargo test --locked -p dacia-reconstruction
cargo run --locked -p dacia-reconstruction --example reconstruct -- wallachia
```

The runtime compiles only `src/` and `data/`. The fixture generator and original provider reports are needed only when regenerating the compact observations.
