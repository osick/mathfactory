# ADR 0026 — A sandbox around what the agent runs

Status: **accepted** on 25 December 2026: the owner approved the design, which is kept privately. Built the same day. It replaces the points "no sandbox, no Lean" of [ADR 0022](0022-partner-works.md) and "Python in a review is not locked in" of [ADR 0025](0025-pi-everywhere.md).

## Context

The Partner writes programs and runs them. Until now such a program could do what the account can: read a key, change the project past Keep, or sign in the person's place. The person was asked before each program, but a question about `python3 code/odd.py` does not say what is in it. The owner asked whether Anthropic's sandbox could be used.

## Decision

1. **Every command of the agent runs through [sandbox-runtime](https://github.com/anthropic-experimental/sandbox-runtime)** by Anthropic (Apache-2.0), exactly version 0.0.84. It uses the system's own means: bubblewrap on Linux, Seatbelt on macOS. It is part of pi.math (`pi-math/lib/fence.js`), so it holds in the window, in a browser and in pi's terminal.
2. **Inside, a command** reads the project, the installed programs and the system; writes in the project and in a scratch folder; reaches no network; and gets a short list of variables, no key among them. Home folders, temporary folders and mounted disks are hidden. `checks/`, `mh.toml`, `PROBLEM.md`, Git's settings and hooks, and the folders that steer an agent cannot be written.
3. **It is tried before it is trusted.** At the first order the package tries to read a hidden file, to write outside and into `checks/`, and to reach a port of this computer. Only if all of that fails is the sandbox used.
4. **Without it, nothing gets easier.** Where it is missing or does not hold, the questions stay as they were, the page says why, and a reviewer does not compute.
5. **With it, fewer questions.** Asked is what has to leave it: a commit, a search in a catalogue, a file outside the project.
6. **pi itself stays outside.** It must reach the model's provider. Its own reading and writing of files is checked by pi.math, which now follows a link to where it leads before it decides.
7. **Machine checks of the agent are its own.** `mh verify` runs inside, as the only command that may write `checks/` besides the other plain `mh` commands. The proposal says how many checks ran and leaves their records out. A check that counts is started by the mathematician.
8. **Lean works in the copy.** The packages the project has built, Mathlib among them, are linked in and can be read and not written. The link is made from the person's own folder and never from what a commit says.
9. **A reviewer writes nothing** in its copy, only in the scratch folder.
10. **The window brings the library along,** without its part for Windows. bubblewrap, socat and ripgrep come from the Linux system.

## Ways considered

| Way | Why not |
| --- | --- |
| A container (Docker, Podman) | A large installation, and Lean, Python and `mh` would have to be installed in it a second time |
| Our own rules for bubblewrap and Seatbelt | Two sets of rules to keep right; the library is tested by many more people |
| The sandbox around pi as a whole | pi needs its sign-ins and the network, so a program in it would have both |
| Asking before each program, as before | The person cannot see from the command what the program does |

## What was tried

| | |
| --- | --- |
| Tests with the real sandbox (`pi-math/test/fence.test.js`), on Linux on the development computer and on GitHub, on macOS on GitHub | A hidden file, a key in a variable, the network, `checks/`, `mh.toml`, `PROBLEM.md`, Git's settings and the agent's settings are out of reach. Python and `mh` run. A link out of the project is not followed by pi's own tools. Ending pi ends the running program, on macOS through a small loop beside it. A sandbox that does not hold is not used. |
| Guards broken on purpose | Each was taken out once, and a test failed. One is doubled: a Lean folder outside the project is refused by a second check as well. |
| Lean itself, by hand, as an ordinary user | An order that writes a Lean proof using a built package, builds it and runs `mh verify`. The same with Mathlib was tried before the design. |
| MathHarness as `uv tool install` puts it, by hand | It runs. A first version failed on the development computer, because its links lie in the home folder. A test now has that layout. |
| What GitHub's Mac found | A folder that is a link kept `mh` from running; a program went on when pi was killed; and because `/var` has a second name there, the folder around the home folder was readable. All three are fixed and tested. |
| In a browser and in the window, with a scripted model | The texts, an order that computes unasked, the proposal, a review. |
| WSL2, 31 December 2026 | On GitHub's Windows, as `root` in Ubuntu 24.04, `mathfactory doctor` found that the sandbox holds. |
| Not tried | The macOS package by hand. WSL2 on a person's own computer. |

## Limits

- **A research preview.** Anthropic calls the library that, and its settings may change. The version is fixed, and another one is not used.
- **Not a wall against everything.** A hole in the kernel or in the library is a way out. For work you do not trust at all, use a separate computer or a virtual machine.
- **What a program reads can still leave,** through the model: what it prints goes to the provider. Keys and other files are hidden for that reason; the project is not.
- **No limit on memory or processor.** The time limit of an order ends it.
- **Some systems forbid it.** Ubuntu 24.04 and later restrict what bubblewrap needs, until an administrator makes an exception. The kernel switch that sandbox-runtime's own page names was not enough on GitHub's Ubuntu 26.04, whose rule for bubblewrap has to be replaced as well ([how](../guide/install-details.md#the-sandbox)).
- **Your own machine checks run outside.** *Run all machine checks* in the Workbench runs the project's code with the rights of the account, as before.
- **`!` in pi's terminal** runs a command of the person, outside.
- **Its fixed list of places.** A program that a person installed in an unusual folder below home may not be found inside. It then fails with a message and is not let out.
- **One part of it, `zod`, had a published weakness** in versions the library allows; it reads only the settings that pi.math itself writes.
