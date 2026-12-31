"""A project's own files, read-only, for the Files area (ADR 0018).

In a Git repository the list is what Git tracks plus new files it does not
ignore, so build output, caches and ignored secrets stay out. Elsewhere it is
the folder without hidden entries and the usual build folders. A file is read
only if it is in that list, inside the project folder (no link out of it), not
too large and text. Nothing here writes.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from . import reading

MAX_FILES = 20000
MAX_BYTES = 2_000_000
# Never listed without Git: build output, caches, environments.
SKIP = {
    "__pycache__",
    "node_modules",
    "build",
    "dist",
    "target",
    "venv",
}


def _git(root: Path, *args: str) -> bytes | None:
    # Reading runs no program from the project (reading.py).
    try:
        result = reading.git(root, *args, timeout=30)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return None if result.returncode else result.stdout


def _names(output: bytes | None) -> list[str]:
    if not output:
        return []
    return [n.decode("utf-8", "surrogateescape") for n in output.split(b"\0") if n]


def _inside(root: Path, relative: str) -> Path | None:
    """The file, if it is a regular file whose real place is in the project."""
    path = root / relative
    try:
        real = path.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not real.is_relative_to(root) or not real.is_file():
        return None
    return real


def _walk(root: Path) -> list[str]:
    found: list[str] = []
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(
            d
            for d in dirs
            if (not d.startswith(".") or d == ".mathfactory") and d not in SKIP
        )
        base = Path(folder).relative_to(root)
        found.extend(
            (base / n).as_posix() for n in sorted(names) if not n.startswith(".")
        )
        if len(found) > MAX_FILES:
            break
    return found


def listing(root: Path) -> dict:
    """{root, git, files: [{path, state}], truncated}. State: M changed since the
    last commit, U new and not ignored, empty as committed."""
    root = Path(root).resolve()
    inside = _git(root, "rev-parse", "--is-inside-work-tree")
    git = inside is not None and inside.strip() == b"true"
    states: dict[str, str] = {}
    if git:
        for name in _names(_git(root, "ls-files", "-z", "--cached")):
            states[name] = ""
        changed = _names(_git(root, "ls-files", "-z", "--modified"))
        changed += _names(
            _git(root, "diff", "--cached", "--name-only", "--relative", "-z")
        )
        for name in changed:
            if name in states:
                states[name] = "M"
        for name in _names(
            _git(root, "ls-files", "-z", "--others", "--exclude-standard")
        ):
            states[name] = "U"
    else:
        states = dict.fromkeys(_walk(root), "")
    paths = sorted(
        p
        for p in states
        if ".git" not in Path(p).parts and _inside(root, p) is not None
    )
    return {
        "root": str(root),
        "git": git,
        "files": [{"path": p, "state": states[p]} for p in paths[:MAX_FILES]],
        "truncated": len(paths) > MAX_FILES,
    }


def read(root: Path, relative: str) -> dict:
    """One listed file: {path, state, size, text, reason, head}. `text` is
    None with a `reason` for a large or binary file. `head` is the committed
    text of a changed file, for the Changes view."""
    root = Path(root).resolve()
    if not relative or "\0" in relative or len(relative) > 4096:
        raise LookupError("Not a file of this project")
    found = listing(root)
    states = {f["path"]: f["state"] for f in found["files"]}
    if relative not in states:
        raise LookupError("Not a file of this project")
    path = _inside(root, relative)
    if path is None:
        raise LookupError("Not a file of this project")
    size = path.stat().st_size
    entry = {
        "path": relative,
        "state": states[relative],
        "size": size,
        "text": None,
        "reason": "",
        "head": None,
    }
    if size > MAX_BYTES:
        entry["reason"] = f"Larger than {MAX_BYTES // 1_000_000} MB"
        return entry
    data = path.read_bytes()
    try:
        if b"\0" in data[:8192]:
            raise UnicodeDecodeError("utf-8", data, 0, 1, "binary")
        entry["text"] = data.decode("utf-8")
    except UnicodeDecodeError:
        entry["reason"] = "Not a text file"
        return entry
    if found["git"] and entry["state"] == "M":
        head = _git(root, "show", "HEAD:./" + relative)
        if head is not None:
            entry["head"] = head.decode("utf-8", "replace")
    return entry


MAX_COMMITS = 500


def commits(root: Path, limit: int = MAX_COMMITS) -> dict:
    """{git, commits: [{hash, at, author, subject, files}], truncated}: the
    latest commits that touch the project folder, newest first, with the
    files they changed relative to it. Author names only, no addresses."""
    root = Path(root).resolve()
    inside = _git(root, "rev-parse", "--is-inside-work-tree")
    if inside is None or inside.strip() != b"true":
        return {"git": False, "commits": [], "truncated": False}
    out = _git(
        root,
        "-c",
        "core.quotePath=false",
        "log",
        "--no-color",
        "--no-renames",
        f"--max-count={limit + 1}",
        "--relative",
        "--name-only",
        "--format=%x1e%H%x1f%aI%x1f%an%x1f%s",
        "--",
        ".",
    )
    found = []
    for chunk in (out or b"").decode("utf-8", "replace").split("\x1e")[1:]:
        head, _, rest = chunk.partition("\n")
        fields = head.split("\x1f")
        if len(fields) != 4:
            continue
        sha, at, author, subject = fields
        found.append(
            {
                "hash": sha,
                "at": at,
                "author": author,
                "subject": subject,
                "files": [f for f in rest.split("\n") if f],
            }
        )
    return {
        "git": True,
        "commits": found[:limit],
        "truncated": len(found) > limit,
    }
