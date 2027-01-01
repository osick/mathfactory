# Install: details and special cases

[All pages](README.md) · Before: [Reviews, publications and co-authors](shared-records.md) · Next: [Privacy and safety](privacy.md)

Most people need only the one line on the page [Install](install.md). Here is what the computer needs, what the line does on each system, and what to do where it does not fit.

On this page: [what you need](#what-you-need) · [what the line does](#what-the-line-does) · [by hand](#ubuntu-and-debian) · [the sandbox](#the-sandbox) · [Lean](#lean) · [without the package](#without-the-package) · [check](#check-what-is-there) · [what was tried](#what-was-tried) · [remove](#remove)

## What you need

### The computer

| | |
| --- | --- |
| **System** | Linux on x86-64, macOS 13 or later, or Windows 10 (version 2004) or 11 with WSL2. On Linux with an ARM processor there is no package; use [the browser](#without-the-package). |
| **Disk** | About 400 MB. The AppImage is one file of 170 MB and unpacks another 100 MB at its first start. |
| **Memory** | About 400 MB for Math Factory and its window together. |
| **With Lean and Mathlib** | About 3 GB of disk for each version of Lean and 7 GB for each project. Lean's users advise 16 GB of memory. |
| **Graphics card** | None. The models run at their provider. |
| **Network** | To download, for the Partner, and for Lean's libraries. Everything else works offline. |

The disk and memory figures were measured on Linux in December 2026.

### The programs

| Program | For what | Without it |
| --- | --- | --- |
| [Git](https://git-scm.com) 2.26 or later | everything; 2.38 for the Partner at work (Ubuntu 22.04 has 2.34) | nothing works |
| Python, Math Factory, [MathHarness](https://github.com/osick/mathharness), the agent program [pi](https://pi.dev) | everything | they are in the window's package |
| A model: an account or a key with a provider | the [Partner](partner.md), and reviews by an agent | everything else works |
| `bubblewrap`, `socat`, `ripgrep`, on Linux and WSL2 only | the [sandbox](#the-sandbox) around the Partner's programs | the Partner asks before each program, and an agent's review reads but does not compute |
| Your own Python 3 as `python3` | computations, yours and the Partner's | statements and proofs still work |
| [Lean](#lean) | proofs that a machine checks | statements count once they are reviewed or signed |

Only Git is required besides the package. Everything else can be added later.

## What the line does

| System | |
| --- | --- |
| Ubuntu, Debian and their relatives | Installs the `.deb` through `apt`, with Git and the programs of the [sandbox](#the-sandbox). |
| Ubuntu under Windows (WSL2) | The same, and puts `mathfactory` and `mh` into `~/.local/bin`. |
| Other Linux | Puts the AppImage into `~/Applications` and an entry into your menu. No password. An earlier AppImage that the line put there is removed. |
| macOS | Puts Math Factory into Applications, or into the folder Applications in your home folder if you may not write to the first. If Apple's command line tools are missing, which bring Git, macOS offers them. |

It compares the file with the SHA-256 that belongs to the release. That finds a damaged download. It does not protect you from somebody who can change the release itself; only signed packages would. It uses the administrator's rights for `apt` only, touches no project, and sends nothing but the requests for the files. The `.deb` brings the exception that Ubuntu needs for the window itself, and takes it away when you remove it. The one for the [Partner's sandbox](#ubuntu-2404-and-later) stays your decision. A `mathfactory` or `mh` that you have from elsewhere stays.

If you have the files of a release in a folder already, for example a release you want to look at first (`apt` may still need the network for programs that are missing):

```bash
sh install.sh --from /the/folder
```

## Ubuntu and Debian

Download `MathFactory-…-amd64.deb` from the [release page](https://github.com/osick/mathfactory/releases/latest). In the folder it is in:

```bash
sudo apt install ./MathFactory-*-amd64.deb
```

To leave the sandbox programs out, add `--no-install-recommends`. On Ubuntu 24.04 and later the sandbox needs [one more step](#ubuntu-2404-and-later), which the first page offers.

## Other Linux

Install Git with your system's packages. Download `MathFactory-…-x86_64.AppImage`, keep it in `~/Applications` and make it executable:

```bash
mkdir -p ~/Applications
mv MathFactory-*-x86_64.AppImage ~/Applications/
chmod +x ~/Applications/MathFactory-*-x86_64.AppImage
```

It needs FUSE 2, the library `libfuse.so.2`. If your system does not have it, start it with `--appimage-extract-and-run` behind its name. The menu entry that the line makes does this by itself.

The pages of the window run in the sandbox that Chromium has of its own. Where a system does not allow that sandbox, the AppImage starts without it.

## macOS

Git comes with Apple's command line tools, and Python with it: `xcode-select --install`.

Download the dmg (`arm64` for Apple silicon, `x64` for Intel), open it and drag Math Factory into Applications. The package is not signed, so macOS refuses the first start of a program that a browser downloaded. Allow it once:

```bash
xattr -dr com.apple.quarantine "/Applications/Math Factory.app"
```

The sandbox is part of macOS; there is nothing to install for it.

## Windows

[Microsoft's page](https://learn.microsoft.com/windows/wsl/install) helps when `wsl --install` goes wrong. Keep your projects in the Linux home folder, not under `/mnt/c`. `mathfactory open` serves Math Factory with the Partner for your browser on Windows, and `mathfactory open --browser` without the Partner. On a Windows that shows Linux windows, such as Windows 11, `mathfactory-window -- "$PWD"` opens the project of this folder in the window instead. It can be slow there; the browser is the better way.

## The window

It brings its own Math Factory and MathHarness and uses them first, also if you have installed others. To use another MathHarness, start `mathfactory open --mh /path/to/mh`. What the window offers is [on its own page](desktop.md). If it cannot start Math Factory, it shows why, with **Try again**.

**In the terminal**, on the first page, puts `mh` and `mathfactory` into `~/.local/bin`. You need them only if you also work in a terminal: MathHarness's check before a commit there calls `mh`.

## The sandbox

The programs that the [Partner](partner.md#the-sandbox) writes run in a sandbox: without network, and without your other files and keys. On macOS it is part of the system. On Linux the button **Set up the sandbox…** on the first page does it: it shows the exact lines first, then your system asks for the password. By hand, and on WSL2, it needs three programs:

```bash
sudo apt install bubblewrap socat ripgrep     # Debian, Ubuntu
```

**Settings → Installation** and `mathfactory doctor` say under *Sandbox for the Partner* whether it holds.

### If you cannot install it

You can go on without it. Nothing has to be set: Math Factory notices and says why there is none.

| | With the sandbox | Without |
| --- | --- | --- |
| Reading, writing, signing, your own checks | the same | the same |
| Asking the Partner | the same | the same |
| The Partner at work | computes without asking | asks before each program that is not on a short list |
| An agent's review | can compute | reads only |

A program you allow without the sandbox can do whatever you can do on your computer. Allow it only in a project whose content you trust.

### Ubuntu 24.04 and later

These versions keep ordinary programs from making a sandbox: the doctor says *Permission denied* or *Operation not permitted*. The button on the first page makes an exception for the two programs that need it. By hand, an administrator runs:

```bash
sudo tee /etc/apparmor.d/mathfactory-sandbox > /dev/null <<'EOF'
abi <abi/4.0>,
profile mathfactory-bwrap /usr/bin/bwrap flags=(unconfined) { userns, }
profile mathfactory-seccomp /**/sandbox-runtime/vendor/seccomp/*/apply-seccomp flags=(unconfined) { userns, }
EOF
if [ -e /etc/apparmor.d/bwrap-userns-restrict ]; then
  sudo mkdir -p /etc/apparmor.d/disable
  sudo ln -sf /etc/apparmor.d/bwrap-userns-restrict /etc/apparmor.d/disable/
  sudo apparmor_parser -R /etc/apparmor.d/bwrap-userns-restrict || true
fi
sudo apparmor_parser -r /etc/apparmor.d/mathfactory-sandbox
```

This replaces Ubuntu's own rule for `bubblewrap`. Any program on the computer can then use `bubblewrap` with more rights than Ubuntu intends, so decide whether you want that. To take it back, delete `/etc/apparmor.d/mathfactory-sandbox` and `/etc/apparmor.d/disable/bwrap-userns-restrict`, and restart.

## Lean

Only for projects with Lean proofs. Install [elan](https://lean-lang.org/install/), which fetches the version of Lean each project names. Then, once for each project that uses Mathlib, in its Lean folder:

```bash
lake exe cache get     # downloads Mathlib ready built, several GB
lake build
```

**Settings → Installation** says whether the Lean version of the open project and its Mathlib are there.

## Without the package

For computers that have no package, such as Linux on an ARM processor, and for a Python environment of your own. Math Factory then opens in a browser. Everything works there except **Open in editor** and the window's menu.

**1. The programs of the system.** `python3` and the last three are optional.

```bash
sudo apt install git curl python3 bubblewrap socat ripgrep
```

**2. [uv](https://docs.astral.sh/uv/)**, which installs the two commands, and Python if it is missing. Open a new terminal afterwards.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**3. The two commands.** Download `mathfactory-….whl` from the [release page](https://github.com/osick/mathfactory/releases). In the folder it is in:

```bash
uv tool install mathharness
uv tool install ./mathfactory-*.whl
```

If your shell does not find `mh` or `mathfactory` afterwards, run `uv tool update-shell` once and open a new terminal.

**4. Start:**

```bash
mathfactory open --browser              # reading and working yourself
mathfactory open --browser --partner    # with the Partner
```

### pi without the package

The Partner then also needs [Node.js](https://nodejs.org) 22.19 or later and, about 190 MB together:

```bash
npm install -g @earendil-works/pi-coding-agent@1.11.0
npm install -g @anthropic-ai/sandbox-runtime@0.0.84
```

The Partner in Math Factory needs no more. To work with pi in a terminal of your own as well, give pi the package pi.math once. It came with Math Factory; `mathfactory doctor` names its folder at the end of the line *pi, for the Partner*:

```bash
pi install /the/folder/doctor/names/pi-math
```

### The tested versions

To get exactly the versions of the libraries that were tested, also download `requirements.txt` from the release page:

```bash
uv tool install --constraints requirements.txt ./mathfactory-*.whl
```

## Check what is there

**Settings → Installation**, or in a terminal:

```bash
mathfactory doctor
```

It lists each piece with its version and says for each missing one how to get it. It installs nothing. *Everything required is there* means you can start. With a folder, `mathfactory doctor path/to/project` also checks whether the project can be read and whether its Lean version is installed. If something does not work, see [the list of messages](troubleshooting.md#starting).

`SHA256SUMS` on the release page lets you check the files you downloaded: `sha256sum --ignore-missing -c SHA256SUMS`.

## From the source code

For a version that has no release yet. It needs Git, [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org) 22.19 or later.

```bash
git clone https://github.com/osick/mathfactory
cd mathfactory
npm ci --ignore-scripts --prefix pi-math
cd desktop && npm ci && npm run dist:linux     # on a Mac: npm run dist:mac
```

The packages are then in `desktop/dist/`.

## What was tried

| System | |
| --- | --- |
| Ubuntu | The package installed by the line, and the window, by a program on GitHub's computers at every change to the packages or to the line |
| Ubuntu 22.04 and 24.04, Debian 12, Fedora 41, openSUSE Leap 15.6 | The line, and the commands in the package, in containers without a display; also with the files of release 0.2.0 themselves |
| openSUSE Leap 15.5 | The AppImage's window, started by its menu entry on a virtual display |
| macOS 26, Apple processor | The line, twice, and the window's start, on one of GitHub's Macs; there the sandbox held. Nobody has tried it on a Mac of their own yet, and the package for Intel was not started |
| Ubuntu 24.04 under Windows Server 2025 (WSL2) | The line, and the start for the browser, on one of GitHub's computers as the administrator `root`; there the sandbox held |
| Ubuntu 22.04 under Windows (WSL2) | The line, the page in the browser of Windows, and the window, which was slow, by a person on an older notebook. Not tried there: the sandbox |

If it fails on your system, please [tell us](https://github.com/osick/mathfactory/issues).

## Remove

Run `sudo apt remove mathfactory`, or delete the AppImage or the application. If you installed [without the package](#without-the-package), run `uv tool uninstall mathfactory`. What may remain:

- On Linux with the AppImage: the menu entry `~/.local/share/applications/mathfactory.desktop` and its picture `~/.local/share/icons/hicolor/1024x1024/apps/mathfactory-window.png`.
- `~/.local/bin/mh` and `~/.local/bin/mathfactory`, if they were put there.
- The exception for the sandbox: [how to take it back](#ubuntu-2404-and-later).
- Your conversations and notes, and on Linux with the AppImage the unpacked programs under `runtime/`, in the [data folder](privacy.md#where-your-data-is). Delete it only if you no longer need them.

Your projects are not touched.
