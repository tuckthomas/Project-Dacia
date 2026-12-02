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

Open **Research reports** in the running app and choose a family. The **Family guide** walks through what its relatives reveal in everyday language. The **Technical report** gives the study design, evidence, denominators and limitations. Each tab has its own PDF download. [Local report library](http://127.0.0.1:5173/reports)

- [Vlad III Țepeș of Wallachia](fixtures/synthetic/wallachia/README.md) examines what two sons and more distant relatives can reveal about their father.
- [Countess Claudine Rhédey of Transylvania](fixtures/synthetic/transylvania/README.md) adds a shared co-parent and both of the target’s parents to a three-child example.
- [Elena Popescu of Olt](fixtures/synthetic/olt/README.md) is a fictional Romanian grandmother with eleven children. The study tests how much a much larger family can tell us when different branches supply DNA.

Each example includes a GEDCOM pedigree and simulated DNA in two consumer-style formats. The first two pedigrees draw on historical sources. All people and relationships in the Olt example are invented. The reports distinguish directly supported letters, model confidence and correct complete answers per 100 scorable sites. [Report generation instructions](scripts/example-pdf.md)

The reports also show what changes when the same software follows inherited stretches of DNA across neighboring markers. The study records which pairs the software called, which matched the withheld answer, and how often the answer changed in fresh simulations. [Linked-marker and external-engine comparisons](experiments/linked-family-comparison/README.md)
