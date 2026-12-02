# ADR-007 — Confidence, unresolved copies and provenance

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Genetics methods | Independent science validation | WP-00, WP-09, WP-10, WP-13, WP-14, WP-18 |

## Context and options

A phase block can be internally consistent with unknown parent identity. An engine's confidence score can be uncalibrated, and multiple engines may use the same observations.

One filled-genotype field discards partial copies and uncertainty. Averaging correlated engine scores can create misleading certainty. Distinct call, phase, attribution and evidence fields retain the information needed for later evaluation.

## Proposed decision and consequences

Preserve per-copy state, genotype, phase set, parent label status, source evidence and method at locus/block resolution. Attach calibration cohort/version to calibrated probabilities. Derive conservative and research views from immutable inputs and decision-policy versions.

Unassigned and conflicting results remain visible with reason codes. Reports expose eligible loci, accepted calls and known-copy denominators separately.

## Migration and rollback

Changing calibration or thresholds produces a new policy and view version. Prior raw scores and lineage permit a rerun under the earlier policy, subject to current permissions.

## Evidence and open decision

The plan identifies the HAPI single-allele placeholder and statistical dependence between engines. The suggested confidence values in §13 require cohort calibration.

Independent reviewer to approve semantics, conflict handling and profile thresholds using hand-checkable partial-copy fixtures and blinded matched-call-rate evaluation.

[Master plan §§2, 5.2–5.3, 12–13](../plan.md) · [Discovery register](../discovery.md)
