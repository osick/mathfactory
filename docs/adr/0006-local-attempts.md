# ADR 0006 — Single-owner local attempts

Accepted for the M3a engineering trial.

The local owner runs a CLI against a private SQLite queue. One dispatcher holds an advisory lock, takes jobs in submission order and starts up to two isolated processes. Each receives only the data prepared for that job. SQLite transactions bind state transitions to events. Duplicate tokens identify the same immutable request. The API reads summaries and has no dispatch or approval route.

The owner trusts the installation, pinned examples, controller, database, Python runtime and factory checker. Project files and candidate text remain data. Python starts isolated with site processing disabled. The built-in strategy loads Linux libseccomp to restrict system calls before reading input. Each worker has its own temporary directory, empty environment, restricted descriptors, CPU, memory and output limits. The optional model command requires a trusted static binary inside Bubblewrap with private namespaces and explicitly mounted inputs. Neither runtime can supply a verification record. There is no arbitrary script executor.

Only the controller can write a local bounded result after the independent checker reconstructs each integer identity. Admission requires explicit owner action, fresh inputs, matching output digest and another replay. It records a local decision. There is no route to change the research tree, registry, reviews or MathHarness status. Host administrators and other programs running with the owner's privileges remain trusted. This design does not establish multi-user identity, tamper-proof history or general-purpose isolation. Revisit before enabling arbitrary projects or canonical changes.
