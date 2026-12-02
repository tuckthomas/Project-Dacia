# WP-00 discovery and architecture checkpoint

**Status: IN PROGRESS / G0 BLOCKED.** This is the initial discovery register, not an approval or completed dependency lock.

## Owner-confirmed scope
- [x] Product name: Project Dacia; repository: tuckthomas/Project-Dacia.
- [x] Standalone platform, not an extension of existing genealogy software.
- [x] Private repository now; owner intends public release no earlier than early beta, with explicit release approval.
- [x] Initial genealogy reconstruction objective and pilot outlined in the master plan. Do not introduce actual family data into this repo.
- [x] Work package backlog and agent operating instructions initialized; [Linear project](https://linear.app/project-dacia/project/project-dacia-4915ffa890e9) is authoritative for issue status, dependencies and milestones. WP-00: [PRO-5](https://linear.app/project-dacia/issue/PRO-5/wp-00-discovery-and-architecture-approval).
- [ ] Approve architecture and interface contracts (ADR-001–015).
- [ ] Approve canonical build/coordinate maps, initial marker policy and reference licenses.
- [ ] Approve deployment/network model, hardware budget, privacy/key/retention strategy, license and independent validation protocol.
- [ ] Approve source distribution and any third-party engine/reference resource restrictions.

## Candidate dependency inventory
These are links and candidates from plan §22, not pinned or licensed-for-redistribution assertions. The original plan records its primary-source checks; each implementing agent must recheck the exact revision. Do not download data or execute external engines until the required license and security checks have been recorded.

| Ref | Candidate source | Purpose and plan's verification status |
|---|---|---|
| S1 | [HAPI2 upstream repository](https://github.com/williamslab/hapi2) and [README](https://github.com/williamslab/hapi2/blob/master/README.md) | Nuclear families, PLINK inputs, family-specific phasing, JSON/VCF outputs and ambiguity semantics; checked |
| S2 | [HAPI-RECAP repository](https://github.com/williamslab/hapi-recap) | Python tool combining HAPI2 and IBD evidence; repository checked; detailed CLI/license to verify |
| S3 | Qiao et al., [Reconstructing parent genomes using siblings and other relatives](https://pmc.ncbi.nlm.nih.gov/articles/PMC11118276/), DOI [10.1101/2024.05.10.593578](https://doi.org/10.1101/2024.05.10.593578) | Human reconstruction method, attribution, crossover maps, masking experiments and partial-copy representation; checked |
| S4 | [AlphaPeel repository](https://github.com/AlphaGenes/AlphaPeel), [documentation](https://alphapeel.readthedocs.io/en/latest/), [genotype probability format](https://alphapeel.readthedocs.io/en/latest/file_formats/data_file_formats/geno_prob.html) | Pedigree inference, Python/NumPy/Numba, MIT license, probability outputs; checked |
| S5 | Whalen et al. (2018), [Hybrid peeling for fast and accurate calling, phasing, and imputation with sequence data of any coverage in pedigrees](https://doi.org/10.1186/s12711-018-0438-2) | Algorithm reference; cited by upstream; detailed study review required in WP-11 |
| S6 | [GIGI official software](https://faculty.washington.edu/wijsman/progdists/gigi/software/GIGI/GIGI.old.html) | MORGAN `gl_auto` inheritance-vector inference followed by GIGI imputation; checked |
| S7 | Cheung, Thompson & Wijsman (2013), [GIGI: An approach to effective imputation of dense genotypes on large pedigrees](https://pmc.ncbi.nlm.nih.gov/articles/PMC3617386/) | Human pedigree comparator; full paper review in WP-12 |
| S8 | [snps repository](https://github.com/apriha/snps) | DTC format ingestion, build detection/remapping and QC; checked |
| S9 | [lineage candidate repository](https://github.com/apriha/lineage) | Candidate comparison/visualization component; capabilities, availability and license to verify before adoption |
| S10 | [PLINK 2 documentation](https://www.cog-genomics.org/plink/2.0/) | QC, genotype interoperability, relationship metrics; verify command/version |
| S11 | [bcftools/htslib](https://www.htslib.org/) and [VCF/BCF format specifications](https://github.com/samtools/hts-specs) | Genomic interchange, allele normalization and format correctness; verify versions |
| S12 | [Beagle](https://faculty.washington.edu/browning/beagle/beagle.html) | Optional population phasing/imputation comparator; verify reference terms and license |
| S13 | [HAPI-DNA online tool](https://hapi-dna.org/hapi/) | Limited one-missing-parent comparison workflow; not a backend dependency; checked |
| S14 | [GEDmatch Lazarus overview](https://www.gedmatch.com/education/the-lazarus-tool-how-to-bring-dna-back-from-the-dead/) | External research comparator and conceptual workflow; verify current policies before use |
| S15 | [GEDCOM specification](https://gedcom.io/) | Genealogy interchange; not internal data model; verify supported versions |
| S16 | [Axum](https://github.com/tokio-rs/axum), [SQLx](https://github.com/launchbadge/sqlx), [PostgreSQL](https://www.postgresql.org/), [React](https://react.dev/), [Vite](https://vite.dev/) | Proposed engineering stack; pin and verify compatibility in WP-00/01 |

For each candidate record: upstream URL, selected release/commit, acquisition command, SHA256/digest, build/test OS, runtime/compiler versions, license text and redistribution obligations, citations, expected input/output and coordinate conventions, known limitations, owner/reviewer. Verify the HAPI2 independent-nuclear-family behavior and ambiguity metadata, RECAP's IBD inputs, AlphaPeel recombination/priors/loops/ploidy and probability outputs, and GIGI/MORGAN dependencies. Treat population references, genetic maps and FASTA/chain files as separately licensed/versioned resources.

## WP-00 review materials

The owner selected a modular core with optional, separately supplied engines as the direction for evaluation. The decision, software and reference rights evidence, scalar marker contract, evaluation protocol and executable database trial are available for independent review. Public distribution and scientific release gates remain open.

- [ADR-011 and outstanding legal decisions](adr/ADR-011-distribution.md)
- [Primary-source inventory](science/engine-inventory.md) and [engine attribution and permission registry](../engines/registry/)
- [Local capability discovery protocol](../engines/adapters/) and [scalar marker contract](../prototypes/markers/)
- [Independent synthetic evaluation protocol](science/validation.md) and [pedigree database trial](../prototypes/pedigree/)
- [Synthetic-only threat model](security/development-threat-model.md) and [draft rights-holder inquiry](operations/recap-rights-inquiry.md)

## Proposed first-wave assignments (not completed work)
- Lead: WP-00, review and resolve ADRs, source/contract verification, decision log.
- Platform: WP-01, isolated synthetic-only skeleton, dependency pins and CI bootstrap.
- Validation: WP-14.A/B, blinded synthetic truth protocol and metric contract. No inference agent sees hidden truth.
- Pedigree/storage/security/frontend: bounded independent design under §18.2 only; no unapproved integrations.

## Remaining decisions requiring owner input/review
| Decision | Proposed baseline | Required action |
|---|---|---|
| Product source license | Apache-2.0 preferred for evaluation | Owner selects the core license after dependency and rights review |
| Hosting and access | Private single-node Docker Compose | Specify hardware, OS, network/TLS, access model |
| Reference assembly | GRCh38 proposed | Review liftover/allele validation, maps, resource terms |
| Research data | Synthetic first | Approve eligible truth dataset and consent/licensing |
| Validation | Plan §13/§17 provisional criteria | Independent reviewer ratifies metrics, calibration and error tradeoffs |
| Security and consent | Local-first, least privilege, explicit sample consent | Approve keys, retention/deletion, backups, permitted uses |
| Engine distribution | Owner selected Bring Your Own Engine for evaluation in ADR-011 | Verify rights and version compatibility separately for each engine. HAPI-RECAP remains optional |

## G0 stop conditions
Do not declare WP-00 done or G0 passed merely because this register exists. All P0 candidates need pin/acquisition/license checks, ADRs need acceptance or blockers, contracts need review, and scientific validation design requires independent approval. See [issue #1](https://github.com/tuckthomas/Project-Dacia/issues/1).
