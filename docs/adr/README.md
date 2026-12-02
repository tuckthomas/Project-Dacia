# Architecture decision register

All fifteen records are proposed for WP-00 / PRO-5. G0 is **BLOCKED** pending owner decisions, independent reviews, dependency rights and the validation protocol. The owner has confirmed the standalone product, private repository and engine distribution direction for evaluation in ADR-011. Apache-2.0 remains a candidate. Review of this register does not authorize a deployment or a sample.

| Record | Proposed decision | Required reviewers |
|---|---|---|
| [ADR-001](ADR-001-workspace-boundary.md) | Workspace and identity boundary | Owner and security |
| [ADR-002](ADR-002-module-boundaries.md) | Backend modules and worker processes | Platform and security |
| [ADR-003](ADR-003-relational-metadata.md) | Relational pedigree and genomic artifact storage | Architecture, storage and QA |
| [ADR-004](ADR-004-assembly-coordinates.md) | Reference assembly and coordinate conventions | Owner and independent science |
| [ADR-005](ADR-005-marker-scope.md) | Marker scope and ploidy | Independent science and backend |
| [ADR-006](ADR-006-engine-protocol.md) | Versioned engine adapter protocol | Independent science and security |
| [ADR-007](ADR-007-confidence-provenance.md) | Confidence, unresolved copies and provenance | Independent science validation |
| [ADR-008](ADR-008-job-orchestration.md) | Durable scheduling and permission-scoped cache | Security and integration QA |
| [ADR-009](ADR-009-privacy-controls.md) | Deployment trust boundary, keys and retention | Owner and independent security reviewer |
| [ADR-010](ADR-010-validation.md) | Blinded human validation and calibration | Owner and independent scientific reviewer |
| [ADR-011](ADR-011-distribution.md) | Source, tool and reference distribution | Owner and license reviewer |
| [ADR-012](ADR-012-research-exports.md) | Research export identity and permissions | Owner and independent science |
| [ADR-013](ADR-013-visualization.md) | Pedigree and chromosome rendering | Accessibility reviewer and backend |
| [ADR-014](ADR-014-benchmark-budget.md) | Reference workloads, hardware and service targets | Owner and independent QA |
| [ADR-015](ADR-015-lineage-invalidation.md) | Immutable observations and dependency invalidation | Security, science and QA |

## Decision procedure

For each acceptance, record the deciding person or role, date, specific evidence, agreed constraints and any owner decision. Retain superseded decisions and link replacements. An implementation or a passing fixture does not confer approval. Identify the independent reviewer by name or confirmed role when review occurs.

[Master plan §3.3 and §18](../plan.md) · [Discovery register](../discovery.md) · [WP-00 / PRO-5](https://linear.app/project-dacia/issue/PRO-5/wp-00-discovery-and-architecture-approval)
