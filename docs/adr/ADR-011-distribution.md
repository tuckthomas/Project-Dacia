# ADR-011 — Source, tool and reference distribution

| Status | Decision date | Decision owner | Required independent review | Work packages |
|---|---|---|---|---|
| Proposed. Owner approved the direction for evaluation. Product license and release approval are pending. | 2026-12-02 | Owner / lead | License and distribution reviewer | WP-00, WP-01, WP-04, WP-09–WP-12, WP-20 |

## Context and options

Source, submodules, binaries, maps and panels have distinct terms. Bundling simplifies offline installation only where the complete dependency chain permits distribution. Separately installed tools let users bring resources they are authorized to use. A standalone engine-neutral core can ship independently, with unavailable optional tools reported explicitly.

## Owner direction for evaluation

Keep the repository private. Evaluate a permissive license for the independently distributable core, with Apache-2.0 preferred. The owner will select and grant a license after the dependency audit. Any public release still requires explicit approval.

Keep engine-specific code behind optional adapters. Use documented file formats and subprocess invocation. The core must operate with all restricted engines absent and report each unavailable analysis honestly. Early beta must be independently deliverable if HAPI-RECAP rights stay unresolved.

| Component | Evaluation and distribution boundary |
|---|---|
| Core | Audit transitive dependencies and notices. Any proposed linking to GPL code needs explicit license review. |
| HAPI2 and genetio | Treat HAPI2 linked with genetio as GPLv3. Consider a future separately packaged tool only after reviewing corresponding source, notices, build instructions and all other obligations. |
| HAPI-RECAP | Use only a separately installed executable in an independently authorized use. Exclude the original and modified code from public artifacts, including images, vendored sources, mirrors, automatic downloads and incorporated code. Obtain written clarification before expanding the proposed rights or ascribing permissions to upstream. |
| AlphaPeel | Optional. Complete the full transitive dependency and license audit before proposing distribution. |
| GIGI and MORGAN | External installations only while acquisition and use or redistribution rights for each remain unresolved. |
| Native alternatives | Evaluate independently developed implementations and published methods after copyright and patent review. Keep upstream-dependent and independent implementation work traceable. |

## Consequences and rollback

For each available external tool, support local discovery and record its version, checksum, tested protocol range and availability. Track the source URL, pinned revision, license text, notices, citations, permitted uses and provenance of each transitive component/resource. Verify the packaged contents against a distribution registry, software bill of materials and notices. Test the packaged core with every restricted engine absent and inspect release manifests for accidental bundling or download paths.

On an incompatibility, disable the affected adapter, retain safe provenance for historical runs under the approved retention policy, and test the core's independent installation again. Distributing a new core, optional package, image or reference requires a review of that artifact's dependency closure.

## Evidence and open decision

The owner specified this evaluation direction on 2026-12-02. Confirm legal interpretations, exact revisions, source and binary rights, third-party terms and core license with the owner and license reviewer before distribution. Verify maps, reference data and any redistribution of results independently. The registry, notices, SBOM and release tests require evidence at the packaging gate.

[Master plan §§0, 9, 20, 22](../plan.md) · [Discovery register](../discovery.md)
