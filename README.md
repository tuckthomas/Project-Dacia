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

Open **Research reports** in the running app to read both family studies, explore their pedigrees, or download a formatted PDF. The local report library is at <http://127.0.0.1:5173/reports>.

- [Vlad III Țepeș of Wallachia](fixtures/synthetic/wallachia/README.md) examines what two sons and more distant relatives can reveal about their father.
- [Countess Claudine Rhédey of Transylvania](fixtures/synthetic/transylvania/README.md) adds a shared co-parent and both of the target’s parents to a three-child example.

Each example includes historical sources, a GEDCOM pedigree and simulated DNA in two consumer-style formats. The reports distinguish directly supported letters, model confidence and the number of correct complete answers per 100 scorable sites. [Report generation instructions](scripts/example-pdf.md)
