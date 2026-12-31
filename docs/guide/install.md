# Install

[All pages](README.md) · Next: [Your first project](first-project.md) · [Details and special cases](install-details.md)

In a terminal, on Ubuntu, Debian, other Linux systems and macOS:

```bash
curl -fsSL https://github.com/osick/mathfactory/releases/latest/download/install.sh | sh
```

Then start **Math Factory** from your applications. There is no account and no server to sign up for.

The line picks the package for your computer, checks it and installs it. It says first what it will do. On Ubuntu and Debian your system then asks for your password, for `apt`. If the terminal does not know `curl`, as on a fresh Ubuntu, write `wget -qO-` in place of `curl -fsSL`.

**The same line updates** Math Factory. Your projects and conversations stay.

## Windows

Math Factory runs in WSL2, the Linux inside Windows. If you do not have it yet, open PowerShell as administrator, run this, and restart:

```powershell
wsl --install
```

Then open **Ubuntu** from the start menu, run the line above there, and start Math Factory:

```bash
mathfactory open
```

It prints a link. Open it in your browser on Windows.

## The first start

The first page says what is there, what is missing and what is optional, with one button or link for each. The Partner needs a model, for example. Statements, proofs, the graph and your own checks need nothing more.

![The first page: Ready to work, with what is optional, such as the sandbox, a model and Lean](images/first-page.png)

**Go on** closes it for good. The same list stays under **Settings → Installation**.

## Rather download it yourself?

Everything is on the [release page](https://github.com/osick/mathfactory/releases/latest), the script too, if you want to read it first.

| System | File | Then |
| --- | --- | --- |
| Ubuntu, Debian | `…-amd64.deb` | Open it with the software centre. |
| Other Linux, x86-64 | `…-x86_64.AppImage` | [Make it executable](install-details.md#other-linux) and start it. |
| Mac with Apple silicon | `…-arm64.dmg` | Drag Math Factory into Applications and [allow it once](install-details.md#macos). |
| Mac with Intel | `…-x64.dmg` | The same. |

**The packages are not signed.** On a Mac this means: installed by the line above, Math Factory starts without Apple's check of new programs, because macOS checks only what a browser, a mail or AirDrop brought. The line compares each file with the checksum of the release.

## Remove

Ubuntu, Debian and Windows: `sudo apt remove mathfactory`. Other systems: delete Math Factory from the folder Applications. [What may remain](install-details.md#remove).
