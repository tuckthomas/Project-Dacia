<div align="center">

  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="apps/web/public/brand/logo-dark.svg">
    <img src="apps/web/public/brand/logo-light.svg" alt="Project Dacia – Dacian Draco" width="144" height="144">
  </picture>
  <h1>Project Dacia</h1>
  <p><strong>How much of an ancestor’s DNA can we recover from the relatives they left behind?</strong></p>

  <p>
    <a href="https://www.rust-lang.org/"><img alt="Rust" src="https://img.shields.io/badge/Rust-92442F?style=for-the-badge&amp;logo=rust&amp;logoColor=white"></a>
    <a href="https://docs.rs/axum/"><img alt="Axum 0.8" src="https://img.shields.io/badge/Axum_0.8-41354A?style=for-the-badge&amp;logo=rust&amp;logoColor=white"></a>
    <a href="https://www.postgresql.org/docs/17/"><img alt="PostgreSQL 17" src="https://img.shields.io/badge/PostgreSQL_17-416481?style=for-the-badge&amp;logo=postgresql&amp;logoColor=white"></a>
    <a href="https://react.dev/"><img alt="React 19" src="https://img.shields.io/badge/React_19-164B63?style=for-the-badge&amp;logo=react&amp;logoColor=white"></a>
    <a href="https://www.typescriptlang.org/"><img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&amp;logo=typescript&amp;logoColor=white"></a>
    <a href="https://vite.dev/"><img alt="Vite" src="https://img.shields.io/badge/Vite-654BA4?style=for-the-badge&amp;logo=vite&amp;logoColor=white"></a>
    <a href="https://www.python.org/"><img alt="Python" src="https://img.shields.io/badge/Python-35698C?style=for-the-badge&amp;logo=python&amp;logoColor=white"></a>
    <a href="https://docs.docker.com/compose/"><img alt="Docker Compose" src="https://img.shields.io/badge/Docker_Compose-1769A2?style=for-the-badge&amp;logo=docker&amp;logoColor=white"></a>
  </p>

  <p><a href="#family-studies">Explore the families</a> · <a href="#quick-start">Run locally</a> · <a href="#architecture">See how it works</a></p>

</div>

## Overview

Project Dacia is a self-hosted genetic genealogy research project. Each study starts with a family tree and a simulated genome for every person. We hide one ancestor’s DNA, give the reconstruction software selected relatives’ DNA, and compare its predictions with the hidden answer. Because we know what the ancestor inherited in the simulation, we can count exactly where the software was right, where it guessed wrong, and where the family leaves a question open.

The local app includes a read-only pedigree browser, a library of completed studies, and a Rust worker that runs new reconstructions. Search 24 fictional profiles, follow their 35 relationships in the interactive tree, or switch to the keyboard-accessible table. In **Research reports**, choose a **Family guide** for a plain-language account or a **Technical report** for methods, counts, and limitations. Each edition has its own downloadable PDF. Open a family and choose **Calculate new reconstruction** to compute a fresh result from its observed synthetic relatives. You can leave the page, return to the job, and inspect its marker calls.

## Family studies

The Wallachian and Transylvanian trees draw on historical sources. The Popescu family is entirely fictional. All three use simulated DNA and include a GEDCOM pedigree plus AncestryDNA-style and MyHeritage-style example files. You can read the PDFs here before starting the app.

| Family and example files | What the study asks | Reports |
| --- | --- | --- |
| [Vlad III Țepeș · Wallachia](fixtures/synthetic/wallachia/README.md) | What can two sons with different mothers reveal about their father? Follow ten generations of the Wallachian dynasty. | [Family guide](apps/web/public/reports/wallachia-guide.pdf) · [Technical report](apps/web/public/reports/wallachia-technical.pdf) |
| [Countess Claudine Rhédey · Transylvania](fixtures/synthetic/transylvania/README.md) | Start with three children’s DNA. How much more can we recover when we add their father, then both of Claudine’s parents? | [Family guide](apps/web/public/reports/transylvania-guide.pdf) · [Technical report](apps/web/public/reports/transylvania-technical.pdf) |
| [Elena Popescu · Olt](fixtures/synthetic/olt/README.md) | A grandmother, eleven children, and a 95-person pedigree. Which parts of Elena’s DNA can the family recover when 83 relatives contribute? What changes when her husband and parents join them? | [Family guide](apps/web/public/reports/olt-guide.pdf) · [Technical report](apps/web/public/reports/olt-technical.pdf) |

**One result from Elena’s study.** With the same 86 relatives, AlphaPeel recovered both DNA letters correctly at **2,066 of 2,458 tested positions (84.1%)** when it considered each position separately. When it followed nearby markers inherited together, that rose to **2,430 of 2,458 (98.9%)**. The linked model made 2,431 complete predictions, got one wrong, and left 27 positions without a complete prediction. The study also compares GIGI/MORGAN and HAPI2 + HAPI-RECAP on those same positions. [Results, methods, and reproducible inputs](experiments/linked-family-comparison/README.md)

## Quick start

With Docker Compose v2 and Python 3 installed, start the app from the repository root.

```sh
bash scripts/dev.sh
```

The script creates a local database password on first run, starts the services, and checks the web app and API. Open the [pedigree browser](http://127.0.0.1:5173) or go straight to [Research reports](http://127.0.0.1:5173/reports). The API exposes a [readiness check](http://127.0.0.1:8100/readyz).

To stop the stack and keep its local database, run `docker compose down`. For a native setup, environment options, and test commands, see the [development guide](docs/operations/development.md).

## Architecture

The browser reads its demo pedigree from PostgreSQL through the Rust API. The API puts reconstruction requests into PostgreSQL and immediately returns a job ID. A separate Rust worker claims one job at a time and publishes its marker calls. All three families have a built-in Mendelian method. For Elena, an operator can also configure the linked-marker AlphaPeel study using a separately installed engine. The published reports and PDFs are generated offline and remain available while a new job runs.

```mermaid
flowchart LR
    DB[(PostgreSQL)] --> API[Rust / Axum API] --> Tree[Pedigree browser]
    Data[Synthetic pedigrees and DNA] --> Study[Offline inheritance studies]
    API --> Queue[(PostgreSQL job queue)]
    Queue --> Worker[Rust reconstruction worker]
    Worker --> Calls[Live per-marker results]
    Study --> JSON[Report JSON]
    JSON --> Views[Family guide and technical web views]
    JSON --> PDF[PDF editions]
```

The development app uses synthetic data only. Authentication and personal DNA uploads are planned. The external engines used in the research are installed separately for authorized use. [Development roadmap](docs/plan.md) · [Engine distribution policy](docs/adr/ADR-011-distribution.md)

## Repository guide

| Where | What you’ll find |
| --- | --- |
| [apps/web](apps/web) · [apps/api](apps/api) | React and TypeScript views, the Axum API, and the PostgreSQL-backed demo pedigree. |
| [Rust worker](apps/worker) · [Job queue](crates/jobs) · [Reconstruction](crates/reconstruction) | Background execution, restart recovery, and native inheritance calculations. |
| [fixtures/synthetic](fixtures/synthetic/README.md) | Family trees, simulated DNA downloads, source notes, and file manifests. |
| [experiments](experiments) | Study protocols, prediction files, scoring code, and comparisons with the hidden genotypes. |
| [Report generation](scripts/example-pdf.md) | Commands to regenerate the web report data and reproduce both PDF editions. |
| [Test suites](tests) | Checks for inheritance rules, report accuracy, API behavior, and desktop and mobile workflows. |
| [Performance measurements](benchmarks/README.md) | Ten simultaneous pedigree readers on the same server with the worker idle and during a fresh reconstruction. |
