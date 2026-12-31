# ADR 0008 — Preserve reviewed finite computations

The local owner needs to retain validated integer witnesses independently of the worker queue. Extend [ADR 0006](0006-local-attempts.md) with a separate owner command. Use the existing append-only Registry implementation in a dedicated private database at `tmp/agent-evidence.sqlite`. This keeps example evidence separate from the research catalog of a capture. The queue stays the operational history.

A preview binds the attempt, job bytes, pinned commit, project tree, worker and checker hashes, exact output, mathematical scope and storage effect. Its canonical JSON digest is the record ID. The owner admits the output locally, then explicitly requests recording by preview digest. The recorder opens the queue read-only, requires terminal admission, reconstructs the job from current trusted inputs, repeats exact arithmetic replay, and checks the tree again before writing. A single transaction adds the input, witness bytes and manifest. Retrying the same write is idempotent. No worker may choose a path, run a checker, supply a verdict or trigger a write.

The registry can replay a historical record without a queue or project checkout using the matching factory checker and supported example profile. This checks finite identities only. Current project applicability requires fresh evidence. The private file includes decimal strings for exact browser inspection. The web API and standard offline preview omit these rows.

The local account is trusted. Digests bind content, without authenticating a human identity. There is no signature, external review, release, edit to MathHarness or merge into a canonical research repository. Keep both databases and private HTML files under owner control. Back them up before clearing tmp.
