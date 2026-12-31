# ADR 0010 — Owner-approved local delegation

Accepted for the local Research Partner. Extends [ADR 0009](0009-research-partner.md) and reuses the [attempt controller](0006-local-attempts.md).

## Decision

The authenticated owner can delegate one built-in task at a time from a completed or truncated reply with a pinned statement. A local keyword and role heuristic suggests an editable task. The chat model has no permission to submit jobs. The owner chooses each assignment separately. Closing the proposal before approval discards it.

The controller derives the project and statement from the stored turn and reuses the queue's pinned preparation function. The preview returns a session-specific HMAC over the turn, proposal nonce and complete job including tools and input context. Approval rebuilds this data and checks the HMAC before submitting. Editing requires a fresh preview. The HMAC binds the review to its inputs. Possession of the launch link grants owner access, including the ability to request and approve previews.

Submission reserves the existing shared worker budget and writes the turn link in the same SQLite transaction. Repeating an approval reuses the attempt. The web dispatcher waits for the existing dispatcher lock and selects only that approved attempt. The independent CLI dispatcher can still claim any queued job. Workers receive only the existing pinned job contract. Chat text and credentials stay outside the worker. No extra ACP methods, model runtime, shell, network or verification permissions are added.

## Consequences

The transcript shows job status and a bounded plain-text excerpt or witness count. Agent history links back to the source turn in authenticated mode. Cancellation only targets linked jobs in the current project. A candidate still requires separate review and, where supported, verification and admission. No job result is injected into later model prompts. MathHarness retains control of mathematical status.

Background dispatch needs a running local service. A crash may leave an approved job queued until the owner runs the CLI dispatcher or cancels the job. The next dispatcher recovers interrupted attempts. Owners should inspect the whole queue before using the general CLI dispatcher. Separate transcript and queue stores mean deleting either loses links. The current design targets short local histories.
