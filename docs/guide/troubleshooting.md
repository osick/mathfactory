# When something does not work

[All pages](README.md) · Before: [Privacy and safety](privacy.md)

First run `mathfactory doctor`, or open **Settings → Installation**. It names what is missing and how to get it.

## Starting

| You see | Do this |
| --- | --- |
| `mathfactory: command not found` | With the window: **Settings → Installation → Make it available**. Installed with uv: run `uv tool update-shell`. Then open a new terminal. |
| *MathHarness (mh) was not found* | `uv tool install mathharness`. If it is elsewhere, `--mh /path/to/mh`. |
| The install line says *could not be downloaded* | It needs a network and GitHub. Behind a company's proxy, set `https_proxy` first, or [download the file yourself](install.md#rather-download-it-yourself). |
| *The Math Factory window is not installed* | [Install it](install.md), or use `mathfactory open --browser`. |
| The AppImage does nothing | On Ubuntu and Debian use the `.deb` instead: [Install](install.md). Elsewhere start it in a terminal to see why. *FUSE* in the message: put `--appimage-extract-and-run` behind its name, or install FUSE 2. |
| *The administrator's password was not given* | Setting up the sandbox was stopped at the password. Nothing was changed. Try again, or go on [without it](install-details.md#if-you-cannot-install-it). |
| `mh` is not found in the terminal | **Settings → Installation → Make it available**, then open a new terminal. |
| macOS says the application is damaged or from an unidentified developer | It is not signed yet. [Allow it once](install-details.md#macos). |
| *Math Factory did not start*, in the window | The page shows the doctor's report. Install what is missing, then **Try again**. |
| *Port 8765 is in use* | You asked for that port. Leave `--port` out and a free one is taken. |
| *Open the current private launch link* | The page was opened without the secret part, or Math Factory was restarted. Use the link it printed last. |

## Opening a project

| You see | Do this |
| --- | --- |
| *Not a MathHarness project (no mh.toml)* | Choose the folder that holds `mh.toml`. To make one: **Projects → New project…**. |
| *The Partner needs a Git repository with at least one commit* | Made with `mh init` in a terminal, it has none yet. In its folder: `git add -A`, then `git commit -m "Start"`. **New project…** makes one for you. Or switch the Partner off: File → Research Partner. |
| *The Partner needs the project's own Git repository, not the one around it* | The project is a folder inside another repository. Copy it out, then `git init` and commit. Or switch the Partner off. |
| *Another Math Factory Partner has this project open* | Close the other window or stop the other `mathfactory open --partner`. |
| *MathHarness cannot read …*, *Snapshot unavailable* | Run `mh status` in the project folder: it says what is wrong, often a typing error in `mh.toml` or at the top of a statement. |
| *… exists already. A new project gets a new folder* | Choose another name, and [bring your files in](first-project.md#bring-in-earlier-work) afterwards. |
| *… is a Git repository, and a project needs one of its own* | Choose a place outside that repository. |
| *Git could not sign* when you commit | Your key is locked or not found. Unlock it in your system's key agent (`ssh-add`), then commit again. Nothing was changed. |
| *Git asks who you are* at the first commit | `git config --global user.name` and `user.email`, as Git says. What you enter is visible to everyone who gets the repository. |

## Working

| You see | Do this |
| --- | --- |
| A file you changed still looks old | **↻** at the bottom of the menu. |
| A signature or a check no longer counts | The statement, or one it uses, changed after it. That is intended: read the new text and sign again. |
| *PROBLEM.md has no question yet* | It holds only the headings. Write the question under them. |
| A machine check fails at once | See *Lean toolchain* and *Mathlib cache* in `mathfactory doctor path/to/project`. |
| The Partner asks before every program, and says *There is no sandbox on this computer* | The reason stands behind it. Usually `bubblewrap`, `socat` or `ripgrep` is missing, or Ubuntu keeps bubblewrap from working: [what to do](install-details.md#the-sandbox). `mathfactory doctor` tests it again. |
| The Partner cannot build Lean | Build the project's Lean part yourself once (`lake exe cache get`, then `lake build` in its folder) and start a new conversation. |
| A review or publication stands under *Not counting yet* | Commit it signed: [how](shared-records.md#set-up-signing-once). After a squash merge the signature is gone; merge with a merge commit. |

## The Partner

| You see | Do this |
| --- | --- |
| *No model is chosen yet* | Settings → **Sign in to a provider**, choose a model, **Save**. |
| *pi was not found* | Install [the package](install.md), which brings it along, or [pi itself](install-details.md#pi-without-the-package). |
| *pi does not offer the model … now* | The sign-in has ended or the provider dropped the model. Sign in again in Settings, or choose another model. |
| *… did not answer* | The reason stands behind it, as pi reports it: not signed in, no credit. Settings → **Send a test message** tries again. |
| *Offer the Claude models of my own Claude plan* cannot be ticked | The extension is not installed: [the steps](settings.md#a-claude-plan). |
| *This cannot be kept as it is* | The proposal contains something only you may do, or something that cannot be brought over; the reasons are listed. Tell the Partner to take it back, or discard. |
| *Not kept*, and names of files | You have uncommitted changes there, or the project moved on and the two do not fit. Commit your changes, or discard and give the order again. |
| It stopped after 10 minutes | Tell it to go on, or give it more time in Settings. |
| No Partner in the menu | File → Research Partner in the window; `--partner` in a browser. |

## Frequent questions

**Does Math Factory prove things?** No. You and your agents do, and a person or Lean checks. Math Factory shows what is checked and by whom.

**Do I need Lean?** No. Without it, statements count once they are reviewed or signed. With it, they can also be certified.

**Do I need an AI model?** No. Everything except the Partner and an agent's review works without one.

**What does it cost?** Math Factory is free and open source (Apache-2.0). The models cost what their providers charge.

**Can I use it with an existing Lean blueprint?** MathHarness can read the `content.tex` of a leanblueprint project into statements: `mh import-blueprint --help`.

**Can we work on one project together?** Yes, through Git, as with any repository. Notes and conversations stay private to each of you; [reviews and publications](shared-records.md) are shared.

**Is it finished?** No. It is an early version for one researcher or a small group. Keep your project in Git, and expect changes.

## Tell us

Open an [issue](https://github.com/osick/mathfactory/issues) with what you did, what you expected and what happened, and the versions from **Help → About** or the output of `mathfactory doctor`. Leave out unpublished mathematics, and the folder names in the report if they say too much. Never include the private link.
