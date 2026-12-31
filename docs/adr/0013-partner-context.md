# ADR 0013 — Research context and one Send action

Accepted for the Partner application. Updates the context policy of ADR 0009 and the external message interaction of ADR 0012.

## From question to evidence

The [context builder](../../src/mathfactory/partner/context.py) assembles a fresh task from the active project and revision. It reserves room for the user question and selection. Role instructions ask for argument, critique or formalization, including source attribution and uncertainty. Records and prior drafts are treated as untrusted text. Each context block has a source label. Omitted passage boundaries are marked with an ellipsis in brackets.

The attached statement and its recorded checks anchor the discussion. With Project sources enabled, exact IDs, shared terms in titles and statements, and proof edges select related claims. *(Until 28 December 2026 the builder also carried a hint and two statement names of the pilot project. They left the program, which names no project.)* Formal sources and manuscripts are eligible only through the pinned catalog's claim links. Excerpts are chosen by query-term overlap. Review state, discovery inputs, revision history and workflow guidance are included for relevant questions. Catalog history describes the selected capture and its predecessors. It says nothing about unpublished changes elsewhere.

For dependency questions the UI renders the recorded prerequisite IDs independently of the model text. Direct lookup questions on the small local model omit distracting proof passages and declarations. The latest complete exchange and relevant earlier exchanges from this thread compete for space. The optional Private knowledge switch adds up to three saved complete replies or owner assessments of currently accepted artifacts for the attached claim, including from other threads in this revision. It resets after sending or changing providers. Worker payloads, unrelated conversation threads and reviewer correspondence are excluded.

## Delivery and traceability

Provider selection, the message and the checked context options define one send action. Context is an optional inspection view. On external Send the browser obtains a signed task from the local server and submits it automatically. If an inspected external task is still open, it reuses that signature. Changes invalidate the preview. The server still rejects a changed prompt, provider, revision or executable. This token binds the request and does not attest that a human inspected the text. No external inference occurs when opening Context.

The owner database retains the task and the records actually included. Context used shows those labels with the answer. The source list describes input, not a guarantee of how the model used it. No embedding service or new dependency is required.

## Limits

Local input targets 1,950 tokens before chat formatting, using the checked tokenizer when available and conservative byte counting otherwise. The existing worker enforces 2,048 input and 128 generated tokens. External input is capped at 32,000 characters, with a three-minute timeout. A lexical search can miss synonyms or select an unrelated passage. The agent cannot certify mathematical results. The contributor knowledge base and unrelated repositories are outside retrieval scope.
