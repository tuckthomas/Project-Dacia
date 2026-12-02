# Project Dacia

An early, synthetic-only development scaffold for an independent genetic genealogy and ancestral genome reconstruction platform. The API serves a deterministic demo pedigree; genetic uploads, inference, authentication, and production operation are not implemented.

## Run locally

With Docker Compose v2 and Python 3 installed, run from the repository root:

```sh
bash scripts/dev.sh
```

The script creates a local `.env` with a random password if needed, starts the Compose stack, and checks the web UI and API via the Vite proxy. It does not display the password. Open <http://127.0.0.1:5173>; the API is at <http://127.0.0.1:8100> by default. Stop with `docker compose down`.

For native setup, tool requirements, checks, and current limitations, see [Local development](docs/operations/development.md). Synthetic fixture details are in [fixtures/synthetic](fixtures/synthetic/README.md).

## Example data

[Explore the family of Vlad III Țepeș](fixtures/synthetic/wallachia/README.md) using a sourced historical pedigree, a GEDCOM export, and paired synthetic AncestryDNA-style and MyHeritage-style downloads for each of 28 profiles.
