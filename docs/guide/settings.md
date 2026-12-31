# Settings and Help

[All pages](README.md) · Before: [The window](desktop.md) · Next: [Reviews, publications and co-authors](shared-records.md)

**Settings** and **Help** are at the end of the menu. In the window, File → Settings… (Ctrl+, or ⌘,) and F1 open them too.

![The Settings: sign-ins and the model of the Partner](images/settings.png)

## The Partner and its model

The [Partner](partner.md) is pi, an agent program for any model. It answers your questions, works in a copy of your project, and reviews. This part says with which model.

- **Sign in to a provider** starts pi's own sign-in. Choose the provider, then **With an account** or **With an API key**, as far as the provider offers it. For an account, a page of the provider opens in your browser.
- **The Partner uses** names the model. There is no default: until you choose one and **Save**, the Partner neither answers nor works.
- **Show the models** asks pi which models your sign-ins reach. No model receives anything.
- **Send a test message** sends one short fixed sentence to the saved model and shows the answer. No content of your project is sent. It may cost money, so the page asks first.

pi keeps your sign-ins and keys in its own file, usually `~/.pi/agent/auth.json`, the same one that pi in a terminal uses. A key you enter goes through Math Factory to pi, and Math Factory stores none.

Under **More**:

- **Time for one order** is how long one order may take, from 1 to 60 minutes. The time you need for an answer does not count.
- **Another pi** or **Command** stays empty for the pi in the window, or for the one found on your `PATH`. Another one is given by its absolute path; the program must be called `pi`.
- **Check** asks pi for its version. It costs nothing and sends nothing.

If the page says that the Partner is off, switch it on with File → Research Partner in the window, or start with `--partner`.

### A Claude plan

With an API key, Claude models work like any others and are paid per use. To use them through a Claude plan, pi needs an extension by another author, `pi-claude-bridge`. It starts your own Claude Code for each request. Math Factory does not bring it along, because [Anthropic's terms](https://code.claude.com/docs/en/legal-and-compliance) do not let other programs offer the sign-in of a Claude plan. You set it up once:

1. Install [Claude Code](https://code.claude.com/docs) and sign in there.
2. Install [Node.js](https://nodejs.org) 22.19 or later and pi: `npm install -g @earendil-works/pi-coding-agent@1.11.0 @anthropic-ai/sandbox-runtime@0.0.84`.
3. Run `pi install npm:pi-claude-bridge`.
4. In Settings, tick **Offer the Claude models of my own Claude plan**, then **Show the models**. The names begin with `claude-bridge`.

The use counts against your plan. A cost shown for it is calculated, not billed. For these models Math Factory leaves out `ANTHROPIC_API_KEY` and two related variables of your shell, because Claude Code would otherwise use that key and not your plan. Whether your use fits Anthropic's terms is yours to judge.

## Editor

The editor that **Open in editor**, in the window, starts:

| Choice | Starts |
| --- | --- |
| VS Code if installed (default) | `code -g FILE`, or shows the file in its folder |
| VS Code, VSCodium | `code -g FILE`, `codium -g FILE` |
| Zed, Sublime Text | `zed FILE`, `subl FILE` |
| Show the file in its folder | the system's file manager |

An editor that is not installed is marked "(not found)"; choosing it shows the file in its folder.

## Appearance and data folder

- **Light or dark** is the same choice as at the bottom of the menu.
- **Data folder** shows where your conversations, notes and these settings are kept. See [Privacy and safety](privacy.md#where-your-data-is).

## Installation

The same report as `mathfactory doctor`, for the project shown: what is installed, what is missing, and how to get it. **Check again** runs it again. Below it stands what you can still set up, with a button or a link for each: the sandbox, a model, Lean, and `mh` for the terminal. The [first page](install.md#the-first-start) shows the same list once.

## Help

Help explains the seven stages and each place in the menu in a sentence, lists the keyboard shortcuts, and links to these pages. Each place also has **What is this?** at its top.

**About** shows the versions. Give them when you report a problem.
