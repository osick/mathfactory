# ADR 0011 — Personal work in the live application

Accepted for the local M3c editor.

## Decision

Use the existing application shell in all viewing modes. My Work selects a task. Workspace selects any statement, including those with no tasks. Both use the same project selector and statement reader. The scripted prototype remains separate.

[Work projection](../../src/mathfactory/work.py) derives tasks from suggestions, checks with no current seal of the same kind, and queue history. The authenticated app adds saved turns and explicit follow-ups. A job contributes one row across state changes. A suggestion never schedules a worker. Cancellation uses the existing delegation endpoint.

The authenticated app appends personal decisions to the Partner database. Each task key includes project, commit, tree, source kind, reference and source identity. The expected value binds the task to source content or job state and the latest event sequence. The owner lock serializes decisions. On write we reload the pinned snapshot, validate identity and state, and check the tree before appending. A stale form returns a conflict. An independent queue writer can still advance while a note is saved. The note stays bound to the observed version. Changes invalidate its disposition and keep previous events visible under History while the item exists.

## Boundaries

- Only the authenticated app accepts a decision. A note or disposition has no effect on a check, proof, reviewer request, budget, or attempt. Running jobs accept notes. Closing a candidate leaves admission to its own workflow.
- Public and frozen views omit personal events and Partner bookmarks. Private exports retain the existing selection of evidence. Raw private witness data remains outside the web API.
- Review files stay in the tab. Link a current entry only when the summary and entry commits match the known revision and the claim exists. This is a navigation aid. Imported metadata is unverified. Unknown revisions and historical entries remain visible in Reviews without links.
- No migration of decisions across revisions, automatic publication, reviewer contact, or model authority. An unavailable source produces an error. Empty work lists are valid.

## Checks

[Chat tests](../../tests/test_chat.py) cover authorization, stale decisions, persistence, changed evidence, cross-project isolation and browser navigation. [Live tests](../../tests/test_live.py) check real snapshots and read-only access.
