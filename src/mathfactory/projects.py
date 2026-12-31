"""A new project, and earlier work brought into one, on the mathematician's
click (ADR 0024).

`mh init` makes the project and `mh import-blueprint` reads a LaTeX text; both
stay MathHarness's. Math Factory adds what a terminal was needed for: the
folder, the question in the person's words, the first commit, a copy of the
source under `refs/`, and the line that names the goal.

A project is put together beside its place and moved there when it is
complete, so a failure leaves nothing behind.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import tomllib
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from . import commits, local, reading
from .commits import Refused

LARGE = 50_000_000
LATEX = (".tex", ".latex", ".ltx")
QUESTION = "## The question"
ANSWER = "## What would count as an answer"
GOAL = re.compile(r"^goal[ \t]*=[ \t]*\[[^\]\n]*\][ \t]*(#.*)?$", re.MULTILINE)


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: Annotated[str, Field(max_length=200)]
    parent: Annotated[str, Field(min_length=1, max_length=4000)]
    folder: Annotated[str, Field(max_length=100)]
    question: Annotated[str, Field(max_length=20000)] = ""
    answer: Annotated[str, Field(max_length=20000)] = ""
    name: commits.Name | None = None


class Create(Plan):
    confirm: Literal[True]


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    path: Annotated[str, Field(min_length=1, max_length=4096)]


class Bring(Source):
    seen: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    confirm: Literal[True]


class Goal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    statement: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]
    confirm: Literal[True]


def _mh(executable: str, *args: str) -> tuple[int, str]:
    try:
        done = subprocess.run(
            [executable, *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Refused(f"MathHarness did not answer. {exc}") from exc
    return done.returncode, done.stdout.decode("utf-8", "replace").strip()


# --- A new project ----------------------------------------------------------


def _there(folder: Path) -> Path:
    """The folder, or the nearest one above it that exists."""
    while not folder.is_dir():
        folder = folder.parent
    return folder


def git_name(parent: Path) -> str:
    """The name Git knows for a new project there."""
    return commits.name(_there(parent))


def plan(asked: Plan) -> tuple[Path, str]:
    """Where the project goes, and its title. Refuses what would mix it with
    something that is there."""
    title = " ".join(asked.title.split())
    if not title:
        raise Refused("Give the project a title.")
    if not title.isprintable():
        raise Refused("The title has characters that cannot be shown.")
    name = asked.folder.strip()
    if not name or name[0] in ".-" or not name.isprintable() or set("/\\") & set(name):
        raise Refused("The folder needs a plain name, as in odd-numbers.")
    parent = Path(asked.parent.strip()).expanduser()
    if not parent.is_absolute():
        raise Refused("Give the whole path of the place, as in ~/math.")
    parent = parent.resolve()
    if parent.exists() and not parent.is_dir():
        raise Refused(f"This is a file, not a folder: {parent}")
    target = parent / name
    if os.path.lexists(target):
        raise Refused(
            f"{target} exists already. A new project gets a new folder; "
            "earlier work is brought in afterwards."
        )
    try:
        around = reading.git(_there(parent), "rev-parse", "--show-toplevel")
    except OSError as exc:
        raise Refused("Git was not found on this computer.") from exc
    if not around.returncode:
        outer = os.fsdecode(around.stdout).strip()
        raise Refused(
            f"{outer} is a Git repository, and a project needs one of its own. "
            "Choose a place outside it."
        )
    return target, title


def preview(asked: Plan) -> dict[str, Any]:
    target, title = plan(asked)
    known = git_name(target.parent)
    if not known and asked.name is not None:
        known = "{} <{}>".format(*commits.checked_name(asked.name))
    return {
        "path": str(target),
        "title": title,
        "command": shlex.join(["mh", "init", str(target), "--title", title]),
        "name": known,
        "signs": commits.signs(_there(target.parent)),
        "problem": bool(asked.question.strip() or asked.answer.strip()),
    }


def _write_problem(folder: Path, question: str, answer: str) -> None:
    """The person's words under the two headings of the template, in place of
    its hints."""
    page = folder / "PROBLEM.md"
    text = page.read_text(encoding="utf-8")
    for heading, words in ((QUESTION, question), (ANSWER, answer)):
        if not words.strip():
            continue
        hint = re.compile(re.escape(heading) + r"\n+<!--.*?-->\n", re.DOTALL)
        filled = f"{heading}\n\n{words.strip()}\n"
        # Not a replacement text: a backslash in the words is a backslash.
        text, count = hint.subn(lambda _: filled, text, count=1)  # noqa: B023
        if not count:
            raise Refused(
                "PROBLEM.md of this MathHarness looks different. Leave the "
                "question empty and write it in the file."
            )
    page.write_text(text, encoding="utf-8")


def create(asked: Plan, executable: str) -> Path:
    """The project with its first commit. On a failure nothing is left."""
    target, title = plan(asked)
    parent = target.parent
    if not git_name(parent) and asked.name is None:
        raise Refused("Git does not know your name yet. Give it for this project.")
    parent.mkdir(parents=True, exist_ok=True)
    beside = Path(tempfile.mkdtemp(prefix=".new-project-", dir=parent))
    try:
        made = beside / target.name
        code, said = _mh(executable, "init", str(made), "--title", title)
        if code:
            raise Refused(f"MathHarness could not make the project.\n{said[-1500:]}")
        if not (made / ".git").is_dir():
            raise Refused("MathHarness made no Git repository.")
        _write_problem(made, asked.question, asked.answer)
        if not commits.name(made):
            assert asked.name is not None
            commits.write_name(made, asked.name)
        files = [
            commits.File(path=file["path"], seen=file["seen"])
            for file in commits.state(made)["files"]
        ]
        commits.commit(
            made,
            commits.Commit(files=files, message="Start", confirm=True),
            executable,
        )
        if os.path.lexists(target):
            raise Refused(f"{target} exists already.")
        made.rename(target)
    finally:
        shutil.rmtree(beside, ignore_errors=True)
    return target


# --- Earlier work -----------------------------------------------------------


def _source(asked: Source) -> tuple[Path, str]:
    path = Path(asked.path.strip()).expanduser()
    if not path.is_absolute():
        raise Refused("Give the whole path of the file.")
    if not path.is_file():
        raise Refused(f"No such file: {path}")
    path = path.resolve()
    if path.stat().st_size > LARGE:
        raise Refused("The file is larger than 50 MB.")
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def _refs(folder: Path) -> Path:
    refs = folder / "refs"
    if refs.exists() and not refs.resolve().is_relative_to(folder.resolve()):
        raise Refused("refs/ leads out of the project.")
    return refs


def _copy_name(folder: Path, source: Path, seen: str) -> tuple[str, bool]:
    """The name of the copy in refs/, and whether it is there already. An
    existing file is never replaced: the copy takes the next free name."""
    refs = _refs(folder)
    if source.is_relative_to(folder.resolve()):
        return source.relative_to(folder.resolve()).as_posix(), True
    stem, suffix = source.stem.lstrip(".") or "text", source.suffix
    for number in range(1, 100):
        name = f"{stem}{'' if number == 1 else f'-{number}'}{suffix}"
        place = refs / name
        if not os.path.lexists(place):
            return f"refs/{name}", False
        if (
            place.is_file()
            and not place.is_symlink()
            and hashlib.sha256(place.read_bytes()).hexdigest() == seen
        ):
            return f"refs/{name}", True
    raise Refused("refs/ has too many files of this name.")


def _command(folder: Path, source: Path, *more: str) -> list[str]:
    return ["-C", str(folder), "import-blueprint", *more, str(source)]


def look(folder: Path, asked: Source, executable: str) -> dict[str, Any]:
    """What would come in. Writes nothing."""
    source, seen = _source(asked)
    copy, there = _copy_name(folder, source, seen)
    found = {
        "path": str(source),
        "seen": seen,
        "copy": copy,
        "there": there,
        "reads": False,
        "said": "",
        "command": "",
    }
    if source.suffix.lower() in LATEX:
        code, said = _mh(executable, *_command(folder, source, "--dry-run"))
        found |= {"reads": code == 0, "said": said[-20000:]}
        if code == 0:
            found["command"] = shlex.join(["mh", "import-blueprint", str(source)])
    return found


def bring(folder: Path, asked: Bring, executable: str) -> dict[str, Any]:
    """The copy in refs/, and the statements when MathHarness reads the text."""
    found = look(folder, asked, executable)
    if found["seen"] != asked.seen:
        raise Refused("The file changed since it was shown. Look again.")
    source = Path(found["path"])
    if not found["there"]:
        place = folder / found["copy"]
        _refs(folder).mkdir(exist_ok=True)
        # "x": never over a file that came in between.
        with place.open("xb") as out:
            out.write(source.read_bytes())
    if found["reads"]:
        code, said = _mh(executable, *_command(folder, source))
        found["said"] = said[-20000:]
        if code:
            raise Refused(f"MathHarness could not bring it in.\n{said[-1500:]}")
    return found


def name_goal(folder: Path, statement: str, snapshot: Mapping[str, Any]) -> None:
    """The one line of mh.toml that names the goal, while the goal named there
    has no statement yet. A goal that is stated is changed by hand."""
    known = {node["id"] for node in snapshot.get("nodes", [])}
    if statement not in known:
        raise Refused(f"There is no statement {statement}.")
    page = folder / "mh.toml"
    text = page.read_text(encoding="utf-8")
    before = tomllib.loads(text)
    goals = before.get("goal") or []
    goals = [goals] if isinstance(goals, str) else goals
    if goals == [statement]:
        return
    if any(goal in known for goal in goals):
        raise Refused("The project has a goal already. Change it in mh.toml.")
    line = f"goal = {json.dumps([statement])}"
    text, count = GOAL.subn(lambda _: line, text)
    if count != 1 or tomllib.loads(text) != {**before, "goal": [statement]}:
        raise Refused(f"Write this line in mh.toml yourself: {line}")
    page.write_text(text, encoding="utf-8")


# --- Routes -----------------------------------------------------------------


def project_routes(
    app,
    library: local.Library,
    add: Callable[[str], str],
    mh: str,
    folder: Callable[[str], Path],
    snapshot: Callable[[str], Mapping[str, Any]],
    alone: Callable[[str, Callable[[], Any]], Any],
) -> None:
    """For the private link of `mathfactory open` only."""
    from fastapi import HTTPException

    def checked(call):
        try:
            return call()
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/new")
    def place():
        """Where the last project lies, and whether Git knows the person."""
        last = library.recent()
        parent = Path(last[0]["path"]).parent if last else Path.home() / "math"
        return {"parent": str(parent), "name": checked(lambda: git_name(parent))}

    @app.post("/api/new/preview")
    def show(asked: Plan):
        return checked(lambda: preview(asked))

    @app.post("/api/new")
    def make(asked: Create):
        made = checked(lambda: create(asked, mh))
        return {"id": checked(lambda: add(str(made))), "path": str(made)}

    @app.post("/api/projects/{project}/bring/preview")
    def looked(project: str, asked: Source):
        where = folder(project)
        return checked(lambda: look(where, asked, mh))

    @app.post("/api/projects/{project}/bring")
    def brought(project: str, asked: Bring):
        where = folder(project)
        return checked(lambda: alone(project, lambda: bring(where, asked, mh)))

    @app.post("/api/projects/{project}/goal")
    def goal(project: str, asked: Goal):
        where, seen = folder(project), snapshot(project)
        checked(lambda: alone(project, lambda: name_goal(where, asked.statement, seen)))
        return {"goal": asked.statement}
