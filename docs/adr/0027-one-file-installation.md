# ADR 0027 — Install by one file

Status: **accepted** on 25 December 2026: the owner approved the design, which is kept privately. Built the same day. It replaces "the Python part stays installed with `uv tool install`" of [ADR 0015](0015-production-model.md) for people who use the window.

## Context

Installing took about five steps in a terminal: the system's packages, uv, two commands, the window with its FUSE library, and on Ubuntu 24.04 an exception for the sandbox. The owner asked for less, for a way without the sandbox, and for a page that names every requirement.

## Decision

1. **The window's package contains Python, Math Factory and MathHarness** (`desktop/bring-python.js`), beside pi and its sandbox library. Python is the build of [python-build-standalone](https://github.com/astral-sh/python-build-standalone) that uv installs too. Its version and digests, and those of MathHarness, are in `desktop/python.json`; the libraries come from `uv.lock`, each by its digest.
2. **The window uses its own two commands first.** They are the pair that was tested together. `mathfactory open` in a terminal still hands over the `mh` it was started with.
3. **Only the two commands are on the PATH**, never the Python in the package. A project's computations use the person's own `python3` with the person's own packages.
4. **An AppImage copies them once** into the data folder (`runtime/`), because it is another folder at every start. The version before is kept, older ones are removed. The `.deb` and the macOS application run them where they are.
5. **A `.deb` for Ubuntu and Debian**, beside the AppImage. The system adds Git, and the three sandbox programs as recommended packages, so that it can be installed without them. It carries the exception Ubuntu needs for the window itself.
6. **A first page, shown until it was read,** names what is missing, each with one button or a link, and says what is needed and what is optional. Settings → Installation shows the same list.
7. **The sandbox has a button** on Linux. The window makes the lines from what is missing, shows them, and gives them to `pkexec`, which asks for the administrator's password. The page cannot pass on lines of its own. Without the password nothing changes, and *Go on without it* stands beside it. Ubuntu's exception for the sandbox is made only here, and never by installing the package.
8. **`mh` and `mathfactory` for the terminal on request,** as links in `~/.local/bin`. A command that is there already is left alone.

## Ways considered

| Way | Why not |
| --- | --- |
| The window downloads the pieces at its first start | It needs the network and fails behind a company's proxy |
| Flatpak or Snap | They have a sandbox of their own, in which ours probably cannot start |
| A container | The person has to install Docker first |
| The exception for the sandbox made by the `.deb` | It loosens a rule of the system for every program, so the person decides it |

## What was tried

| | |
| --- | --- |
| On the development computer, with Ubuntu 24.04 and without Ubuntu's restriction | Both packages, started by a new user without uv, `mh` or pi (`desktop/test/installed.sh`) |
| On GitHub | The same with the restriction on: the window from the `.deb` starts, the sandbox does not hold before the button's lines and holds after them. On GitHub's Mac: the commands in the package run. |
| The window on a virtual display | The first page, `mh` for the terminal, the page gone once it was read |
| Not tried | The password question itself on a real desktop. A person's Mac. Fedora, Arch and openSUSE, whose package names are in the button's lines. |

## Limits

- **Git and Lean are not in the package.** Lean is 3 GB for each version, and each project names its own.
- **A newer MathHarness comes with a newer Math Factory.** Who wants another one starts `mathfactory open --mh /path/to/mh`.
- **Packages stay unsigned**, so macOS asks once.
- **The AppImage's window does not start on Ubuntu 24.04** as it did not before; the `.deb` is for that.
- **Removing the `.deb`** leaves the sandbox's exception and the links in `~/.local/bin`. [The guide](../guide/install.md#update-and-remove) says how to remove them.
