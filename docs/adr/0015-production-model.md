# ADR 0015 — Production model: a local-first application, shared through Git

Status: proposed on 16 December 2026 and accepted by the owner the same day, who asked to start step 1. Step 1 is implemented in its main parts: `mathfactory open` with the projects opened before, `mathfactory doctor`, the data folder, installation with uv, and the Partner on any repository (milestone M7a; the milestones are kept privately by the owner). Shared records are designed in [ADR 0017](0017-shared-records.md) and read; a review, a posting and a journal decision are also written, by forms in the Workbench (20 December 2026, [ADR 0020](0020-workbench.md), step W5b). A first window for step 2 runs from a source checkout (M7b, see below). Step 3 is not started. **Amended on 17 December 2026: the window comes first, and the browser is the fallback** (see [the amendment](#amendment-of-17-december-2026-the-window-first)), and implemented the same day (roadmap R1b).

## Context

The owner asked how Math Factory is used in production: as a multi-user platform, or locally like a Jupyter notebook.

A hosted platform for many users and groups would be a different undertaking. It would compete with community platforms that have sponsors and a wide community behind them, and it would need a funded operation. The owner does not want that.

Today Math Factory runs from a source checkout. `launch.sh` prepares a virtual environment and the pinned examples under the ignored `tmp/`, and starts a FastAPI server on `127.0.0.1`. The Partner modes print a private link that grants owner access. Records live in SQLite files under `tmp/`: `partner.sqlite`, `agents.sqlite`, `agent-evidence.sqlite` and `registry.sqlite` (see [run modes and storage](../dev/operations.md)). They cannot be shared with a co-author. A `mathfactory` console script exists but only serves the read-only cockpit for projects named on its command line.

Several existing decisions bound the choice:

- [ADR 0001](0001-boundaries.md): MathHarness stays the authoritative mathematical record, kept in Markdown and Git. Distributed use would need isolation, full provenance, trusted evidence admission and authorization, none of which exist yet.
- [AGENTS.md](../../AGENTS.md): project files, literature, agent output and code are untrusted. Network, credentials and shell access are not granted by default. The local trusted-project starter is not an OS sandbox. No two writers share a mutable worktree. No public release without the owner's authorization.
- [ADR 0014](0014-research-graph.md): the research graph is derived from the records by a versioned rule table (`mf/graph-rules/1`). It is never stored as a second authority.

## Options considered

| | Hosted multi-user platform | Single user only | Local-first, shared through Git |
| --- | --- | --- | --- |
| Untrusted Lean, computations and agents | Run on a shared server. Needs real sandboxes, quotas, network control and someone to operate them. | Run on the owner's machine, as today. | Each person runs them on their own machine. |
| Model and compute cost | Borne by the operator, so sponsors or billing are needed. | The user's own. | Each user's own. |
| Unpublished proofs and private reviews | On someone else's server. | Stay local. | Private material stays local. Only what the group chooses goes into the shared repository. |
| Co-authors, reviewers, formalisers | Supported. | Not supported. | Through commits and pull requests on a shared repository. |
| Effort | Accounts, permissions, operation, moderation. | Least. | Packaging, plus moving shareable records into files. |

## Decision

Math Factory is a **local-first application for one researcher or a small group**. Each person runs their own copy. There is no Math Factory server and there are no accounts.

1. **The project is a Git repository.** MathHarness already keeps a project as Markdown, Lean, a journal and seals in Git. Collaboration is commits and pull requests. A commit identifies who made a change, and each person works in their own clone, so no two writers share a worktree.
2. **The graph is derived on each machine.** Anyone who derives it from the same commit with the same rule version gets the same graph and the same state. There is no central database to keep in step.
3. **Shareable records move into the repository.** Records that a co-author or reviewer must see become append-only files in the project repository, one file per record, under a versioned contract: owner decisions, assessments, review replies, attestations, and later the Problem and Publication records of MG3. Conversations, personal notes, drafts and provider settings stay in local storage. A record written by an agent stays a proposal wherever it is stored. Where a record now enters, and how its author is checked, is designed in step 1 and needs its own ADR before records move.
4. **The outward form is a frozen dossier.** The offline export already writes a self-contained read-only cockpit (`offline.py`). Attached to a paper, a Lean repository or a submission, it shows a reader what is proved, certified, reviewed and published, and why, without installing anything. Publishing a dossier is a public release and stays the owner's decision.
5. **External institutions stay external.** Review, archive moderation, journal decisions and Mathlib acceptance happen where they happen. Math Factory records their evidence with its source and does not imitate them.

### Delivery in three steps

**Step 1 — An installable package with a doctor.** Proposed as milestone M7a.

- `uv tool install mathfactory` (or `pipx`) installs one command.
- `mathfactory open <repository>` starts the server on `127.0.0.1` with a fresh private link and opens the default browser, as Jupyter does.
- `mathfactory doctor` checks the tools around it and says exactly what is missing, with versions: Python, Git, MathHarness (`mh`), Lean through `elan`, the Mathlib cache of the project, and optionally the local model and the Codex or Claude command-line tools. It installs nothing on its own.
- Local data moves from the checkout's `tmp/` to the user's data folder (XDG on Linux and WSL2, `~/Library/Application Support` on macOS), one folder per project. `launch.sh` stays for development and the pinned examples.
- Platforms: macOS, Linux, and Windows through WSL2 only. MathHarness, the agent command-line tools and the scripts assume a Unix environment. Lean and Git run natively on Windows, but a native Windows build would double the testing for little gain. Windows forwards `localhost` from WSL2, so a Windows browser opens the address the server prints.

**Step 2 — A desktop shell with Electron.** A thin window over the same server, built only after step 1 works.

- Electron starts the backend as a child process (on Windows through `wsl.exe mathfactory serve`), waits for its address and shows only that address, with the private link token.
- The page gets no Node access: `nodeIntegration` off, `contextIsolation` on, no preload beyond what opening a folder needs. Navigation outside the local address is refused. The strict content security policy stays unchanged.
- It adds what a browser tab cannot: an application icon, recent projects, opening a project by dragging its folder in, and one window per project.
- Why Electron and not Tauri or pywebview: Electron brings one Chromium to every platform. The graph is drawn on a canvas, so one engine means one target to test, and the browser tests already run on Chromium. Its size of about 100–150 MB is small next to a Lean toolchain with Mathlib, which runs to several gigabytes. Tauri and pywebview use the system's engine, which is WebKit on macOS and Linux. The cockpit would then need testing on WebKit too, and Tauri adds a Rust build. Node is already used for the JavaScript tests.

**What the first window of step 2 does.** It is in `desktop/` and runs from a source checkout with `npm start` ([guide](../guide/desktop.md)).

- It follows the points above, with Electron 45 pinned exactly: the page has no Node access and runs sandboxed, the preload only passes a dropped folder's path, navigation elsewhere is refused, and the content security policy is unchanged.
- It adds a menu with Open Project Folder, dropping a folder in, and a switch for the Partner. Recent projects come from the page.
- **Different from the plan:** one window for all projects, not one per project. A second start brings that window forward. One server then holds one session, and with it the rule that one Partner reply runs at a time.
- **Not yet:** an installer, an application icon, signed builds (step 3), Windows through `wsl.exe`, and a check on macOS.
- **Found on the way:** `mathfactory open` printed its link a moment before it listened. A client following the link at once was refused. It now listens first.

**Step 3 — Signing, distribution and updates.** Owner decisions, not engineering defaults.

- An app distributed outside the Mac App Store needs an Apple developer account (about 99 USD a year) for signing and notarization. Windows shows warnings without a code-signing certificate.
- Automatic updates are a supply-chain risk: whoever controls the update channel controls every installation. Updates must be signed and come only from a channel the owner names, and an installation must work without them.
- Publishing builds is a public release under [AGENTS.md](../../AGENTS.md) and needs the owner's authorization.

### What the first part of step 1 does and does not do

- `mathfactory open` serves the **read-only** cockpit (Workspace, Graph, records) for any MathHarness repository, behind a private link checked on every data request, together with the expected address and origin.
- **The Partner and My Work** open on any Git repository with `mathfactory open --partner`, their records in the project's data folder ([ADR 0016](0016-partner-on-any-repository.md)). **Delegation and the queue stay with `./launch.sh` and `tmp/`.** They are pinned to the two example projects by commit and tree hash, which protects the recorded evidence. What a delegated job may run on any repository needs a decision of its own.
- The data folder holds one folder per opened project with its path and the time it was last opened. The page offers these projects under **Projects** and opens another one by its folder, so `mathfactory open` needs no argument. Step 2 adds the native parts: an application icon, dragging a folder in, and one window per project.

## Amendment of 17 December 2026: the window first

The owner decided that the window is the product, and the browser is a fallback on request. Research tools of this kind are now used as desktop applications. The assistants from Anthropic and OpenAI, for example, each offer one, with the web as a second way in. This is about the form a researcher expects, not a comparison with them.

A window does what a tab among many others cannot: an icon to start it, a menu with shortcuts, opening a file in the editor, dropping a folder in, and later the Lean infoview. The page stays the same in both, so nothing is built twice.

What changes against the steps above:

- **`mathfactory open` opens the window.** The command starts the installed window with the project folders. The window starts the server as before, so one way of serving remains.
- **The browser only on request:** `mathfactory open --browser`. It is for machines without the window: Windows through WSL2 (until the window can start the server through `wsl.exe`), a remote machine over SSH, and the tests. `--no-browser` stays: it serves and only prints the link, and the window uses it to start its server.
- **No silent switch.** If the window is not installed, `mathfactory open` says so, names `--browser` and how to install the window, and stops. `mathfactory doctor` reports the window like any other tool.
- **Finding the window:** `MF_WINDOW` names it. Otherwise the places where its packages install it are searched, then the source checkout's `desktop/` in development.
- **Step 2 is decided:** it is built, and it is the main form. Its installable packages move before the public preview: an AppImage for Linux and a dmg for macOS, unsigned at first, with an application icon. Signing and updates stay step 3 and need the owner's decisions on cost and accounts.
- **What the package holds:** Electron and the window. The Python part stays installed with `uv tool install`, and the window finds `mathfactory` as it does today. Whether a later package carries Python itself is a decision for step 3.
- **First start:** if the window finds no `mathfactory` or no MathHarness, it shows what `mathfactory doctor` says, instead of closing.

Tests are unchanged in kind. The browser tests cover the page, which is the same in both forms. The window tests run in CI on a virtual display instead of only when asked.

**As built (R1b).**

- **Finding and starting.** `mathfactory open` finds the window through `src/mathfactory/window.py` and starts it in its own session, so it outlives the terminal. It hands the window `--partner`, `--mh=PATH` and, after `--`, the absolute folders.
- **A second start** opens those folders in the window that is already open.
- **What the package holds.** The packages hold Electron and the window only; the Python part is installed with uv as before.
- **When something is missing,** the window shows a local page with the reason, what `mathfactory doctor` says, and **Try again**. It no longer closes with a dialog.
- **Packages.** electron-builder 26.18.0, pinned, builds them unsigned, with an icon drawn from the page's mark. The AppImage is built on every change to the window, the dmgs (arm64 and x64) on request or for a version tag; macOS runners cost more. They are kept as workflow artifacts with checksums. Attaching them to a release is a release step and stays with the owner.
- **Not yet:**
  - the dmg has not been tried on a Mac;
  - where unprivileged user namespaces are restricted (Ubuntu 24.04), the AppImage needs `--no-sandbox`, and a package that sets the sandbox up is open;
  - the build tools carry `tar` advisories, but nothing of them ships (`npm audit --omit=dev` is clean).

## Consequences

- No accounts, permissions, server operation or moderation are needed. The trust boundary stays the owner's machine, as today.
- Collaboration depends on Git. That suits mathematicians who already use Git for Lean and LaTeX, and is a barrier for those who do not. The desktop shell can hide Git for reading but not for sharing.
- Moving shareable records into the repository changes the registry and review contracts. It needs a new contract version and a migration that preserves every existing record, including failures. Until then the SQLite stores remain the source.
- Records from several people need signatures so that one co-author cannot write a record in another's name. Git commit signatures are the first candidate. This is designed in step 1 and is not assumed to hold before.
- A frozen dossier is static. It shows the state at one commit and says so.
- A hosted service stays possible later. A server could run the same application over the same repositories. Reconsider when several independent groups use Math Factory and ask for central hosting, and someone is ready to pay for its operation and its compute.

## Not decided here

- ~~Whether step 2 is built at all.~~ Decided on 17 December 2026: it is the main form (see the amendment).
- The file layout and signature scheme of shared records: accepted in [ADR 0017](0017-shared-records.md).
- Distribution channels, signing identities and the update channel (step 3).
- A native Windows build.
