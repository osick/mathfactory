# ADR 0016 — The Partner on any repository

Status: accepted by the owner on 16 December 2026, who chose step A below. Step A is implemented. Step B is not started.

## Context

Until now the Research Partner (chat, My Work and delegation; [ADR 0009](0009-research-partner.md), [0010](0010-partner-delegation.md), [0011](0011-live-work.md)) ran only on the two pinned examples and a registry capture. Each record names the version of the project it was made on. For the examples that version is fixed: a commit and a hash over every file of the folder, written into `agents/jobs.py`. Before anything is built from a project, the folder is hashed again and compared with it. The only computation a worker runs by itself, the witness search, is specific to the 4/n and 5/n examples.

`mathfactory open` ([ADR 0015](0015-production-model.md)) reads any MathHarness project, but read-only. A project that someone works on changes all the time, so a fixed hash cannot describe it, and hashing every file again for each request costs too much once a project has a Lean build folder.

## Decision

Two steps.

**A. Chat and My Work on any repository** (implemented). `mathfactory open --partner` opens the Partner and My Work for each project named, as `./launch.sh --chat` does for the examples.

- **The version of a record** is the Git commit plus the files that differ from it. It is read with one `git status`: the commit, and the content hash of each modified, deleted or untracked file. One hash over both identifies the version. Files that Git ignores, such as `.lake`, are not part of a version. Reading the version runs no hook and no file system monitor from the project.
- **The project must be its own Git repository with at least one commit.** A folder inside another repository, or one without a commit, is refused with that reason.
- **Each turn records its commit and whether there were uncommitted changes.** The prompt says so as well. When the files change, the project is read again before the next turn is built. A turn made on an earlier version stays visible in the conversation, marked as such with its commit. Before, history was scoped to the one fixed version.
- **A decision in My Work follows the statement it is about, not the folder.** It stays while the statement's record from MathHarness is unchanged, and is pending again, with its history, when that record changes. Each event still records the version it was made on.
- **Records live in the project's data folder** (`partner.sqlite`, readable only by the user), never in the project. One process at a time per project: a second `mathfactory open --partner` on the same project is refused.
- **One reply runs at a time** across all projects of a session, as before.
- **External providers** (`--providers`) work as before: each message is shown and confirmed before it is sent.
- **No delegation.** The Delegate action is not offered, and the server refuses delegation requests for these projects. The Workspace says that no worker runs on the project.
- The names `erdos` and `five` are kept for the examples: a project with one of these names gets a suffix. *(Until 28 December 2026 the name of the pilot project was kept too.)*

**B. Delegation on any repository** (not started; needs its own decision). A delegated job would run on a frozen copy of a recorded commit, never on the working folder. It needs a general job kind in place of the example-specific witness search, for example a MathHarness check or a Lean build of one statement. The sandbox (`bwrap`, `prlimit`) exists only on Linux and WSL2. Which job kinds exist, with which limits and on which platforms, decides what may run on the user's machine. That needs a decision record of its own.

## Consequences

- The pinned examples and a registry capture work as before. Their records stay in `tmp/` and keep their fixed version.
- A turn's recorded version identifies the text the turn was about. It does not cover what MathHarness keeps in ignored folders, such as check results in a cache. The status the Partner was shown is part of the recorded prompt.
- Uncommitted work is identified by the content of the changed files, so going back to the same content gives the same version.
- The local model runs under `prlimit` and therefore on Linux and WSL2 only, as in [ADR 0007](0007-local-model.md). On macOS only an external provider answers.
