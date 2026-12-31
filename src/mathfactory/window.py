"""The Math Factory window: find it and start it (ADR 0015, amendment).

`mathfactory open` opens the window; the browser only with `--browser`. The
window runs `mathfactory open --no-browser` itself and shows what it serves,
so this module only finds the installed window and hands it the folders.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

# A source checkout: this file is src/mathfactory/window.py.
CHECKOUT = Path(__file__).resolve().parents[2]


def _executable(path: Path) -> bool:
    return path.is_file() and os.access(path, os.X_OK)


def _release(path: Path) -> tuple:
    """0.10.0 after 0.9.0, and 0.2.0-alpha.1 before 0.2.0."""
    found = re.match(
        r"MathFactory-(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.(\d+))?-", path.name
    )
    if not found:
        return (0, 0, 0, "", 0, path.name)
    numbers = tuple(int(n) for n in found.groups()[:3])
    # "z" follows every stage name.
    return (*numbers, found[4] or "z", int(found[5] or 0), path.name)


def installed(home: Path, platform: str = sys.platform) -> list[Path]:
    """Where the packages put the window, in the order they are tried."""
    if platform == "darwin":
        return [
            Path("/Applications/Math Factory.app/Contents/MacOS/Math Factory"),
            home / "Applications/Math Factory.app/Contents/MacOS/Math Factory",
        ]
    found = [
        home / ".local/bin/mathfactory-window",
        # The package for Ubuntu and Debian (ADR 0027).
        Path("/opt/Math Factory/mathfactory-window"),
    ]
    # An AppImage is kept where it was downloaded to; the newest version wins.
    for folder in (home / "Applications", home / ".local/share/applications"):
        if folder.is_dir():
            found += sorted(
                folder.glob("MathFactory-*.AppImage"), key=_release, reverse=True
            )
    return found


def locate(
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
    platform: str = sys.platform,
    checkout: Path = CHECKOUT,
) -> list[str] | None:
    """The command that starts the window, or None. MF_WINDOW names it (an
    absolute path); else the installed window; else, in a source checkout
    with `npm install` done in desktop/, Electron with that folder."""
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    named = env.get("MF_WINDOW")
    if named:
        path = Path(named)
        return [str(path)] if path.is_absolute() and _executable(path) else None
    for path in installed(home, platform):
        if _executable(path):
            return [str(path)]
    electron = checkout / "desktop/node_modules/.bin/electron"
    if (checkout / "desktop/main.js").is_file() and _executable(electron):
        return [str(electron), str(checkout / "desktop")]
    return None


def beside(
    prefix: Path = Path(sys.prefix), platform: str = sys.platform
) -> dict[str, str]:
    """The pi of the window's package and the program that runs it, when this
    is the Python of that package (ADR 0027). The window says where they are;
    a command in a terminal, and Math Factory on WSL2, look here."""
    if prefix.parts[-3:] != ("runtime", "lib", "python"):
        return {}
    resources = prefix.parents[2]
    program = "MacOS/Math Factory" if platform == "darwin" else "mathfactory-window"
    pi, node = resources / "pi/bin/pi", resources.parent / program
    if not (_executable(pi) and _executable(node)):
        return {}
    return {"MF_WINDOW_PI": str(pi), "MF_WINDOW_NODE": str(node)}


def arguments(folders: list[Path], partner: bool, mh: Path | None) -> list[str]:
    """What the window is told: the folders to open, and the choices made on
    the command line."""
    out = []
    if partner:
        out.append("--partner")
    if mh is not None:
        out.append(f"--mh={mh}")
    # `--` ends the options: a folder may start with a dash.
    return [*out, "--", *(str(f) for f in folders)]


def start(command: list[str], args: list[str]) -> None:
    """Start the window on its own. It outlives this command, which returns."""
    subprocess.Popen(
        [*command, *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )


MISSING = (
    "The Math Factory window is not installed.\n"
    "  Install it: see the install guide, section 'The window'.\n"
    "  Or open the project in a browser: mathfactory open --browser"
)
