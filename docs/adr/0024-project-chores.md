# ADR 0024 — A project is started, filled and committed in the program

Status: **accepted** on 24 December 2026: the owner approved the design, which is kept privately. Built the same day.

## Context

Whoever opened Math Factory for the first time needed a terminal three times: to make a project, to bring in a text they had, and to commit. [ADR 0020](0020-workbench.md) had kept Math Factory from committing at all; [ADR 0022](0022-partner-works.md) added the first commit, Keep. The owner decided on 23 December 2026 that these three steps belong in the program and that pushing stays in Git.

## Decision

1. **Three actions, each shown before it runs.** New project (Projects), Bring in earlier work (Workbench, Goal), Commit (History). They need no model. MathHarness does what it can do itself, `mh init`, `mh import-blueprint` and `mh check`, and the page shows the command.
2. **A commit is made only on the person's click,** with exactly the files they ticked, as they were shown. If a file changed since, nothing is committed and the list is read again.
3. **It carries the person's Git name and is signed when their Git signs.** The first limit of W5b, "Math Factory never commits and never signs", becomes: *it commits only what you tick and confirm, and signs only when your Git is set to.* It holds no key and no passphrase.
4. **MathHarness checks first.** Git hooks do not run, because a project from somebody else could bring one. MathHarness's own hook runs `mh check`; Math Factory runs the same check itself and commits nothing when it finds an error.
5. **All or nothing.** A commit is built beside the repository's own index, and the branch moves when it is complete. A new project is built in a hidden folder beside its place and moved when its first commit exists.
6. **Nothing is replaced.** A new project gets a new folder. A file comes in as a copy under a free name. `mh import-blueprint` leaves statements that exist.
7. **What comes in is only claimed.** The statement that is the goal is chosen by the person. Math Factory changes one line of `mh.toml` for it, and only while the goal named there has no statement.
8. **The Partner does not start by itself.** For a text MathHarness cannot read, the page writes an order into the Partner's box after the file is committed, because the Partner's copy is made from the last commit. The person reads, changes and sends it.

## What was tried

| | |
| --- | --- |
| In tests, with MathHarness and Git themselves | Each refusal and each decision above; the guards in the code were removed one at a time to see a test fail. With MathHarness 1.0.0a3 and 1.0.0a4. |
| In a real browser | The way from an empty home folder, without a Git name, to a project with a LaTeX text, a goal, two commits and an order in the Partner's box (`tests/test_chores_page.py`). |
| In the window, on a virtual display | The folder button, with a stand-in for the system's dialog. |
| Not tried | The system's own folder dialog on a person's desktop. A key held by hardware. |

## Limits

- **An existing folder does not become a project,** also not an empty one: `mh init` writes its own `AGENTS.md`, and would write it over one that is there.
- **Not in the middle of a merge or a rebase.** The page says so and leaves it to Git.
- **The LaTeX reader is MathHarness's.** It knows `theorem`, `lemma`, `proof` and labels, not an author's own names for them.
- **One file at a time.** For a paper in several files, MathHarness follows `\input`, but only the file chosen is copied into `refs/`.
- **No undo, no branches, no push.** They stay in Git.
- **A signed record** still counts only when the signature is by a key the project lists. In a project without that list, the page shows the commands that make it, for a terminal.
