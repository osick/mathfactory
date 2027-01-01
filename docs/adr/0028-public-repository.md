# ADR 0028 — A public repository of its own

Status: **accepted** on 25 December 2026: the owner approved the design, which is kept privately. The first half is built (26 December 2026): the command that makes the public tree, the guard on pushes, the citation file and the jobs. The second half ran in the new repository on 31 December 2026 and 1 January 2027: its first commit, CI, the trials on a Mac and under WSL2, the tag `v0.2.0` and the draft of its release. Making it public is the owner's own step.

## Context

Math Factory was developed in a private repository. Its history holds research material that the owner keeps private, and the owner's planning. The owner wants to make the program public by one switch, after its release was made and tried where it will live.

## Decision

1. **One first commit.** The public repository starts with one commit: the files of `main` at that time, without what a list names. No earlier state is public.
2. **A new repository under the present name.** The private repository gets another name; the new one is created as `mathfactory`. So no address changes in the pages, in Help or inside the packages. A test holds every place to the one address in `pyproject.toml`.
3. **Rehearsed while private.** The new repository is created private. CI, the workflow *Release* and the packages run there before anyone else sees them, and the first alpha is tagged there. A tag is never moved: an attempt that fails is followed by the next number. The owner makes the repository public at `v0.2.0`.
4. **The program is built there from its first commit.** The private repository keeps the old history and the owner's planning: the roadmap, the milestones, the designs and the plans of the rounds. A plan is never copied into a pull request or an issue of the public repository.
5. **A command makes the tree and checks it before its one commit.** It takes the files of a commit, never of a folder, and refuses, among other things, when it finds:
   - a private mail address; a licence of another author's library is excepted by name, with the reason;
   - a file that was left out, also under another name;
   - a key or a token, by a scan with gitleaks 8.30.1;
   - a link between the pages that leads nowhere;
   - a fault in lint, in the unit suite or in the build of the wheel, run inside the tree, so that the tree stands alone.

   The command, its lists, its tests and its workflow stay in the private repository, so that the lists publish nothing. It pushes nothing and knows no remote.
6. **The two histories are kept apart.** In a Claude Code session the commit guard asks the repository a push goes to which branches it has. It refuses the push when what is sent has a first commit that those branches do not have, when an empty repository is offered more than one commit, when it gets no answer, and when it cannot read the push: a branch given through a variable or a pattern, a word it does not know before `git`, a remote changed in the same line.
7. **Making it public stays the owner's:** the switch, the release, the website and the announcements. An agent does none of these.

## The order that makes the names safe

From the moment the new repository has the old name, `origin` in a clone that was not changed reaches the public one. So the order is fixed: the private repository is renamed; every clone is pointed at its new address and that is checked; only then the new repository is created. The owner works alone, so the clones are few. In a Claude Code session, a push from a clone that was forgotten is stopped by the guard, which asks the repository itself, at the address the push goes to, and does not trust what the clone remembers.

## Ways not taken

| Way | Why not |
| --- | --- |
| The history rewritten, without the paths that stay private | Every old state and every commit message would have to be read for the private material, and one miss is public for good. |
| The present repository made public | Its history holds the private material. |
| The release rehearsed in the private repository, the public one made on the day | *Release* and CI would run in the public repository for the first time on the day, with the tag visible at once, and the tree that was rehearsed would not be the tree that is published. |
| The work kept private, with a new public commit for each release | Two places to keep alike, and a pull request from outside would have to be carried over by hand. |
| A new name for the public repository | Safer against a push from an old clone, but the address would change in every page and inside the packages. The owner chose the present name on 25 December 2026. |

## The departure from the owner's rule

The owner's rule, and the roadmap of 17 December 2026, say that a tool is published as a new repository with rewritten history. This decision takes one first commit instead, because of the private material in the old states. The owner approved that on 25 December 2026. The price: strangers do not see how the program grew.

## What was tried

| | |
| --- | --- |
| Tried, 25 and 26 December 2026 | The command on the real tree: what the list names stays, the rest goes; no private address, key, copy or dead link; lint, the unit suite and the build of the wheel pass inside the tree. Each of its refusals on a small trial repository, and ten of its guards broken on purpose. The guard on trial repositories: another first commit, a foreign history merged in, an empty repository, a clone that still names an old address, a separate address for pushes, a repository that does not answer, and nineteen forms of a push it cannot read. |
| Tried, 31 December 2026 and 1 January 2027 | The push of the tree, and CI in the new repository. The install script on one of GitHub's Macs and under WSL2 on its Windows. The signed tag `v0.2.0`; *Release* made the draft. Its files, unchanged: every checksum, the script's install and update in containers of Ubuntu 22.04 and 24.04, Debian 12, Fedora 41 and openSUSE Leap 15.6, the AppImage's window on a virtual display, the wheel with the locked versions. |
| Not tried by 1 January 2027 | The install line from its real address, which needs a public repository. The website job. The guard in a cloud session, where Git goes through a proxy. |

## Addition of 29 December 2026: what a general audience does not need stays

The list of what is left out grew. Until then it held the research material, the planning and this command. Now it also holds the pages about how the work on the program is run and what directs it: the knowledge base with the working agreement, the steering pages, the click dummies of the design work, the page on cloud sessions and a comparison note, and with them the session hooks of that way of working and three test files that belong to these alone. They stay in the private repository unchanged.

What follows from it:

- The commit guard of point 6 is one of those hooks. It keeps the two histories apart in the private repository, where the risk is. A clone of the public repository has no guard; its rule on addresses is in `AGENTS.md`.
- `AGENTS.md` is one text for both repositories. It names only pages that both have, but for one sentence that sends a session in a fuller checkout to the knowledge base and the working agreement.
- The pages on security and on run modes and storage moved to the developer pages, because pages that go lean on them.
- The decision records all go. The index marks those whose subject lives in the laboratory's repository ([ADR 0029](0029-laboratory-in-its-own-repository.md)). Two tests on the list of what goes hold that the owner of the project is spoken of in the decision records only, and that no page that goes links to one that stays.

## Addition of 31 December 2026: no alphas

Point 3 spoke of a first alpha. The owner wanted a plain number, so the rehearsal tags `v0.2.0` itself. The rest of the point stands: a tag is never moved, and an attempt that fails is followed by the next number, `v0.2.1`. The owner makes the repository public at the one that passed.

## Limits

- The checks find what they look for: addresses, listed paths, known forms of keys. A private remark in a file that is not on the list is found only by reading. The developer pages, the prototypes and the pictures were read once for that.
- The guard judges a command before any of it runs. A line that first brings another history in, by a pull, a merge or a reset, and then pushes, is judged by the state before. Such steps and the push are separate commands.
- The guard works in Claude Code sessions. A push typed by a person in a terminal is not seen by it, and neither is one hidden in a script.
- The rehearsal shows that the files install and start. It does not show that a stranger understands the program.
