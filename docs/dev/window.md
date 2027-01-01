# The window: run, test, build

[Development](README.md) · [The window, for users](../guide/desktop.md) · [ADR 0015](../adr/0015-production-model.md)

The window is a thin Electron shell in `desktop/`. It starts `mathfactory open --no-browser`, shows what that serves and stops it at the end.

## Run it from a checkout

You need Node.js 20 or later:

```bash
cd desktop
npm ci        # once: downloads Electron (about 300 MB)
npm ci --ignore-scripts --prefix ../pi-math && npm run bring-pi   # once: pi, for the Partner
npm start
```

`mathfactory open`, installed from this checkout in editable form, then finds this window too. `MF_COMMAND=/path/to/mathfactory` names the command the window starts, `MF_WINDOW=/path/to/window` the window that `mathfactory open` starts. `MF_DESKTOP_TRACE=1` prints the steps of the start.

## Test it

Five tests drive the window on a virtual display (`Xvfb`): a project opened from its menu, a project handed over by `mathfactory open`, the page that says what is missing, the pi and the Python it brings along (after `npm run bring-pi` and `npm run bring-python`). CI runs them in the job *window*:

```bash
MF_ELECTRON=$PWD/desktop/node_modules/.bin/electron MF_MH=$(which mh) \
  python -m pytest tests/test_desktop.py
```

The part without Electron (finding the command, starting it, reading its link) is tested in CI with `node --test desktop/test/*.test.js`.

## Build the packages

```bash
cd desktop
npm ci
npm ci --ignore-scripts --prefix ../pi-math
npm run dist:linux     # dist/MathFactory-<version>-x86_64.AppImage and -amd64.deb
npm run dist:mac       # on a Mac: dist/MathFactory-<version>-<arch>.dmg
```

electron-builder (pinned) makes them, unsigned. `bring-pi.js` first copies the part of pi that runs, unchanged, into `desktop/pi/`, with the licences of every package in it; `bring-python.js`, which needs uv, puts Python, Math Factory from this checkout and MathHarness into `desktop/runtime/`, with their licences ([ADR 0027](../adr/0027-one-file-installation.md)). `npm run test:packed` then starts the packed pi and the two commands without Node or Python on the PATH. `test/line.sh IMAGE...` runs the install script with the built packages in bare containers. `test/installed.sh` installs both Linux packages, the `.deb` by that script, and starts them as a new user; it adds a user and packages, so run it only on a computer made for tests. `test/started.sh PROGRAM` starts one packed window with an empty home folder, on Linux on a display of its own, waits until its page is loaded and stops it; it changes nothing on the computer. The window tells `mathfactory` where it is (`MF_WINDOW_PI`, `MF_WINDOW_NODE`). The workflow *Window packages* builds the Linux packages on every change to the window, and the dmg on request, for a version tag, or on a pull request with the label `macos`: setting the label starts the Mac job once, and a later change does not start it again. There the package is installed by the install script, its own doctor runs, the window is started with an empty home folder, and the unit suite runs: all of it passed for the tag `v0.2.0` on 1 January 2027. Each package comes with its SHA-256 checksums, kept as workflow artifacts. The label `wsl` on a pull request starts one trial under WSL2 on GitHub's Windows runner (`wsl.yml`). The icon is `desktop/build/icon.svg`, rendered to `icon.png`.

