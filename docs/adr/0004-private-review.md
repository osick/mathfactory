# ADR 0004 — Private review records and a local summary viewer

Status — implemented for M2, awaiting owner review.

The M0 HTTP server remains unauthenticated and read-only. Adding privileged review routes would expose the private registry to a different trust boundary. Instead, the operator generates a summary and opens it in the cockpit through a local file picker. The client treats summary strings as untrusted text. It never uses the file to authorize actions. The summary contains campaign and subject identifiers, manuscript paths, change types, event names and applicability. It excludes invitation text, contacts, free-form assessments, conflicts, keys, signatures and report bodies. Even this summary is private.

An immutable request pins one catalog, claim context, linked manuscript digest, question, invitation and author preview. The author preview includes the selected source and no automatic dependency traversal. It is not a distributable release. A newer capture in the same campaign prevents approval of an old draft even if some files match. Replies to earlier requests can be retained as history without extending them to a newer version.

Only the trusted local operator can record an author decision. The operator must independently establish the correspondent's identity, authority and public key. The optional cryptography package supplies Ed25519 verification, avoiding custom signature code. A reply signs the exact JSON bytes with the request and previous event IDs. Transactional append checks reject stale predecessors. A signature demonstrates possession of the bound key. It cannot establish expertise, organizational authority, independence or the correctness of a theorem. An operator with database access remains trusted.

Private retention requires explicit consent. Changes to a report append corrections or withdrawals. A withdrawal preserves the private audit trail. This prototype does not implement deletion, public attribution, inbox integration, invitation delivery or submission. Before handling real correspondence, agree on retention and withdrawal terms with the correspondent.
