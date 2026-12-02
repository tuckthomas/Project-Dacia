# ADR-013 — Pedigree and chromosome rendering

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Frontend / UX | Accessibility reviewer and backend | WP-00, WP-02, WP-15, WP-16 |

## Context and options

A person can be reachable through multiple ancestry paths. Genomic tracks span many scales. Keyboard and screen-reader users need access to the same relationship and interval evidence.

A conventional tree layout is inexpensive but duplicates shared ancestors. A graph renderer can preserve identity through repeated paths. Canvas 2D supports dense tracks; WebGL has extra resource, accessibility and fallback costs.

## Proposed decision and consequences

Evaluate Cytoscape.js and a bounded table/graph prototype on a synthetic pedigree with pedigree collapse. Start chromosome tracks with bounded tiles and Canvas 2D. Include equivalent navigable tables, focus handling, text labels and explicit assembly and units.

Graph and track clients need server bounds on depth, nodes and interval width. Controlled performance, keyboard and accessibility measurements determine renderer selection.

## Migration and rollback

Keep view state in stable person/edge/interval identifiers independent of the renderer. Switch or disable a renderer without migrating scientific data or removing the table alternative.

## Evidence and open decision

Plan §14 proposes Cytoscape.js and Canvas; browser evidence from a synthetic shell applies only to the flows actually tested. Chromosome performance and accessibility approval remain open.

UX and backend to review focus order, screen-reader access, mobile sizing, collapsed repeated paths, mixed-build rejection and browser performance on named fixtures.

[Master plan §§3.2, 4.2, 14](../plan.md) · [Discovery register](../discovery.md)
