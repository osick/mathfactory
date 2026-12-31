# Privacy and safety

[All pages](README.md) · Before: [Reviews, publications and co-authors](shared-records.md) · Next: [When something does not work](troubleshooting.md)

Math Factory runs on your computer, as you. There is no account, no telemetry and no update check.

## What leaves the computer

Only what you send, and only to a provider you chose:

| You do | What goes out |
| --- | --- |
| press **Send** in the [Partner](partner.md) | your question and what the line under the box names; **See or change** shows the exact text beforehand |
| **Send** under [Let it work](partner.md#let-it-work) | your order and every file of the project's copy the model reads while it works: count the whole project as visible to the provider. Search words go to arXiv, zbMATH Open or the OEIS only after you said yes |
| **Ask an agent to review** | the statement, its proof and what it uses, and any other file the agent chooses to read, except the journal and the notes: count the project as visible to the provider |
| **Send a test message** in Settings | one fixed sentence |

Each goes through pi to the provider of the model you chose, with your sign-in there. Pressing **Sign in** contacts that provider too. A Lean build may download libraries, as it does without Math Factory.

## Where your data is

| | Folder |
| --- | --- |
| Linux, WSL2 | `~/.local/share/mathfactory` |
| macOS | `~/Library/Application Support/mathfactory` |

It holds the list of projects you opened, your settings (the name of your model, no key), and for each project your conversations, notes and decisions, and the copies the Partner works in until you discard them. Only your user can read it. It is not encrypted. Include it in your backup. `MF_DATA=/another/folder` puts it elsewhere.

Everything else is in the project's own folder, in plain files.

## What is written into your project

Nothing while you look. When you press **Run**, MathHarness writes what the dialog names: an entry in `journal/`, a check in `checks/`, a new statement in `blueprint/`. When you press **Write the record**, Math Factory writes one file in `.mathfactory/records/`. When you press **Keep** on a proposal of the Partner, Math Factory makes one commit with what was shown. When you press **Commit**, it makes one commit with the files you ticked, in the name shown, signed if your Git is set to sign. When you make a new project or bring in a file, the dialog names what is written. It makes no other commit, holds no key, and never pushes.

## Projects from other people

Looking at a project runs none of its code. These do:

- **Machine checks** build the project's Lean files and run its computations. Such a program can do anything you can do on your computer.
  There is no sandbox around them. Run them only in a project whose author you trust.
- **An agent's review** and **the Partner at work** run programs that the model writes. These run in a [sandbox](partner.md#the-sandbox): they reach no network and none of your other files. Where your computer has no sandbox, the Partner asks before each program, and a reviewer runs none. What the model reads in the project can still mislead it, so read what it proposes.

## The private link

With `--browser` or `--no-browser`, Math Factory prints a link with a secret part. Whoever has it and can use your computer's network address `127.0.0.1` can read the open projects and press Run. Do not pass it on. Each start makes a new one. Other computers cannot reach it.

## A weakness you found

Please tell us privately and not in a public issue: the repository's [security page](https://github.com/osick/mathfactory/security) says how.
