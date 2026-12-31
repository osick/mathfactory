# ADR 0017 — Records shared through the project repository

Status: proposed on 16 December 2026 and accepted by the owner the same day, who chose signed commits as the only source of authenticity and the hidden folder `.mathfactory/`. Part of step 1 of [ADR 0015](0015-production-model.md) (milestone M7a). Step 1 below is implemented. Of steps 2 and 3, the forms for a review, a posting and a journal decision are built (20 December 2026, [ADR 0020](0020-workbench.md), step W5b); the command `mathfactory record`, the kinds `review` and `release`, and copying private assessments are not.

## Context

[ADR 0015](0015-production-model.md) makes Math Factory a local application for one researcher or a small group, shared through Git. Today the records a co-author would need sit in SQLite files on one machine:

- `registry.sqlite`: catalogs, assessments and review correspondence ([ADR 0003](0003-local-registry.md), [0004](0004-private-review.md))
- `agent-evidence.sqlite`: admitted computations ([ADR 0008](0008-private-evidence.md))
- `partner.sqlite`: conversations and personal decisions ([ADR 0011](0011-live-work.md), [0016](0016-partner-on-any-repository.md))

A co-author cannot see them, and on any project opened with `mathfactory open` the graph's facets for attestation, novelty, review, dissemination and publication are unknown: no registry capture exists there.

MathHarness already shares a large part of the research through Git, as its guide `docs/sharing.md` describes:

- statements in `blueprint/`, one file each
- every review, Lean build, re-run and signature in `checks/`, one file each, written by `mh` only
- notes, dead ends, decisions and questions in `journal/`
- `mh sign`, which records a person's signature under their Git name

`mh check --strict` fails on a file in `checks/` that `mh` did not write. MathHarness is authoritative for local mathematical status ([AGENTS.md](../../AGENTS.md)).

## Decision

### 1. Share only what MathHarness does not record

Math Factory never writes to `blueprint/`, `checks/` or `journal/`, and never copies what is there. Proofs, reviews by agents, Lean builds, re-runs and `mh sign` stay MathHarness records, read as they are.

Shared Math Factory records cover the lifecycle after the mathematics:

| Kind | What it says | Facet in the graph |
| --- | --- | --- |
| `assessment` | An author attestation, a novelty assessment, a person's review report, a deposit or a venue decision, with its source | attested, novelty, reviewed, disseminated, published |
| `review` | A human review request and what happened to it: accepted, declined, a correction, a withdrawal | none: shown in Reviews |
| `release` | The authors' decision to release named files to an audience, with citation, licenses and disclosure | published |

Assessments of proof, formal validity, alignment or computation are not shared through Math Factory. They are MathHarness checks.

Not shared by default, and in this version not at all:

- Partner conversations
- personal My Work decisions
- private review correspondence (invitations, contact details, report bodies)
- admitted computations

They stay in the user's data folder.

### 2. One file per record, named by its content

```
.mathfactory/
  records/
    assessment/3f2a…e1.json
    review/91c0…7b.json
    release/0d44…a2.json
  allowed_signers
```

- **Format.** Canonical JSON: sorted keys, no spaces, UTF-8, as `registry/store.py` encodes today. The file name is the SHA-256 of the bytes. A record whose name does not match its content is shown as corrupt and counts for nothing.
- **Append only.** A record is never edited or deleted. A correction or a withdrawal is a new record that names the one it supersedes.
- **No conflicts.** Two people on two branches create two files, and a merge keeps both, as with MathHarness checks.
- **Contract.** Each record carries `schema_version: "mf/shared/1"` and is checked against a JSON schema in `contracts/`. The graph's rule table changes its version when it starts to read them.
- **Large files** (manuscript PDFs, data) are not put into `.mathfactory/`. A record names them by path and SHA-256, and the bytes are checked where they are.
- **MathHarness is not disturbed.** `mh check --strict` and `mh status` accept the folder (tried with MathHarness 1.0.0a3). Unlike MathHarness's cache `.mh/`, `.mathfactory/` is committed: it must not be in `.gitignore`.

### 3. Bind each record to exact versions

A record names its subjects by statement ID and by a **context hash**: the SHA-256 over the text of the statement and of every statement it uses, directly or indirectly.

- This follows MathHarness's own rule. A change to a used statement voids a review; a change to a proof does not.
- A record about a manuscript adds its path and the SHA-256 of its bytes.
- The record also names the commit it was made on.
- When the current context hash differs, the record is shown as stale, never as current. It stays visible and is never removed.
- A record whose statement no longer exists is shown as orphaned.

### 4. Who made it: signed commits

The person is named in the record (`by`), with their role and any conflict of interest. That alone proves nothing: anyone can write any name into a file. Authenticity comes from Git:

- **Which commit counts.** For each record file, Math Factory finds the commit that added it and checks that commit's SSH signature, as Git verifies it, against `.mathfactory/allowed_signers`. OpenPGP signatures are not read: their trust depends on each reader's keyring, not on the project.
- **The signers file.** It uses the format of Git's `gpg.ssh.allowedSignersFile` and lists each co-author's principal and public key. The principal is a handle such as a GitHub login, never a private e-mail address: the file is committed and shared. Only a commit signed by someone already listed may change it. The first version of the file is trusted because the owner commits it.
- **What the page shows.** A record is "signed by X" only when the adding commit carries a valid signature by a key listed for X, and the record's `by` is X. Otherwise it is "unsigned" or "signature does not match". Such a record establishes no facet. It stays visible.
- **No key of our own.** Math Factory holds no key and signs nothing itself. The user's Git does the signing.
- **Merging.** A squash or rebase on a hosting service replaces the author's commit, and with it the signature. Shared records therefore need merges that keep commits: merge commits, or fast-forward.
- **MathHarness signatures** (`mh sign`) are MathHarness records. Math Factory shows them as MathHarness does. It can additionally say whether the commit that added one was signed by a listed key, without changing MathHarness's status.

A valid signature shows that the holder of a listed key added the record. It does not show expertise, independence or that a theorem is correct ([ADR 0004](0004-private-review.md)).

### 5. Writing: explicit and previewed, committed by the user

- **Explicit.** A record is written only by an explicit action of the user: a command (`mathfactory record …`) or a form in the authenticated app.
- **Previewed.** The exact bytes and the target path are shown before anything is written.
- **Only into `.mathfactory/records/`.** Math Factory writes there, nowhere else in the project, and does not commit. The user commits and signs as usual. No push, no hosting service, no automatic exchange.
- **No agent writes.** Workers, the Partner and a model never write a shared record. A record cannot be created from model output without a human writing and confirming it.

### 6. Privacy and consent

A Git repository is copied to everyone who clones it, and its history cannot be taken back. Therefore:

- **Visible to all co-authors.** A record is visible to everyone with access to the repository. The preview says so before writing.
- **Other people's consent.** A review record that names a reviewer, or carries a summary of their report, needs their recorded consent to that visibility (`consent: "group"` or `"public"`). Without it, the record names only the request and its state, and the reviewer as "a reviewer".
- **Never in a shared record:** contact details, invitation text, report bodies and private keys.
- **Public is a separate step.** Making the repository public publishes every shared record in it. That remains the owner's decision alone, as any release ([AGENTS.md](../../AGENTS.md)).

### 7. Reading

- **Projected, never cached.** The graph, Workspace and Reviews read `.mathfactory/records/` from the working tree of the project as opened. They rebuild the projection on each read, as they do the MathHarness snapshot.
- **What counts.** Each record is validated, its signature checked and its applicability computed (current, stale, superseded, orphaned, unsigned). Only a current, signed record supports a facet, through the existing rule table.
- **Invalid files.** An invalid file is listed as an error, as the graph lists a mismatch today.
- **The frozen dossier** includes the shared records of its commit with their applicability.

### 8. Existing records

- **Nothing moves by itself.** Every record in the SQLite stores stays there, including failures and withdrawals.
- **Copying old assessments.** Existing assessments are `private`. Copying one into a repository makes a new shared record that names the private one by its digest. That needs the same explicit action, and for review records the consent above.
- **A capture stays where it is.** The records of a registry capture are never written into the repository it was taken from: an upstream may not be changed without separate permission ([AGENTS.md](../../AGENTS.md)).

## Consequences

- Any project opened with `mathfactory open` can show attestation, novelty, review, dissemination and publication facets, and co-authors see the same ones after a merge.
- Collaboration needs signed commits and merges that keep them. Without signing, records are still shared but establish nothing.
- Two sources of review records exist: the local registry for private correspondence, the repository for what was agreed to share. The page shows each record's source.
- A record about a statement can go stale through an edit to any statement it uses. That is intended, and matches MathHarness.
- The `allowed_signers` file is the root of trust. Whoever controls the first commit of it controls who counts as a co-author. A dispute about it is settled among the people, not by Math Factory.

## Steps

1. **Read and verify.** Implement the contract and its schema, validation, applicability, the check of the adding commit's signature against `allowed_signers`, and the graph facets. Records are written by hand for tests only, and only the `assessment` kind is read. Acceptance: a record in a test repository changes the facet exactly when it is current and signed by a listed key, and every other case is shown and counts for nothing.
2. **Write.** `mathfactory record assessment|review|release`, with a preview and the consent fields. Acceptance: the exact previewed bytes are written, nothing outside `.mathfactory/records/` changes, nothing is committed.
3. **Show and copy.** Signers in the inspector and in Reviews, forms in the authenticated app, and copying existing private assessments.

## Not decided here

- Whether a Partner note may ever be shared, for example by turning it into a MathHarness journal entry through `mh`.
- Sharing admitted computations. They overlap with MathHarness re-runs and need their own design.
- A group whose members do not use Git.
- Signing on Windows outside WSL2.
