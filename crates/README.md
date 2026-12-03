# Shared Rust modules

- [jobs](jobs/src/lib.rs) implements the PostgreSQL reconstruction queue, leases, cancellation, and publication.
- [reconstruction](reconstruction/README.md) computes Mendelian marker calls from the three built-in synthetic family cohorts.

The dependency boundaries for future modules are recorded in the [development plan](../docs/plan.md).
