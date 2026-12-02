# ADR-002 — Backend modules and worker processes

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Lead / backend | Platform and security | WP-00, WP-01, WP-03, WP-08 |

## Context and options

HTTP requests must stay responsive while scientific commands can run for minutes, restart, or require incompatible runtimes.

A single process would simplify startup but share failures and privileges with scientific executables. Separate network services add deployment, identity and recovery work to every module. A modular API and separately launched workers give one operator a smaller initial deployment.

## Proposed decision and consequences

Keep genealogy, orchestration and authorization behind explicit domain interfaces in the Rust/Axum application. Submit long jobs via an immutable run reference. Isolate tool execution from API memory and network permissions.

Cancellation, failure and result publication need a durable protocol. Workers must receive only the identifiers and capabilities needed for an authorized attempt.

## Migration and rollback

Keep versioned request, job and artifact contracts. Extract a service only when measurements justify its cost. Route new jobs back to a compatible worker on rollback and preserve historical manifests.

## Evidence and open decision

The repository contains API and worker scaffolding. Separate executable names alone do not demonstrate isolation or durable processing.

Backend and platform to review failure domains and observe process restart, cancellation, resource limits and readiness on the owner's deployment target.

[Master plan §§3.1–3.2, 6](../plan.md) · [Discovery register](../discovery.md)
