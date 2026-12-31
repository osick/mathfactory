# Math Factory

A desktop workbench for mathematical research: see where a problem stands, from the question to the publication, and on what each result rests.

[Install](docs/guide/install.md) · [Your first project](docs/guide/first-project.md) · [All pages](docs/guide/README.md) · [Questions and troubles](docs/guide/troubleshooting.md)

![The Workbench with the Erdős–Straus example: seven stages from Problem to Publication, the results of the project, and one statement in detail](docs/guide/images/workbench.png)

You work on a problem, alone or with a few co-authors, perhaps with Lean, perhaps with Codex or Claude Code. After some weeks there are many statements, and the question is: which of them are really proved, who checked that, and what is still in the way?

[MathHarness](https://github.com/osick/mathharness) keeps such a project as plain files in Git and decides how far each statement is checked. Math Factory shows it and helps you go on:

- **Workbench:** seven stages, each with at most one next step: Problem, Goal, Experiment, Results, Certificates, Reviews, Publication.
- **Graph:** how the statements rest on each other, and what keeps the goal open.
- **Files and History:** every file, every check, and what happened when.
- **Partner:** talk about the project with a model you choose, open or commercial. The answers are drafts and never count as evidence. It can also write statements, proofs and computations in a copy of the project; you keep or discard them.

Everything runs on your computer, without an account. Nothing is ranked or guessed, and no model decides what is true. Your project changes only when you press Run on an action that first shows you exactly what it does. Committing stays yours.

**This is an early version**, for one researcher or a small group. Expect changes, and keep your project in Git.

## Install

Download the package for your system from the [release page](https://github.com/osick/mathfactory/releases) and open it: the `.deb` on Ubuntu and Debian, the AppImage on other Linux systems, the dmg on macOS. It contains everything but Git. Then start Math Factory from your applications.

[Install](docs/guide/install.md) says what the computer needs and gives each step, also for WSL2, in a browser, and without the sandbox. The window runs on Linux; nobody has tried the macOS package on a Mac of their own yet; on WSL2 use the browser.

## Open a project

```bash
mathfactory open path/to/project            # in the window
mathfactory open --browser path/to/project  # in a browser
```

No project yet? [Your first project](docs/guide/first-project.md) starts with an example and then proves something small, in about fifteen minutes.

## Take part

Reports from real work are the most useful: [Contributing](CONTRIBUTING.md). Security problems please [privately](SECURITY.md).

For developers: [how to run and test it](docs/dev/README.md), the [rules](AGENTS.md), the [decisions](docs/adr/README.md), and [what changed](CHANGELOG.md).

Licensed under [Apache-2.0](LICENSE).
