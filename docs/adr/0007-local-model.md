# ADR 0007 — Fixed offline CPU model

Accepted for the M3a trial. This supplements [ADR 0006](0006-local-attempts.md).

The optional Qwen worker supports a single pinned snapshot and four explicit package versions. The controller records hashes for the adapter, tokenizer and weights. The model worker checks the actual bytes before parsing, uses a fixed architecture, greedy CPU decoding and a 128-token cap. It never loads Python or serialized executable objects from the model directory. Inference dependencies stay optional because they are large and platform-specific.

The operator trusts the Python installation, user package directory, native libraries and startup code. A private temporary directory and resource limits apply at launch. After library initialization and a fixed warmup, seccomp synchronizes a default-deny filter across threads before task data is read. This blocks new file opens, sockets and subprocesses. The filter cannot revoke inherited file descriptors or protect against compromised startup dependencies. The parent supplies only standard streams, fixed runtime environment settings and model paths. This remains a single-owner trial.

Model text has no admission or verification route. The controller records a candidate only after normal exit and schema validation. Checkpoints may contain incomplete text and have no authority. The private file export displays drafts as plain text with explicit status. The server and ordinary offline export expose summaries only.
