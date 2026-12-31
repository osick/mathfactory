"""A commit in the project, on the mathematician's click (ADR 0024).

The person ticks files and writes a sentence. MathHarness checks the record
first, as its own hook would. Then the commit is built beside the project's
Git index and the branch moves only when the commit is complete: a refusal or
a signature that fails changes nothing, and what the person has staged
themselves stays staged.

Git runs without the programs a project can name (reading.py), hooks included.
The person's own signature program works, because reviews and publications
count only in a signed commit.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from . import reading
from .partner.workshop import Change

NOTHING = "0" * 40
LARGE = 10_000_000  # bytes; such a file is not ticked beforehand
SHOWN = 200  # files whose changes are sent along line by line
MOST = 2000
SECRET = re.compile(
    r"(^|/)(\.env(\..+)?|\.netrc|\.npmrc|\.pypirc|auth\.json|id_(rsa|dsa|ecdsa|ed25519)"
    r"|[^/]*\.(pem|key|p12|pfx|kdbx|keystore)"
    r"|(.*[-_. ])?(secrets?|passwords?|credentials?|tokens?|api[-_]?keys?)([-_. ][^/]*)?)$",
    re.IGNORECASE,
)
# Something of Git's own is half done: a commit now would end or break it.
UNFINISHED = {
    "MERGE_HEAD": "a merge",
    "CHERRY_PICK_HEAD": "a cherry-pick",
    "REVERT_HEAD": "a revert",
    "rebase-merge": "a rebase",
    "rebase-apply": "a rebase",
}


class Refused(ValueError):
    """No commit was made and nothing changed. The text is for the person."""


class File(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    path: Annotated[str, Field(min_length=1, max_length=4096)]
    seen: Annotated[str, Field(max_length=100)]


class Commit(BaseModel):
    """What the person ticked, as they saw it, and their sentence."""

    model_config = ConfigDict(extra="forbid", strict=True)
    files: Annotated[list[File], Field(min_length=1, max_length=MOST)]
    message: Annotated[str, Field(max_length=5000)]
    confirm: Literal[True]


class Name(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: Annotated[str, Field(max_length=200)]
    email: Annotated[str, Field(max_length=200)]


def _git(folder: Path, *args, env=None, data=b"", fine=(0,), timeout=60) -> bytes:
    done = reading.git(folder, *args, env=env, data=data, timeout=timeout)
    if done.returncode not in fine:
        said = done.stderr.decode("utf-8", "replace").strip()[-400:]
        raise Refused(f"Git could not do this: {said}")
    return done.stdout


def _line(folder: Path, *args, **more) -> str:
    return _git(folder, *args, **more).decode("utf-8", "surrogateescape").strip()


def _own(folder: Path) -> None:
    """The folder is the top of a Git repository of its own."""
    done = reading.git(folder, "rev-parse", "--show-toplevel")
    if done.returncode:
        raise Refused("This project is not a Git repository. Run git init in it once.")
    if Path(os.fsdecode(done.stdout).rstrip("\n")).resolve() != folder.resolve():
        raise Refused(
            "The project is a folder inside another Git repository. "
            "Commit there, in a terminal."
        )


def _head(folder: Path) -> str:
    """The last commit; empty before the first one."""
    return _line(folder, "rev-parse", "--verify", "--quiet", "HEAD", fine=(0, 1))


def _branch(folder: Path) -> str:
    branch = _line(folder, "symbolic-ref", "--quiet", "--short", "HEAD", fine=(0, 1))
    if not branch:
        raise Refused(
            "Git is not on a branch here, so a commit could get lost. "
            "Switch to a branch in a terminal first."
        )
    for name, what in UNFINISHED.items():
        place = Path(_line(folder, "rev-parse", "--git-path", name))
        if (folder / place).exists():
            raise Refused(f"In Git, {what} is not finished. Finish it in a terminal.")
    return branch


def name(folder: Path) -> str:
    """The name and address a commit will carry; empty when Git knows none."""
    done = reading.git(
        folder, "-c", "user.useConfigOnly=true", "var", "GIT_AUTHOR_IDENT"
    )
    if done.returncode:
        return ""
    return done.stdout.decode("utf-8", "replace").rpartition(">")[0] + ">"


def set_name(folder: Path, chosen: Name) -> str:
    """The person's name for Git, in this project only."""
    _own(folder)
    if name(folder):
        raise Refused("Git knows your name already.")
    write_name(folder, chosen)
    return name(folder)


def checked_name(chosen: Name) -> tuple[str, str]:
    who, email = chosen.name.strip(), chosen.email.strip()
    if not who or not who.isprintable() or set("<>") & set(who):
        raise Refused("Give your name as it should stand in the history.")
    if not re.fullmatch(r"[^\s<>@]+@[^\s<>@]+", email):
        raise Refused("Give an e-mail address, as in name@example.org.")
    return who, email


def write_name(folder: Path, chosen: Name) -> None:
    who, email = checked_name(chosen)
    _git(folder, "config", "--local", "user.name", who)
    _git(folder, "config", "--local", "user.email", email)


def signs(folder: Path) -> bool:
    """Whether the person's Git signs commits."""
    said = _line(
        folder, "config", "--type=bool", "--get", "commit.gpgsign", fine=(0, 1)
    )
    return said == "true"


def _status(folder: Path) -> dict[str, str]:
    """Each file that differs from the last commit: new, changed or removed."""
    raw = _git(
        folder,
        *("status", "--porcelain=v2", "--untracked-files=all", "--no-renames"),
        *("--ignore-submodules=dirty", "-z"),
    )
    found = {}
    for entry in raw.split(b"\0"):
        line = os.fsdecode(entry)
        if line[:1] == "u":
            raise Refused(
                "Git has a conflict that is not settled: "
                + line.split(" ", 10)[-1]
                + ". Settle it in a terminal."
            )
        if line[:1] == "1":
            path = line.split(" ", 8)[-1]
        elif line[:1] == "?":
            path = line[2:]
        else:
            continue
        there = os.path.lexists(folder / path)
        if line[:1] == "?" or line[2:3] == "A":
            # Staged as new and deleted since: nothing to commit.
            if there:
                found[path] = "new"
        else:
            found[path] = "changed" if there else "removed"
    return found


def _seen(folder: Path, path: str) -> str:
    """What a file holds now, as one short text."""
    place = folder / path
    try:
        if place.is_symlink():
            return "link:" + hashlib.sha256(os.fsencode(os.readlink(place))).hexdigest()
        if place.is_dir():
            return "folder"
        found = place.stat()
        if found.st_size > LARGE:
            return f"{found.st_size}:{found.st_mtime_ns}"
        return hashlib.sha256(place.read_bytes()).hexdigest()
    except FileNotFoundError:
        return "gone"
    except OSError as exc:
        raise Refused(f"{path} cannot be read: {exc.strerror}") from exc


def _before(folder: Path, head: str, path: str) -> bytes | None:
    if not head:
        return None
    done = reading.git(folder, "cat-file", "blob", f"{head}:{path}")
    return None if done.returncode else done.stdout


def _view(folder: Path, head: str, path: str, change: str, lines: bool) -> dict:
    place = folder / path
    row: dict[str, Any] = {
        "path": path.encode("utf-8", "replace").decode(),
        "change": change,
        "seen": _seen(folder, path),
        "ticked": True,
        "why": "",
        "possible": True,
        "title": "",
        "kind": "",
        "group": "other",
        "size": 0,
        "lines": None,
    }
    link = place.is_symlink()
    if place.is_dir() and not link:
        row |= {"ticked": False, "possible": False}
        row["why"] = "This is a Git repository of its own."
        return row
    if row["path"] != path:
        row |= {"ticked": False, "possible": False}
        row["why"] = "Its name is not plain text. Commit it in a terminal."
        return row
    row["size"] = place.lstat().st_size if change != "removed" else 0
    if change == "new" and SECRET.search(path):
        row |= {"ticked": False, "why": "The name looks like a key or a password."}
    elif row["size"] > LARGE:
        row |= {"ticked": False, "why": "The file is very large."}
    if lines and row["size"] <= LARGE and not link:
        after = None if change == "removed" else place.read_bytes()
        before = None if change == "new" else _before(folder, head, path)
        shown = Change(path, change, "100644", before, after).view()
        row |= {key: shown[key] for key in ("title", "kind", "group", "lines")}
    return row


def state(folder: Path) -> dict[str, Any]:
    """What is not committed yet, and how a commit would be made. When none
    can be made here, `problem` says why."""
    try:
        _own(folder)
        branch = _branch(folder)
        changes = _status(folder)
        head = _head(folder)
        paths = sorted(changes)
        return {
            "problem": "",
            "branch": branch,
            "first": not head,
            "name": name(folder),
            "signs": signs(folder),
            "more": max(0, len(paths) - MOST),
            "files": [
                _view(folder, head, path, changes[path], number < SHOWN)
                for number, path in enumerate(paths[:MOST])
            ],
        }
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        return {"problem": str(exc), "files": []}


def check(executable: str, folder: Path) -> None:
    """MathHarness looks at the record, as before every commit in a terminal."""
    try:
        done = subprocess.run(
            [executable, "-C", str(folder), "check", "--quiet"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Refused(f"Not committed: MathHarness did not answer. {exc}") from exc
    if done.returncode:
        said = done.stdout.decode("utf-8", "replace").strip()[-1500:]
        raise Refused(f"Not committed: MathHarness found an error first.\n{said}")


def commit(folder: Path, chosen: Commit, executable: str) -> str:
    """One commit with exactly these files. On a refusal nothing changed."""
    folder = folder.resolve()
    message = chosen.message.strip()
    if not message:
        raise Refused("Write a sentence that says what this commit is.")
    _own(folder)
    branch = _branch(folder)
    if not name(folder):
        raise Refused("Git does not know your name yet.")
    head = _head(folder)
    open_now = _status(folder)
    wanted = {file.path: file.seen for file in chosen.files}

    def as_seen():
        for path, seen in wanted.items():
            if path not in open_now or _seen(folder, path) != seen:
                raise Refused(
                    f"{path} changed since it was shown. Look again, then commit."
                )

    as_seen()
    for path in wanted:
        if open_now[path] == "new" and _seen(folder, path) == "folder":
            raise Refused(f"{path} is a Git repository of its own.")
    index = folder / _line(folder, "rev-parse", "--git-path", "index")
    if index.with_name(index.name + ".lock").exists():
        raise Refused("Another Git command is running in this project. Wait for it.")
    check(executable, folder)
    names = b"".join(os.fsencode(path) + b"\0" for path in wanted)
    listed = ("--pathspec-from-file=-", "--pathspec-file-nul")
    plain = {"GIT_LITERAL_PATHSPECS": "1"}
    with tempfile.TemporaryDirectory() as scratch:
        beside = {**plain, "GIT_INDEX_FILE": str(Path(scratch) / "index")}
        _git(folder, "read-tree", head or "--empty", env=beside)
        _git(folder, "add", "--all", *listed, env=beside, data=names, timeout=600)
        tree = _line(folder, "write-tree", env=beside)
    # What was added is what was shown.
    as_seen()
    if head and tree == _line(folder, "rev-parse", f"{head}^{{tree}}"):
        raise Refused("These files are committed already.")
    made = _made(folder, tree, head, message)
    if _branch(folder) != branch:
        raise Refused("The branch was changed meanwhile. Nothing was committed.")
    subject = "commit: " + message.splitlines()[0][:200]
    _git(folder, "update-ref", "-m", subject, "HEAD", made, head or NOTHING)
    # The index learns about these files alone. The commit stands without it.
    reading.git(folder, "reset", "--quiet", *listed, env=plain, data=names)
    return made


def _made(folder: Path, tree: str, head: str, message: str) -> str:
    """The commit itself, signed if the person's Git signs. No branch has it yet."""
    signed = signs(folder)
    try:
        done = reading.git(
            folder,
            *("commit-tree", tree),
            *(("-p", head) if head else ()),
            *(("-S",) if signed else ()),
            *("-F", "-"),
            data=(message + "\n").encode(),
            timeout=120,
        )
    except subprocess.TimeoutExpired as exc:
        raise Refused(
            "Not committed: Git waited too long, perhaps for the passphrase of "
            "your key. Unlock the key first, for example with ssh-add."
        ) from exc
    if done.returncode:
        said = done.stderr.decode("utf-8", "replace").strip()[-400:]
        raise Refused(
            "Not committed: Git could not sign the commit. If your key has a "
            f"passphrase, unlock it first, for example with ssh-add.\n{said}"
            if signed
            else f"Not committed: {said}"
        )
    return done.stdout.decode().strip()


def commit_routes(
    app,
    folder: Callable[[str], Path],
    executable: Callable[[str], str],
    alone: Callable[[str, Callable[[], Any]], Any],
) -> None:
    """The routes, for the private link of `mathfactory open` only. `alone`
    runs a write while no `mh` command runs in the project."""
    from fastapi import HTTPException

    def checked(call):
        try:
            return call()
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/projects/{project}/uncommitted")
    def uncommitted(project: str):
        return state(folder(project))

    @app.post("/api/projects/{project}/uncommitted/name")
    def own_name(project: str, chosen: Name):
        where = folder(project)
        return checked(
            lambda: {"name": alone(project, lambda: set_name(where, chosen))}
        )

    @app.post("/api/projects/{project}/uncommitted/commit")
    def make(project: str, chosen: Commit):
        where, mh = folder(project), executable(project)
        return checked(
            lambda: {"commit": alone(project, lambda: commit(where, chosen, mh))}
        )
