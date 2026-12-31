# ADR 0001 — MathHarness as the independent mathematical record

Status: proposed baseline, implemented for the initial read-only adapter.

## Context
`osick/mathharness` at `9222912f6254cd68f6997b9bfea816e113b73c3c` implements Markdown/Git blueprints, seals, computed statuses, blind reviews, Lean verification, computational replay, and project journals. Its design explicitly excludes a distributed scheduler, database and direct model calls. The Math Factory architecture adds those surrounding capabilities without replacing its core.

## Decision
Use `osick/mathfactory` as a single modular monorepo alongside `osick/mathharness`. Integrate initially through CLI JSON snapshots, not by forking the harness or duplicating status rules. The controller will later manage tasks and resource policies; the execution layer will produce candidates; verification remains separate. Git/MathHarness remains the canonical project-local evidence record. A future index is a rebuildable projection, not a second authority for mathematical validity.

Use Python/FastAPI as first backend; simple browser UI for the initial vertical slice; React/TypeScript proposed for richer workspace. Future modules: controller, worker adapters, verification gateway, discovery tools, knowledge index, publication, analytics. No commitment yet to a workflow engine or storage vendor.

## Consequences
The first integration is portable and reversible. Upstream schema changes require compatibility tests. Distributed use requires additional isolation, full provenance, trusted evidence admission and authorization; current hashes and Git are not an anti-forgery boundary. A local `mh` status reflects its own evidence model, not an unconditional mathematical guarantee. Multi-project or multi-team hosting requires authentication and access control before exposure.
