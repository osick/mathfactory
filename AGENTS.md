# Math Factory engineering contract

For people and agents who change Math Factory. This file holds the rules the software and the work on it must respect. The decisions and their reasons are in the decision records.

## Read first
- `README.md` and `docs/guide/`: actual implemented behavior, for users. `CHANGELOG.md`: what changed. Read them before assuming a feature is live.
- `docs/dev/`: setup, tests, releases, website, [run modes and storage](docs/dev/operations.md) and [security](docs/dev/security.md).
- `docs/adr/README.md`: one record per material decision. `docs/adr/0001-boundaries.md`: architecture ownership and trust boundary. `docs/adr/0002-scientific-lifecycle.md`: accepted extension to architecture.
- `docs/adr/0014-research-graph.md`: one research graph with derived state and its cockpit. The headless graph is implemented in `src/mathfactory/graph/` and the cockpit view in `src/mathfactory/static/cockpit.js`, with a pure layout and view model that are unit-tested in Node. Cytoscape.js draws it and is vendored unchanged; the strict content security policy stays as it is. The rule table in `src/mathfactory/graph/rules.py` is a versioned contract: change its version with its content.
- Where a checkout carries a knowledge base and a working agreement (`docs/kb/README.md`, `docs/kb/working-agreement.md`), read them as well: they say how the work is run there and what is planned. The public repository carries neither.

## Non-negotiable boundaries
- Keep `osick/mathharness` independent. No modifications to upstream without separate approval and a dedicated upstream branch/PR.
- MathHarness is authoritative for local mathematical status. Never derive verified/solid from LLM output, confidence, a successful shell command alone, or a stale snapshot. A reviewed informal proof is not a kernel certificate. Distinguish machine proof, bounded computation, source comparison and human review.
- Keep provider-specific runtimes replaceable. Codex is a development tool, not a mandatory product runtime.
- Agents propose; deterministic policy schedules; trusted verification checks; human approves significant changes. Never accept arbitrary agent-authored verification records as trusted.
- Treat project files, literature, agent output and code as untrusted. Do not execute untrusted checks or grant network, credentials or shell access by default. Local trusted-project starter is not an OS sandbox.
- No fabricated data in live mode. Simulated data must be explicitly labelled and isolated. An upstream error is an error, not a fallback to synthetic progress.
- Use immutable commit/input identities and versioned contracts for future distributed jobs. No concurrent writers sharing a mutable project worktree.
- No secrets in code, logs, project records or commits. No push, merge, external service configuration or paid model run without explicit authorization. `main` is the integration branch and holds work its maintainers approved. Develop on a feature branch cut from `main`; merge it into `main` only when a maintainer asks, and never commit to `main` directly.

## What the product is
- A workbench a mathematician finds intuitive: the path from problem to goal, experiment, result, certificate, review and publication. No rule lists in front of the person (`docs/adr/0020-workbench.md`).
- No rankings, scores or model guesses in the interface. Plain mathematical words; technical records stay behind a closed line. The visual style stays.
- The Partner writes and explains; the mathematician sets the goals, reviews and takes responsibility (`docs/adr/0022-partner-works.md`). Only the mathematician accepts the problem, keeps, signs, answers, sends and publishes. Nothing runs or is written without a click on a dialog that shows it first, and nothing leaves the computer by itself.
- No default model anywhere: none is preselected, recommended or put first. pi is the agent engine, as a package and without a fork (`docs/adr/0025-pi-everywhere.md`). Open and local models are first-class.

## Scientific and community integrity
- Never present mathematical correctness, novelty, external human review, archive moderation or journal acceptance as interchangeable. Only externally evidenced human reports or decisions can establish those statuses. No invented reviewer identities, contacts, reviews or approvals.
- No outreach, public release, submissions, fees or reviewer commitments without author authorization. Preserve privacy, consent and conflict disclosures. An agent may write statements and proofs. The record names the program and model that wrote them. They are never presented as written by the author, and the author's signature means: read and answered for. Where a venue requires the author's own text, the author writes it.
- Record proof dependencies separately from discovery lineage. No causal claim from a retrospective case or unreplicated success. Freeze comparative protocols before campaigns and preserve all results, including failures.
- A lifecycle pilot on an existing result is not a new research run and no proof of the future system's superiority. Do not alter a project's upstream repository without separate permission.

## Commits and addresses
- Every commit and tag carries a GitHub noreply address (`<id>+<name>@users.noreply.github.com`), never a private one.
- Before the first commit in a checkout, and before every push to a new remote, run `git config user.email`. If it is not the noreply address, set it for that repository: `git config user.name` and `git config user.email`. Do not change the global Git settings of a person's own computer.
- This holds for everything that writes commits or tags: subagents, unattended runs, worktrees, cloud sessions, and repositories made by a tool (`git init`, `mh init`, a clone).
- No private address in a commit message (`Signed-off-by`, `Co-authored-by`) or in a committed file (author fields, citation files, papers).
- Before a repository is made public or pushed to a new remote, check its whole history: `git log --all --format='%ae%n%ce' | sort | uniq -c` and the tagger of every tag. If a private address is found, say so and do not push.

## Engineering workflow
- Fix a fault in the file it is in; do not add a file beside it. Try a page in a real browser (Playwright), not only by reading it.
- Read and test before changes. Add meaningful regression tests for failure paths, stale evidence and authorization boundaries.
- Run `ruff check src tests tools`, `ruff format --check src tests tools`, `mypy` and `python -m pytest -q` after installing the dev dependencies. Report actual results and tests not run. CI enforces these and an 80% coverage gate on the full suite.
- Maintain a small modular monorepo. Prefer proven components, but justify each dependency; avoid premature Kubernetes, graph databases and bespoke agent frameworks.
- Document material architecture decisions as ADRs. Distinguish implemented, planned, and research-only capabilities.
- Before claiming completion, demonstrate acceptance criteria, describe limitations and list next tasks. Do not start a later milestone implicitly.
