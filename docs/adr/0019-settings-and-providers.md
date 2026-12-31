# ADR 0019 — Settings in the page, and which providers they may name

Status: proposed on 17 December 2026 with roadmap round R2a, which the owner started the same day, and implemented with it. It builds on [ADR 0012](0012-private-process.md) (providers and consent) and [ADR 0015](0015-production-model.md) (the installed application).

*Since 24 December 2026 the providers of this record are replaced by [ADR 0025](0025-pi-everywhere.md): Settings names pi and one model. The rules for a command (an absolute path, the program's own name), for secrets and for the editor stay.*

## Context

Until now a provider other than the local model was switched on in the terminal: `mathfactory open --partner --browser --providers` offered the installed Codex and Claude CLIs, and the development launchers took absolute paths from `MF_CODEX_CLI`, `MF_CLAUDE_CLI` and the `_ACP` variables. In the window there is no terminal. A researcher should be able to choose a provider, see whether it works, and check the installation from the page (roadmap R2a).

A setting that names a program to run is a way to run a program. The page holds the owner capability, so a page that could name any program would turn that capability into running anything as the user. ADR 0012 kept that out: only operator-selected absolute paths are eligible.

## Decision

1. **One settings file per user**, `settings.json` in the data folder, readable only by the user. It holds:
   - for Codex and for Claude: whether the Partner offers it, an optional command, and an optional model;
   - the editor for "Open in editor".

   Appearance stays in the page (local storage). Whether the Partner is on stays a start option: `--partner`, or File → Research Partner in the window. The data folder is shown, not moved: `MF_DATA` moves it.
2. **No secret is stored.** Each provider keeps its own login. Math Factory does not read or ask for an API key, and it passes on only the variables ADR 0012 lists.
3. **What the page may name is narrow.**
   - A provider's command is found on the PATH under its own name, or it is an absolute path to an executable file **named `codex` or `claude`**, as the provider is.
   - A model is a plain name (letters, digits, `.`, `_`, `:`, `/`, `-`; not starting with `-`), passed as one argument after `--model` (Claude) or `-m` (Codex).
   - The editor is one of a fixed list: VS Code, VSCodium, Zed or Sublime Text, each with its own fixed arguments, or showing the file in its folder.

   Any other program, arguments or ACP bridge stay with the operator: the environment variables of the development launchers, which take precedence over the settings.
4. **Checking costs nothing unless asked.**
   - "Check" runs the provider's command with `--version`.
   - "Send a test message" sends one fixed short message through the same restricted invocation as the Partner. It may cost money, so the page says so and asks first.
   - When a provider fails, the page shows the last lines it printed, such as an unknown model or a missing login. Until now ADR 0012's client dropped its error output, and a failure said only "Provider failed". The error output goes to an unnamed temporary file, not into the provider's empty working folder, and nothing of it is stored.

   Neither touches a project.
5. **Sending stays as ADR 0013 decided:** Send is the one action, and Context shows beforehand what an external message contains. The signed task covers the exact command, including the model, so a change in Settings after a preview invalidates that preview. The turn's identity records the model.
6. **The installation check in the page** is `mathfactory doctor` for the project shown, as data. **About** names the versions of Math Factory, MathHarness and Python.
7. `mathfactory open --providers` is removed; Settings replaces it. The development launchers kept their `--providers` *(until 24 December 2026; [ADR 0025](0025-pi-everywhere.md) removed it)*.

## Consequences

- A researcher sets up Codex or Claude in the window without a terminal, and sees whether it is installed and answers.
- Someone holding the private link can switch a provider on, pick another file named `codex` or `claude`, choose a model and send the fixed test message. They could do as much with the Partner before. They cannot name another program.
- A changed setting applies to the next message without a restart.
- Login state is not shown before a test message: the CLIs report it in different ways, and parsing them would tie Math Factory to their versions.
