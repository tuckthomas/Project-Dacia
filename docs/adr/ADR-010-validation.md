# ADR-010 — Blinded human validation and calibration

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Independent science validation | Owner and independent scientific reviewer | WP-00, WP-10–WP-14, WP-17 |

## Context and options

Coverage, complete genotype accuracy and correct attribution measure different things. Human validity cannot be inferred from published results for other cohorts or from synthetic truth alone.

Synthetic Mendelian fixtures give exact deterministic expectations. A licensed human family holdout measures real assay, pedigree and population effects. Random SNP splitting would leak correlated haplotypes and relatives across the evaluation.

## Proposed decision and consequences

Freeze cohorts by related component, marker inclusion, error/coverage tradeoff and thresholds before opening truth. Isolate target truth, including derived copies, caches and tuning. Compare baseline and extended engines at matched quality with denominators, family-level uncertainty and false-match controls.

Human-validation G5 remains blocked without sufficient authorized independent families. Study each optional reference panel's population fit and license. Keep an explicit pedigree-only comparison.

## Migration and rollback

A new cohort, reference or threshold creates a new protocol version. Retain the prior report, split assignment and frozen metrics. Treat analysis after a look at final truth as exploratory.

## Evidence and open decision

Plan §13 proposes conditional human concordance and assigned span precision of at least 99 percent. Neither is a measured Project Dacia result or an agreed operating threshold.

Owner to approve cohort access, panel terms, acceptable error and minimum useful coverage. An independent reviewer must ratify preregistration and review leakage checks before final scoring.

[Master plan §§12–13, 17–18](../plan.md) · [Discovery register](../discovery.md)
