# API development dependencies

The PRO-6 draft uses Rust 1.90.0 and SQLx 0.8.6 with PostgreSQL, Tokio, JSON and migrations. The Rust image builds the workspace with `cargo build --locked --workspace` using the same manifests and lockfile as the native build. The selected SQLx packages are `sqlx`, `sqlx-core`, `sqlx-macros`, `sqlx-macros-core` and `sqlx-postgres`, all at 0.8.6.

The December 2, 2026 lockfile audit reported `libsqlite3-sys` 0.30.1 through SQLx's optional SQLite backend and `rsa` 0.9.10 through its optional MySQL backend. Cargo records these packages in the lockfile when SQLx's shared JSON and migration features are selected. PostgreSQL is the sole database backend in the build. The inverse dependency queries below both returned `warning: nothing to print` across normal, build and dev dependency edges and all platform targets. [RUSTSEC-2026-0459](https://rustsec.org/advisories/RUSTSEC-2026-0459.html) · [RUSTSEC-2023-0071](https://rustsec.org/advisories/RUSTSEC-2023-0071.html)

```sh
cargo tree --locked --workspace --target all --edges normal,build,dev -i libsqlite3-sys
cargo tree --locked --workspace --target all --edges normal,build,dev -i rsa
```

Run `cargo audit` to review the lockfile findings and recheck the dependency graph when changing SQLx releases or features.
