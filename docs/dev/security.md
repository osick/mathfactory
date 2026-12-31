# Security: what is trusted, and what is not

[Development](README.md) · [Boundaries (ADR 0001)](../adr/0001-boundaries.md) · [One agent, pi (ADR 0025)](../adr/0025-pi-everywhere.md)

Reviewed on 20 December 2026, by reading the code and by attack tests. The Partner at work was added on 23 December 2026 with tests of its own; each check of Keep was removed once to see a test fail. For two of them a second safeguard caught it, so no test failed. Questions, reviews and sign-in through pi were added on 24 December 2026, with tests. The sandbox was added on 25 December 2026; each of its guards was removed once to see a test fail, and one of them is doubled. Nobody outside has reviewed any of it.

## What Math Factory protects, and what it does not

It runs on one person's computer, as that person. It protects the project, the conversations and the computer against **web pages**, **other users of the computer** and **a project folder that came from somebody else**. It does not protect against a program already running as the same user: that one can read everything without Math Factory.

| Boundary | Who could attack | What holds it |
| --- | --- | --- |
| The local server | A web page in the browser, another user of the computer | It listens on 127.0.0.1 only. Every data route needs the random key of the private link, compared in constant time. The host name and the origin are checked, so a page that points its own name at 127.0.0.1 is refused. |
| The page | Text in a statement, a file or an agent's answer | Markdown is drawn without HTML, formulas without commands that load or link. The content security policy allows only the page's own scripts. Other text is set as text. |
| Reading a project | A project received as an archive, with its own `.git/config` | Every Git call goes through `src/mathfactory/reading.py`, which switches off the programs a project can name: monitor, hooks, filters, signature programs, and fetching. `tests/test_reading.py` sets each trap and shows that plain Git would run it. |
| Files area | A link out of the folder, a secret | Only files Git tracks or does not ignore, whose real place is inside the project. Read-only. |
| Actions | A page, or text that looks like an option | A fixed command per action, never a shell, shown before it runs, and only on a confirmed click behind the private link. |
| Records | A co-author who writes as another | A record counts only with the SSH signature of its author's listed key. |
| Partner | The model, or text in the project that speaks to it | The model receives a text and returns a text. pi is started without tools, skills or context files, in an empty folder. The yes to a text is bound to that text, the project's version and the model. The answer is a draft and is never evidence. |
| Agent review | The model, or text in the project that speaks to it | It runs in a copy without journal, notes and history. pi has reading and a shell there; its commands run in the [sandbox](../adr/0026-sandbox.md), where nothing in the copy can be written; without one Python does not run. What would be asked is refused. Exactly one new record comes back, and only if it is this review by this program; a signature or anything else in the copy's `checks/` stops it. |
| Signing in | A page without the private link; a log | Only behind the private link. The key is passed to pi and forgotten: not in the page, the answer of the server, a file or a command line (`tests/test_signin.py` looks for it). Links from pi are shown only if they are `https`. |
| Partner at work | The model, or text in the project that speaks to it | Off until the person allows it in the project. pi works in a clone in the data folder. Its commands run in the [sandbox](../adr/0026-sandbox.md): no network, no other files, no keys, no records of checks. What leaves it is asked. pi's own file tools follow links before they are checked. The project changes only through Keep, which reads the clone with the project's own Git data and its own index, starts none of the clone's hooks or filters, and refuses a person's signature, answer or acceptance, changed check records, links and nested repositories. Records of machine checks made in the clone are left out. Without a sandbox each program off the short list is asked, and an allowed one can write anywhere the account can. |
| New project, Bring in, Commit | A project from somebody else; a page without the private link | Only behind the private link, and only after a confirmation with the state that was shown (each file by its SHA-256). Git runs without the project's hooks, filters and signature program; a commit is signed only with what the person's own Git settings name. A link is committed as a link, never what it points to; a repository inside the project is not committed. Names that look like keys or passwords are not ticked. A file is copied into `refs/` only if that folder is inside the project, and never over another ([ADR 0024](../adr/0024-project-chores.md)). |
| The window | A page inside it | Sandboxed, no Node in the page, no permissions. It shows the local server only; `https` links open in the browser. Each message from the page is checked again. |

## Running a project's own code

Reading runs nothing from the project. These do, and the page says so before each:

- **Machine checks** (`mh verify`) build its Lean files and run its computations. Lean code can do anything the user can. Run them only in a project you trust.
- **Agent review** (`src/mathfactory/partner/blind.py`) runs Python programs the model wrote, in the sandbox; the page says so and asks once. Programs that a project's `mh.toml` names are not started: the copy names our own beside them.

- **The Partner at work** (`src/mathfactory/partner/pi.py`, `workshop.py`) runs programs the model wrote. A text in the project can try to talk the model into something harmful; the sandbox, the questions and the person's reading are what stands against it.

There is no sandbox around the machine checks that the person starts. The other two have one, where the system gives it. It is Anthropic's sandbox-runtime, a research preview, at one fixed version, and is tried at every start. What a program prints still reaches the model's provider.

Reading also calls `mh status` and `mh next`. In MathHarness 1.0.0a3 these ask Git for nothing but the user's name (`git config user.name`), which starts no program; this was read in its source, not attacked. 1.0.0a4, the release users install, has the same source except for the version and the install line `mh init` uses (compared on 20 December 2026). It is looked at again when the pinned MathHarness changes.

## Found in this review, and fixed

1. Opening a project could run a program from its `.git/config`: a content filter (file list, Partner), a signature program (History), or the upload program of a partial clone (a changed file). A clone does not bring such a file; an archive does.
2. The confirmation of an agent review named `claude` even when the project's `mh.toml` had put another program in its place.
3. The generated API pages answered without the private link. They held no project data.
4. The development server without a private link accepted any host name.
5. The source package contained a folder that is not software. It now contains only the software.

## Known and accepted

- **Build tools of the window:** `npm audit` reports advisories in what electron-builder uses (`tar`, `glob`, `minimatch` and others), without a compatible fix on 20 December 2026. They unpack and match files of our own build and are not in the packages. Checked again before each release.
- **Changes inside a submodule** that are not committed there are not noticed by the Partner: looking would start the submodule's own programs.
- **A filter set up in the project itself** is switched off, also a harmless one such as `git lfs install --local`. Files it handles can then show as changed. Set up for the user (`git lfs install`), it works.
- **Packages are not signed.** Compare the checksums.
- **Conversations are stored unencrypted** in the data folder, readable only by the user.

- **Only plain attempts to take the person's word are stopped** in the copy ([ADR 0022, section 4](../adr/0022-partner-works.md#4-the-mathematicians-word-stays-theirs)). Keep looks at the result once more and refuses a signature, an answer or an acceptance whoever wrote it there. A program that writes into the project's own folder past Keep is seen only in Git.
- **pi holds secrets.** It keeps the person's sign-ins in its own folder. Math Factory starts pi, passes a new key on to it, reads none back, and removes its own `MF_…` variables from pi's surroundings; other variables of the shell reach pi. The programs it starts get a short list of them when the sandbox is up, and all of them otherwise.

## Dependencies

`uv.lock` and `desktop/package-lock.json` pin every version. A release installs its locked versions, checked by hash, and stops when one has a known vulnerability (`pip-audit`). On 20 December 2026 there was none among the Python packages. The window ships pi 1.11.0, pinned by `pi-math/package-lock.json`, and sandbox-runtime 0.0.84 without its part for Windows, with the licences of what is in them (`desktop/bring-pi.js`). It ships Electron 45.8.2, the newest on that day; `npm audit` listed nothing against it. Since 25 December 2026 it also ships Python 3.13.18 from python-build-standalone and MathHarness 1.0.0a4, pinned with their digests in `desktop/python.json`; Python gets its fixes only with a new package, so its version is looked at before each release.

## The administrator's password

One thing asks for it: *Set up the sandbox* in the window on Linux ([ADR 0027](../adr/0027-one-file-installation.md)). The window makes the lines itself from what is missing (`desktop/sandbox.js`), shows them, and starts `pkexec` with them. The page can start this and cannot change the lines. Math Factory never sees the password.
