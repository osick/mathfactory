"""The Partner on a person's project. See ADR 0016.

A project changes while one works on it, so each record names the version it
was made on: the Git commit, and a hash of the files that differ from it.
Files that Git ignores, such as a Lean build folder, are not part of a version.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from pathlib import Path

from .. import reading
from ..basics import digest, encode
from ..harness import HarnessAdapter
from .chat import Chat

WITHOUT = (
    "open the project without the Partner (in the window: switch off "
    "File \u2192 Research Partner)."
)
NO_COMMIT = (
    "The Partner needs a Git repository with at least one commit: {}\n"
    "Make the first commit there (git add -A, then git commit), or " + WITHOUT
)


def git(path: Path, *args: str) -> bytes:
    # Reading the state of a project runs no program from it (reading.py).
    result = reading.git(path, *args)
    if result.returncode:
        raise ValueError(NO_COMMIT.format(path))
    return result.stdout


def version(path: Path) -> dict:
    """The commit, the files that differ from it, and one hash for both."""
    path = Path(path).resolve()
    top = git(path, "rev-parse", "--show-toplevel").decode().strip()
    if Path(top).resolve() != path:
        raise ValueError(
            f"The Partner needs the project's own Git repository, not the one around it: {path}\n"
            "Copy the folder out of that repository and start one in it, or " + WITHOUT
        )
    status = git(
        path,
        "status",
        "--porcelain=v2",
        "--branch",
        "--untracked-files=all",
        "--no-renames",
        # A submodule has a configuration of its own, whose programs Git would
        # start to look for changes inside it. Its commit still counts.
        "--ignore-submodules=dirty",
        "-z",
    )
    commit = None
    changed: dict[str, str | None] = {}
    for entry in status.split(b"\0"):
        if not entry:
            continue
        line = entry.decode("utf-8", "surrogateescape")
        if line.startswith("# branch.oid "):
            commit = line.removeprefix("# branch.oid ")
        elif line[0] in "12u":
            # Ordinary, renamed and unmerged entries: the path is the last field.
            fields = 9 if line[0] == "1" else 10 if line[0] == "2" else 11
            changed[line.split(" ", fields - 1)[-1]] = None
        elif line[0] == "?":
            changed[line[2:]] = None
    if not commit or len(commit) != 40:
        raise ValueError(NO_COMMIT.format(path))
    for name in changed:
        file = path / name
        if file.is_symlink():
            changed[name] = "link:" + os.readlink(file)
        elif file.is_file():
            changed[name] = digest(file.read_bytes())
        elif file.exists():
            changed[name] = "folder"
    return {
        "commit": commit,
        "uncommitted": sorted(changed),
        "revision": digest(encode([commit, sorted(changed.items())])),
    }


class Session:
    """The projects of one `mathfactory open --partner`. One reply runs at a
    time across them. It has no project of its own, so a request must name
    its project."""

    project = None

    def __init__(self):
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.active = None

    def close(self):
        self.stop.set()
        if hasattr(self, "worker"):
            self.worker.join()


class Repository(Chat):
    """A project opened with `mathfactory open --partner`. Its records are kept
    in the project's own data folder, never in the project."""

    def __init__(self, path, place, project, mh, *, controller=None):
        self.project = project
        self.path = Path(path).resolve()
        self.place = Path(place)
        self.mh = Path(mh)
        self.seen: dict | None = None
        self.read_snapshot()
        self.open_store(self.place, controller)

    def read_snapshot(self):
        before = version(self.path)
        snapshot = HarnessAdapter(str(self.mh)).snapshot(self.path)
        if version(self.path) != before:
            raise ValueError("The project changed while it was read. Try again.")
        self.seen = before
        self.base = before["commit"]
        self.tree = before["revision"]
        self.dirty = bool(before["uncommitted"])
        return self.load(snapshot)

    def fresh(self):
        # A record names the version it was made on. When the files changed,
        # read the project again before anything is built from it.
        if version(self.path) != self.seen:
            self.read_snapshot()

    def close(self):
        try:
            if self.controller is self:
                self.stop.set()
                if hasattr(self, "worker"):
                    self.worker.join()
            self.db.close()
        except sqlite3.Error:
            pass
        self.owner.close()
