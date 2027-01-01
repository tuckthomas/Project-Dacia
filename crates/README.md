# Shared Rust modules

- [jobs](jobs/src/lib.rs) implements the PostgreSQL reconstruction queue, leases, cancellation, and publication.
- [postgres](postgres/src/lib.rs) exposes SQLx to the workspace with PostgreSQL JSON and migration support. Enabling `json` or `migrate` on the top-level SQLx 0.8 crate can [lock unused database drivers](https://github.com/rust-lang/cargo/issues/10801) and their dependencies. Enable those features on the driver and macro crates instead.
- [reconstruction](reconstruction/README.md) computes Mendelian marker calls from the three built-in synthetic family cohorts.

The dependency boundaries for future modules are recorded in the [development plan](../docs/plan.md).
