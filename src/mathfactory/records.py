"""Recording a review or a publication (ADR 0020, step W5b; ADR 0017, step 2).

MathHarness has no record for what happens after the mathematics: a person's
review, a posting, a journal's decision. Math Factory writes these as shared
records, on the author's click, after showing the exact bytes and their path.
It writes one new file in `.mathfactory/records/` and nothing else: it never
changes or deletes a record, never commits and never signs. A record counts
only once its author commits it with a listed key (see shared.py). No agent
can reach this: the routes are the page's, and the Partner has no tool for it.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from . import shared
from .basics import digest

# What the form asks, in the mathematician's words: (dimension, {answer:
# recorded outcome}). `withdrawn` is only an update of an earlier record.
FORMS: dict[str, tuple[str, dict[str, str]]] = {
    "review": (
        "expert_review",
        {"correct": "reported", "problem": "disputed", "wrong": "failed"},
    ),
    "posting": ("dissemination", {"posted": "reported"}),
    "decision": (
        "journal",
        {"submitted": "pending", "accepted": "reported", "declined": "failed"},
    ),
}
WORDS = {
    ("expert_review", "reported"): "Review: found correct",
    ("expert_review", "disputed"): "Review: raised a problem",
    ("expert_review", "failed"): "Review: found wrong",
    ("expert_review", "pending"): "Review: waiting for the report",
    ("expert_review", "withdrawn"): "Review: record withdrawn",
    ("dissemination", "reported"): "Made public",
    ("dissemination", "withdrawn"): "Publication: record withdrawn",
    ("journal", "pending"): "Submitted to a journal",
    ("journal", "reported"): "Accepted by a journal",
    ("journal", "failed"): "Declined by a journal",
    ("journal", "withdrawn"): "Submission: record withdrawn",
}
# For a commit message.
NOUNS = {
    "author_attestation": "statement by the authors",
    "novelty": "novelty assessment",
    "expert_review": "review",
    "dissemination": "publication",
    "journal": "journal decision",
}
EMAIL = re.compile(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+")
PRINCIPAL: TypeAdapter[str] = TypeAdapter(shared.Principal)


class RecordError(ValueError):
    """The record cannot be written as asked."""


def words(dimension: str, outcome: str) -> str:
    """A record in a few plain words."""
    return WORDS.get(
        (dimension, outcome), f"{dimension.replace('_', ' ').capitalize()}: {outcome}"
    )


class Request(BaseModel):
    """What the form asks for."""

    model_config = ConfigDict(extra="forbid", strict=True)
    form: Literal["review", "posting", "decision"]
    result: Literal[
        "correct",
        "problem",
        "wrong",
        "posted",
        "submitted",
        "accepted",
        "declined",
        "withdrawn",
    ]
    statement: str = Field(default="", max_length=64)
    scope: str = Field(default="", max_length=500)
    source: str = Field(default="", max_length=500)
    by: str = Field(default="", max_length=64)
    role: str = Field(default="", max_length=100)
    independent: Literal["yes", "no"] | None = None
    conflict: str = Field(default="", max_length=500)
    reviewer: str = Field(default="", max_length=200)
    consent: Literal["group", "public"] | None = None
    # The record this one updates.
    updates: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class Write(Request):
    """A request confirmed on the page, with what its preview showed."""

    confirm: Literal[True]
    at: str = Field(max_length=40)
    id: str = Field(pattern=r"^[a-f0-9]{64}$")


class Draft(BaseModel):
    """What the page shows before anything is written: the exact bytes."""

    id: str
    at: str
    file: str
    text: str
    said: str


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _line(value: str, name: str, *, needed=False) -> str | None:
    value = value.strip()
    if needed and not value:
        raise RecordError(f"Write {name}.")
    if "\n" in value or "\r" in value:
        raise RecordError(f"{name.capitalize()} is one line.")
    if EMAIL.search(value):
        raise RecordError(
            "A shared record holds no e-mail address: everyone with the "
            "repository can read it, for good."
        )
    return value or None


def _git(folder: Path, *args: str) -> str:
    try:
        return shared.git(folder, *args, check=False).decode("utf-8", "replace").strip()
    except (OSError, ValueError, subprocess.SubprocessError):
        return ""


def _guard(folder: Path) -> Path:
    """The project's own repository with a commit, and a records folder that
    is inside it: no link may lead a write elsewhere."""
    folder = Path(folder).resolve()
    if not shared.repository(folder):
        raise RecordError(
            "A record needs the project's own Git repository with a commit: "
            "it names the commit it was made on."
        )
    place = folder
    for part in (*Path(shared.RECORDS).parts, "assessment"):
        place = place / part
        if place.is_symlink() or (place.exists() and not place.is_dir()):
            raise RecordError(
                f"{place.relative_to(folder).as_posix()} is not a plain folder."
            )
    return folder


def draft(
    request: Request, snapshot: Mapping[str, Any], folder: Path, at: str | None = None
) -> Draft:
    """The record for a request, checked against the project as it stands."""
    folder = _guard(folder)
    dimension, results = FORMS[request.form]
    old = None
    if request.updates:
        entries = {e["id"]: e for e in shared.read(folder, snapshot)["records"]}
        entry = entries.get(request.updates)
        if entry is None:
            raise RecordError("The record to update is not in this project.")
        if entry["applicability"] == "superseded":
            raise RecordError("This record was updated already. Update the newer one.")
        old = entry["record"]
        if old["dimension"] != dimension:
            raise RecordError("An update keeps the kind of the record.")
    if request.result == "withdrawn":
        if old is None:
            raise RecordError("Only a record that is there can be withdrawn.")
        outcome = "withdrawn"
    elif request.result in results:
        outcome = results[request.result]
    else:
        raise RecordError("Choose what happened.")

    by = request.by.strip()
    if "@" in by:
        raise RecordError("Sign with a handle, never an e-mail address.")
    try:
        PRINCIPAL.validate_python(by)
    except ValidationError as exc:
        raise RecordError(
            "Write your handle: letters, digits, dot, dash or underscore, "
            "as allowed_signers lists it."
        ) from exc
    if old is not None and old["by"] != by:
        raise RecordError(f"Only {old['by']}, who made this record, can update it.")

    names = (
        [s["statement"] for s in old["subjects"]]
        if old is not None
        else [request.statement]
    )
    subjects = []
    for name in names:
        bound = shared.context(snapshot, name)
        if bound is None:
            raise RecordError("Choose a statement of this project.")
        subjects.append({"statement": name, "context": bound})

    reviewer = _line(request.reviewer, "the reviewer's name")
    review = request.form == "review"
    if not review and (reviewer or request.consent or request.independent):
        raise RecordError("Only a review has a reviewer.")
    if reviewer and not request.consent:
        raise RecordError(
            "Name the reviewer only if they agreed to it: say to whom, or "
            "leave the name out."
        )
    when = at or _now()
    body = {
        "schema_version": "mf/shared/1",
        "kind": "assessment",
        "dimension": dimension,
        "outcome": outcome,
        "subjects": subjects,
        "commit": _git(folder, "rev-parse", "HEAD"),
        "scope": _line(request.scope, "what it is about", needed=True),
        "source": _line(
            request.source,
            "where this can be checked",
            needed=outcome in ("reported", "disputed", "failed"),
        ),
        "by": by,
        "role": _line(request.role, "your role", needed=True),
        "at": when,
        "conflict": _line(request.conflict, "the conflict of interest"),
        "independent": {"yes": True, "no": False, None: None}[request.independent],
        "reviewer": reviewer,
        "consent": request.consent if reviewer else None,
        "supersedes": request.updates,
    }
    try:
        record = shared.Assessment.model_validate_json(json.dumps(body))
    except ValidationError as exc:
        raise RecordError("The record is not valid: " + exc.errors()[0]["msg"]) from exc
    data = shared.canonical(record)
    key = digest(data)
    titles = {n["id"]: n.get("title") or n["id"] for n in snapshot["nodes"]}
    about = ", ".join(f"“{titles[n]}”" for n in names)
    return Draft(
        id=key,
        at=when,
        file=f"{shared.RECORDS}/assessment/{key}.json",
        text=data.decode(),
        said=words(dimension, outcome) + ", for " + about + ".",
    )


def write(request: Write, snapshot: Mapping[str, Any], folder: Path) -> Draft:
    """Write exactly what the preview showed, as one new file."""
    found = draft(request, snapshot, folder, at=request.at)
    if found.id != request.id:
        raise RecordError(
            "The project changed since the preview. Look at the record again."
        )
    folder = _guard(folder)
    target = folder / found.file
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        # Exclusive: never onto a file or a link that is there.
        with target.open("xb") as file:
            file.write(found.text.encode())
            file.flush()
            os.fsync(file.fileno())
    except FileExistsError as exc:
        raise RecordError("This record is written already.") from exc
    return found


def _principals(text: str) -> list[str]:
    """The names a signers file lists."""
    names: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            names += line.split()[0].strip('"').split(",")
    return list(dict.fromkeys(names))


def signers(folder: Path) -> list[str]:
    """Who is listed, as the last commit has it."""
    return _principals(_git(folder, "show", f"HEAD:{shared.SIGNERS}"))


def handle(folder: Path) -> str:
    """The name to offer: the Git name if it can be one, else the only one
    listed. Never read from the Git address."""
    listed = signers(folder)
    name = _git(folder, "config", "user.name")
    if name in listed:
        return name
    if len(listed) == 1:
        return listed[0]
    try:
        return "" if "@" in name else PRINCIPAL.validate_python(name)
    except ValidationError:
        return ""


def counting(folder: Path, file: str, by: str, message: str) -> dict[str, Any]:
    """What the author does so that the record counts: the sentence and the
    commands, for their own terminal. Math Factory runs none of them."""
    folder = Path(folder).resolve()
    steps: list[str] = []
    said = "It counts once you commit it with your SSH signature."
    key = _git(folder, "config", "--type=path", "--get", "user.signingkey")
    if _git(folder, "config", "--get", "gpg.format") != "ssh":
        steps.append("git config gpg.format ssh")
        key = ""
    if not key:
        key = "~/.ssh/id_ed25519.pub"
        steps.append(f"git config user.signingkey {key}")
    elif not key.startswith(("ssh-", "key::", "ecdsa-", "sk-")):
        key = shlex.quote(key if key.endswith(".pub") else key + ".pub")
    else:
        key = ""
    paths = [file]
    committed = signers(folder)
    here = folder / shared.SIGNERS
    if not committed:
        if not here.is_file():
            said += (
                " The project does not say yet whose signature counts, so the "
                "first commit also lists you and your public key in "
                f"{shared.SIGNERS}."
            )
            public = f'"$(cut -d" " -f1,2 {key})"' if key else "'<your public SSH key>'"
            steps.append(
                f"printf '%s %s\\n' {shlex.quote(by)} {public} > {shared.SIGNERS}"
            )
        paths.append(shared.SIGNERS)
    elif by not in committed:
        said = (
            f"{by} is not listed in {shared.SIGNERS}, so this record will not "
            "count yet. Someone listed there has to add them first, in a signed "
            "commit."
        )
    if _git(folder, "check-ignore", "--", file):
        said += (
            f" {shared.FOLDER} is in .gitignore: take it out, or Git will not add it."
        )
    joined = " ".join(shlex.quote(p) for p in paths)
    steps.append("git add " + joined)
    steps.append(f"git commit -S -m {shlex.quote(message)} -- {joined}")
    return {"said": said, "commands": steps}


# How a record stands, from shared.read: (counts, sentence).
def standing(entry: Mapping[str, Any]) -> tuple[str, str]:
    """`waiting`, `counts` or `past`, and why in one sentence."""
    if entry["applicability"] == "superseded":
        return "past", "A newer record replaces this one."
    if not entry["commit"]:
        return (
            "waiting",
            (
                "Written, not committed yet. It counts once "
                f"{entry['by']} commits it with their signature."
            ),
        )
    if not entry["signed"]:
        return (
            "waiting",
            (
                f"Committed, but not with a signature listed for {entry['by']}, so "
                "it does not count. Update the record and sign that commit."
            ),
        )
    if entry["applicability"] == "orphaned":
        return "past", "Its statement is no longer in the project."
    if entry["applicability"] == "stale":
        return (
            "past",
            "For an earlier text: the statement, or one it uses, changed since.",
        )
    return "counts", f"Signed by {entry['by']} and for the present text: it counts."


def record_routes(
    app,
    folder: Callable[[str], Path],
    snapshot: Callable[[str], Mapping[str, Any]],
    alone: Callable[[str, Callable[[], Any]], Any],
) -> None:
    """The routes, beside the actions and only behind the private link.
    `alone` runs a write while no MathHarness command runs in the project."""
    from fastapi import HTTPException

    def checked(call):
        try:
            return call()
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    def todo(where: Path, file: str, by: str, dimension: str, names) -> dict[str, Any]:
        message = f"Record a {NOUNS[dimension]} of " + ", ".join(names)
        return counting(where, file, by, message)

    def answer(found: Draft, where: Path) -> dict[str, Any]:
        record = json.loads(found.text)
        names = [s["statement"] for s in record["subjects"]]
        return {
            **found.model_dump(),
            "counting": todo(
                where, found.file, record["by"], record["dimension"], names
            ),
        }

    @app.get("/api/projects/{project}/records")
    def records(project: str):
        """The records with their plain words, and who may sign here."""
        where = folder(project)
        found = checked(lambda: shared.read(where, snapshot(project)))
        listed = []
        for entry in found["records"]:
            record = entry["record"]
            group, why = standing({**entry, "by": record["by"]})
            names = [s["statement"] for s in record["subjects"]]
            listed.append(
                {
                    "id": entry["id"],
                    "file": entry["file"],
                    "words": words(record["dimension"], record["outcome"]),
                    "statements": names,
                    "by": record["by"],
                    "at": record["at"],
                    "scope": record["scope"],
                    "source": record["source"],
                    "standing": group,
                    "why": why,
                    "counting": None
                    if entry["commit"]
                    else todo(
                        where, entry["file"], record["by"], record["dimension"], names
                    ),
                }
            )
        return {"records": listed, "errors": found["errors"], "by": handle(where)}

    @app.post("/api/projects/{project}/records/preview")
    def preview(project: str, request: Request):
        where = folder(project)
        found = checked(lambda: draft(request, snapshot(project), where))
        return answer(found, where)

    @app.post("/api/projects/{project}/records", status_code=201)
    def record(project: str, request: Write):
        where = folder(project)
        found = checked(
            lambda: alone(project, lambda: write(request, snapshot(project), where))
        )
        return answer(found, where)
