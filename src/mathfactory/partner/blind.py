"""An agent's review, in a copy of the project (ADR 0025).

MathHarness makes the review: it builds the packet, starts pi, judges the
report, writes the record and books the cost. It does so in a copy that has
neither the journal nor the notes nor the history, so the reviewer cannot read
who wrote the proof and what was thought about it. The program is named in the
copy's `mh.toml`; the project's own is not touched.

Two things come back: the new record of this review, and the line about its
cost. What the reviewer computes runs in the sandbox (ADR 0026), and where there
is none, it does not compute.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from .. import reading
from .workshop import Unreadable, header

LEFT_OUT = ("journal", "notes")
LEDGER = "journal/runs.jsonl"
LONGEST = 1_000_000  # bytes of a record


def files(project: Path) -> list[str]:
    """What Git tracks or would add: not the build folder of Lean."""
    done = reading.git(
        project, "ls-files", "-z", "--cached", "--others", "--exclude-standard"
    )
    if done.returncode:
        raise ValueError("Git cannot list the files of the project.")
    names = done.stdout.decode("utf-8", "surrogateescape").split("\0")
    return sorted({n for n in names if n and n.split("/")[0] not in LEFT_OUT})


def copy(project: Path, folder: Path) -> None:
    folder.mkdir(parents=True)
    for name in files(project):
        source, target = project / name, folder / name
        # A link could lead out of the copy; a deleted file is not there.
        if source.is_symlink() or not source.is_file():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def name_host(folder: Path, command: list[str]) -> str:
    """Name pi as a program of MathHarness in the copy. Returns the name."""
    file = folder / "mh.toml"
    text = file.read_text("utf-8")
    try:
        taken = tomllib.loads(text).get("hosts") or {}
        host = next(n for n in ("pi", "pi-math", "pi-math-factory") if n not in taken)
        # A JSON string is a TOML string: both escape in the same way.
        text += (
            f"\n\n[hosts.{host}]\ncmd = {json.dumps(command)}\n"
            'stdin = true\njson = true\nmodel = ["--model", "{model}"]\n'
        )
        tomllib.loads(text)
    except (tomllib.TOMLDecodeError, StopIteration, TypeError) as exc:
        raise ValueError(f"mh.toml cannot name pi as the reviewer: {exc}") from exc
    file.write_text(text, "utf-8")
    return host


def records(folder: Path, statement: str) -> set[str]:
    place = folder / "checks" / statement
    return {p.name for p in place.iterdir()} if place.is_dir() else set()


def bring_record(folder: Path, project: Path, statement: str, before, by: str) -> str:
    """The one new record of this review. A program in the copy could have
    written others: nothing in a person's name and nothing else comes back."""
    new = sorted(records(folder, statement) - before)
    if len(new) != 1 or not new[0].endswith(".md"):
        raise ValueError(
            "The copy has other new checks than this one review; none is taken."
        )
    source = folder / "checks" / statement / new[0]
    if source.is_symlink() or not source.is_file():
        raise ValueError("The record of the review is not a file; it is not taken.")
    data = source.read_bytes()
    try:
        head = header(data.decode("utf-8"))
    except (Unreadable, UnicodeDecodeError) as exc:
        raise ValueError("The record of the review cannot be read.") from exc
    if (head.get("node"), head.get("kind"), head.get("by")) != (
        statement,
        "review",
        by,
    ) or len(data) > LONGEST:
        raise ValueError("The record in the copy is not this review; it is not taken.")
    target = project / "checks" / statement / new[0]
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as out:
        out.write(data)
    return str(target.relative_to(project))


def bring_cost(folder: Path, project: Path, statement: str) -> None:
    """The lines MathHarness booked for this review, also when it failed."""
    try:
        lines = (folder / LEDGER).read_text("utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return
    kept = []
    for line in lines[-5:]:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("what") == f"review {statement}":
            kept.append(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"Cost, as pi reports it: {row.get('usd', 0)} USD")
    if kept:
        ledger = project / LEDGER
        ledger.parent.mkdir(exist_ok=True)
        with ledger.open("a", encoding="utf-8") as out:
            out.writelines(kept)


def review(project: Path, statement: str, mh: str, model: str, command) -> int:
    with tempfile.TemporaryDirectory(prefix="mathfactory-review-") as place:
        folder = Path(place) / project.name
        copy(project, folder)
        host = name_host(folder, command)
        before = records(folder, statement)
        # The copy is no Git repository; one around it is not to be found.
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": place}
        done = subprocess.run(
            [
                *(mh, "-C", str(folder), "review"),
                *(f"--via={host}", f"--model={model}", "--", statement),
            ],
            cwd=folder,
            env=env,
            stdin=subprocess.DEVNULL,
            check=False,
        )
        bring_cost(folder, project, statement)
        if done.returncode:
            return done.returncode
        by = f"{host} (headless, blind)"
        where = bring_record(folder, project, statement, before, by)
        print(f"Brought into your project: {where}")
        return 0


def command(choice, mh: str) -> list[str]:
    """What MathHarness starts. Isolated (-I): the copy it runs in cannot put
    a module of its own in front of ours."""
    given = [sys.executable, "-I", "-m", "mathfactory.partner.referee"]
    given += ["--program", str(choice.program), "--mh", mh]
    given += ["--provider", choice.provider]
    if choice.extension:
        given += ["--extension", str(choice.extension)]
    return given


def start(choice, project: Path, mh: str, statement: str) -> list[str]:
    """The command of the whole review, for a job of the Workbench."""
    given = [sys.executable, "-I", "-m", "mathfactory.partner.blind"]
    given += ["--project", str(project), "--mh", mh, "--model", choice.name]
    return [*given, "--statement", statement, "--", *command(choice, mh)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("--project", "--mh", "--model", "--statement"):
        parser.add_argument(name, required=True)
    parser.add_argument("command", nargs="+")
    given = parser.parse_args()
    # Stop: the copy goes all the same.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        return review(
            Path(given.project), given.statement, given.mh, given.model, given.command
        )
    except (OSError, ValueError) as exc:
        print(f"Not reviewed: {exc}", flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
