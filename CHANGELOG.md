# Changelog

Versions follow [PEP 440](https://peps.python.org/pep-0440/): three plain numbers, such as `0.2.0`. Until `1.0`, a new middle number may change commands and file formats, and this page says so.

## 0.2.0 — 31 December 2026

### New

- **The Workbench.** A project opens in seven stages, from Problem to Publication, each with its state and at most one next step.
- **Actions in every stage.** Accept the problem, start a statement, record a dead end or a decision, sign or reject, run the machine checks, ask an agent for a blind review, write the paper skeleton. Each shows its exact MathHarness command first and runs only when confirmed.
- **Reviews and publications** recorded as shared records in `.mathfactory/records/`. They count after their author's signed commit.
- **One line installs it,** and updates it, on Linux, macOS and WSL2. It picks the package, checks it, and says first what it will do. [Install](docs/guide/install.md).
- **The window** as the product: a `.deb` and an AppImage for Linux and a dmg for macOS, unsigned.
- **Settings and Help:** sign-ins, model, editor, installation check, About.
- **History:** the project's timeline, with its commits.

- **A calmer Partner.** One box that names its statement, one line saying what goes where and whether it may cost, with *See or change* behind it for the parts, the model and the exact text. Three ways to begin replace the role menu; *Earlier* lists conversations and kept answers together. Text selected in a statement can be asked about. With the Partner open, the Workbench's list folds away so that the statement keeps its width.
- **The Partner can work.** Under *Let it work* it writes statements, proofs and computations with the [pi](https://pi.dev) agent, in a copy of the project. It asks before it runs a program off the short list or searches a catalogue, and can be stopped. You read what would change and choose **Keep**, one commit that names pi and the model, or **Discard**. Nothing is kept that signs, answers or accepts in your name, or that conflicts with your own work. Off until allowed in each project; no model is chosen beforehand. [ADR 0022](docs/adr/0022-partner-works.md).
- **No terminal needed to begin.** *New project* makes a project with your question and its first commit. *Bring in earlier work* reads statements from LaTeX with labelled theorems, or keeps any other file as a source and prepares an order for the Partner. *Commit* in History takes the files you tick, lets MathHarness check first, and signs when your Git signs. Nothing is pushed. [ADR 0024](docs/adr/0024-project-chores.md).
- **One agent, pi, for questions, work and reviews.** The window's package contains pi 1.11.0, so neither Node.js nor a terminal is needed. Settings has one place to sign in to a provider and to choose the model; none is chosen beforehand. An agent's review runs in a copy without the journal and the notes, can compute with Python, and its cost is listed in `journal/runs.jsonl`. The models of a Claude plan are reached through an extension you install yourself. The direct connections to Codex and Claude Code and the small local model are gone; earlier answers stay readable, and an old settings file is read without them. [ADR 0025](docs/adr/0025-pi-everywhere.md).
- **pi.math, a first version** (`pi-math/`, working name): MathHarness's rules and method for the [pi](https://pi.dev) agent, so that an agent with any model can write statements and proofs in a project while signing, answering and accepting the problem stay with the mathematician. For the terminal, and the engine of the Partner that works.
- **A literature tool in pi.math.** The agent can look up arXiv, zbMATH Open and the OEIS, keep a catalogue record under `refs/`, and get the text of an arXiv paper to read (`refs/papers/`, which is not committed). The search words go to the one service asked, after the person agreed; no key, no account. A record is the catalogue's entry, not the paper, and a file under `refs/` is never replaced. [ADR 0023](docs/adr/0023-literature-tool.md).
- **Open Math models in pi.math.** With the key of one project on [Open Math OS](https://os.openmathmodel.org), given with `/login`, the platform's open models are offered in pi and work under the same rules as any other model. A platform that does not answer or refuses the key is named, and so is another model that pi starts with instead of your default. pi.math's tests now run on pi 1.11.0. [ADR 0021](docs/adr/0021-open-math-os.md).
- **A sandbox around the Partner's programs.** Python, Lean and every other program an order or an agent's review starts runs without network, without your other files and keys, and cannot write a record of a check. So the Partner computes without asking each time, and asks only for what has to leave the sandbox. It can now build Lean with the libraries your project has built. Its own machine checks are counted in the proposal and not kept. It is Anthropic's sandbox-runtime, which the window brings along; Linux needs `bubblewrap`, `socat` and `ripgrep`. Where there is no sandbox the page says why, the questions stay, and a reviewer does not compute. [ADR 0026](docs/adr/0026-sandbox.md).
- **Install by one file.** The window's package contains Python, Math Factory and MathHarness, so only Git has to be there. Ubuntu and Debian get a `.deb`, which also adds Git and the sandbox programs and starts on Ubuntu 24.04. A first page says what is missing, what is optional, and offers a button for each: the sandbox, a model, `mh` for the terminal. Without the sandbox everything works; the Partner then asks before each program. The packages are about 35 MB larger. [ADR 0027](docs/adr/0027-one-file-installation.md).
- **Doctor says more.** A Git older than 2.38 is named where *Keep* needs a newer one, in `mathfactory doctor`, in Settings and on the first page. The line for pi names the folder of pi.math, which `pi install` takes for pi in a terminal of your own.
- **A citation file,** `CITATION.cff`.
- **Documentation** for people who only have the program, from the installation, with the requirements and the steps for each system, to a first signed proof, and a website made from it (not online yet).

### Fixed

- A project fresh from `mh init` no longer asks to accept a problem that is still the blank template, and says *State the goal in blueprint/main.md* until that statement exists.
- The Partner opens on a project without statements, and says where to choose a model.
- When the Partner refuses a folder without a commit, or inside another repository, the message says what to do.
- Before an agent's review, the page says that the agent can read every file of the project. It had said that it reads only the review packet.
- In the Graph, a click right after the menu moved selects the statement under the pointer. It could be taken for a click beside every statement.
- `mathfactory doctor` no longer calls elan missing when only Lean proofs need it.
- In the Workbench, the lines between the stages end at their circles and no longer run through them. In Files, *What is this?* no longer covers the file's details.

### Security

- Reading a project no longer starts programs that its own `.git/config` names: content filters, signature programs and the upload program of a partial clone. A project received as an archive could use them to run code when it was opened.
- When a project's `mh.toml` replaces the program of an agent review, the page says which one will run.
- The generated API pages (`/docs`, `/openapi.json`) are gone, and the development server answers only to this computer's own names.
- Electron 45.8.2.

### Changed

- **One product.** The product's commands are `mathfactory open` and `mathfactory doctor`. The development launcher of 0.1 and what it started are no longer part of Math Factory: local workers and delegation on two examples, the registry of captures with its review desk, the frozen page, and the pages *Attempts*, *Computations and checks* and *Review desk*. An address of one of these pages opens the matching stage of the Workbench. `mathfactory dev` serves named projects read-only, as before, without `--jobs`. The program ships no notes on journals and no mode for one research project. [ADR 0029](docs/adr/0029-laboratory-in-its-own-repository.md)
- **Every server serves the same page.** On a server without settings, Settings says so instead of being hidden.
- **Your notes** has no row of filters any more; *Attempts* and *Knowledge* listed only what a local worker made. The research process of a note ends with the recorded checks: the step *Decision*, which had nothing to press, is gone, and two sentences no longer speak of jobs and review requests.
- **The research graph's rule table is `mf/graph-rules/2`:** the edge types `replayed_by` and `attempted_by` and the authority `verifier` are gone. The graph of a project is the same as before.
- **The Graph has no lens "Discovery lineage".** It drew arrows for discovery lineage and for proposed edges, and nothing in the program made either, so it showed nothing. The legend's sentence on it is gone too. A browser that remembers the lens opens the Graph under *Proved*.
- **The Partner's context** no longer explains workers and assignments when a question is about the workflow; a turn records `context_version` 2.
- **A project named `erdos` or `five`** opened with the Partner used to be called `erdos-2` or `five-2`, because the two names were kept for the examples. It now has its own name. Conversations, notes and decisions kept under the numbered name stay in the store and are no longer listed.
- The Python package no longer has the extra `review`.
- The server with the Partner no longer answers at `/chat/project`. No page, no window and no pi.math called it.
- Licensed under Apache-2.0.

## 0.1.0a0 — 17 December 2026

First recorded state, private: the reader, the graph cockpit, the Files area, the Research Partner on any Git repository, and the window from a source checkout.
