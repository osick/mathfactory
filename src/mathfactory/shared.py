"""Records shared through the project repository: reading and verifying (ADR 0017).

A record is one canonical JSON file in `.mathfactory/records/<kind>/`, named by
the SHA-256 of its bytes. It counts only when it is current and the commit that
added it carries a valid SSH signature by the key listed for its author in
`.mathfactory/allowed_signers`, as that file stood at that commit. The trust in
that file runs back to its first commit: each later change must be signed by a
key listed before. Reading writes nothing, and nothing runs from the project.
Records are written by records.py, on the author's click.
"""

from __future__ import annotations

import json
import tempfile
from collections.abc import Mapping
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from . import reading
from .basics import Commit, Digest, Text, digest, encode

FOLDER = ".mathfactory"
RECORDS = FOLDER + "/records"
SIGNERS = FOLDER + "/allowed_signers"
# A principal as the signers file names it. A handle, never a private address.
Principal = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._@+-]{0,63}$")]


class Subject(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    statement: Text
    # The statement's text and that of everything it uses: see context().
    context: Digest


class Assessment(BaseModel):
    """One assessment of statements, after the mathematics: attested by the
    authors, assessed for novelty, reviewed by a person, deposited or decided."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    schema_version: Literal["mf/shared/1"]
    kind: Literal["assessment"]
    dimension: Literal[
        "author_attestation", "novelty", "expert_review", "dissemination", "journal"
    ]
    outcome: Literal[
        "pending", "disputed", "withdrawn", "failed", "reported", "unassessed"
    ]
    subjects: list[Subject] = Field(min_length=1)
    commit: Commit
    scope: Text
    source: Text | None = None
    by: Principal
    role: Text
    at: AwareDatetime
    conflict: Text | None = None
    independent: bool | None = None
    # A person other than the author, named only with their consent.
    reviewer: Text | None = None
    consent: Literal["group", "public"] | None = None
    supersedes: Digest | None = None

    @model_validator(mode="after")
    def check(self):
        if self.outcome in {"reported", "disputed", "failed"} and not self.source:
            raise ValueError("A reported outcome needs its source")
        if self.reviewer and not self.consent:
            raise ValueError("A named reviewer needs their recorded consent")
        names = [s.statement for s in self.subjects]
        if len(set(names)) != len(names):
            raise ValueError("A statement is named twice")
        return self


KINDS: dict[str, type[Assessment]] = {"assessment": Assessment}


def context(snapshot: Mapping, name: str) -> str | None:
    """The hash over the statement and everything it uses, directly or not.
    A change to a used statement makes a record stale; a change to a proof
    does not. This is MathHarness's rule for its own reviews."""
    nodes = {n["id"]: n for n in snapshot["nodes"]}
    if name not in nodes:
        return None
    seen: dict[str, str] = {}
    todo = [name]
    while todo:
        key = todo.pop()
        if key in seen or key not in nodes:
            continue
        seen[key] = nodes[key].get("statement") or ""
        todo.extend(nodes[key].get("uses") or [])
    return digest(encode(sorted(seen.items())))


def git(path: Path, *args: str, check: bool = True) -> bytes:
    # Runs no program from the project and fetches nothing (reading.py).
    result = reading.git(path, *args)
    if check and result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip())
    return result.stdout


def repository(path: Path) -> bool:
    """Whether the folder is its own Git repository with a commit."""
    try:
        result = reading.git(path, "rev-parse", "--show-toplevel", "HEAD")
    except ValueError:
        return False
    lines = result.stdout.decode().split()
    return not result.returncode and Path(lines[0]).resolve() == path.resolve()


class Signatures:
    """Which principal signed a commit, by the signers file of that commit."""

    def __init__(self, path: Path):
        self.path = path
        self.cache: dict[str, str | None] = {}
        self.broken = self.chain()

    def listed(self, commit: str) -> bytes | None:
        result = reading.git(self.path, "show", f"{commit}:{SIGNERS}")
        return None if result.returncode else result.stdout

    def principal(self, commit: str, signers: bytes | None) -> str | None:
        if not signers:
            return None
        with tempfile.NamedTemporaryFile("wb") as file:
            file.write(signers)
            file.flush()
            out = git(
                self.path,
                "-c",
                "gpg.ssh.allowedSignersFile=" + file.name,
                "log",
                "-1",
                "--format=%G?%x00%GS",
                commit,
            ).decode()
        state, _, name = out.strip().partition("\0")
        return name if state == "G" and name else None

    def chain(self) -> str | None:
        """Each change to the signers file after the first is signed by a key
        listed in the version before it."""
        changes = git(
            self.path, "log", "--reverse", "--format=%H", "--", SIGNERS
        ).split()
        for previous, commit in pairwise(changes):
            if self.principal(commit.decode(), self.listed(previous.decode())) is None:
                return (
                    f"{SIGNERS} was changed in {commit.decode()[:12]} by a key "
                    "that was not listed before"
                )
        return None

    def signer(self, commit: str) -> str | None:
        if self.broken:
            return None
        if commit not in self.cache:
            self.cache[commit] = self.principal(commit, self.listed(commit))
        return self.cache[commit]


def added(path: Path) -> dict[str, str]:
    """The commit that added each record file, in the history of HEAD."""
    found: dict[str, str] = {}
    commit = ""
    for line in (
        git(
            path,
            "log",
            "--diff-filter=A",
            "--format=%x00%H",
            "--name-only",
            "--no-renames",
            "--",
            RECORDS,
        )
        .decode("utf-8", "surrogateescape")
        .splitlines()
    ):
        if line.startswith("\0"):
            commit = line[1:]
        elif line:
            # The oldest addition is listed last and wins.
            found[line] = commit
    return found


def read(path: Path, snapshot: Mapping) -> dict:
    """Every shared record of the working tree, validated and verified.

    Applicability: matching, stale (a subject changed), orphaned (a subject
    no longer exists) or superseded. Signed: whether the adding commit is
    signed by the key listed for the record's author. Only a matching,
    signed record supports a facet.
    """
    path = Path(path).resolve()
    folder = path / RECORDS
    result: dict = {"present": (path / FOLDER).is_dir(), "records": [], "errors": []}
    if not result["present"]:
        return result
    if not repository(path):
        result["errors"].append(
            {
                "file": FOLDER,
                "message": "Shared records need the project's own Git repository",
            }
        )
        return result
    signatures = Signatures(path)
    if signatures.broken:
        result["errors"].append({"file": SIGNERS, "message": signatures.broken})
    commits = added(path)
    records = {}
    for file in sorted(folder.glob("*/*")):
        name = file.relative_to(path).as_posix()
        kind = file.parent.name

        def fail(message, name=name):
            result["errors"].append({"file": name, "message": message})

        if file.is_symlink() or not file.is_file():
            fail("Not a regular file")
            continue
        body = file.read_bytes()
        key = digest(body)
        if file.name != key + ".json":
            fail("The file name is not the SHA-256 of its content")
            continue
        if kind not in KINDS:
            fail(f"Unknown kind of record: {kind}")
            continue
        try:
            record = KINDS[kind].model_validate_json(body)
        except ValueError as exc:
            fail("Invalid record: " + str(exc).splitlines()[0])
            continue
        if canonical(record) != body:
            fail("Not in canonical form: sorted keys, no spaces, every field")
            continue
        commit = commits.get(name)
        signer = signatures.signer(commit) if commit else None
        records[key] = {
            "id": key,
            "file": name,
            "record": record.model_dump(mode="json"),
            "commit": commit,
            "signer": signer,
            "signed": signer is not None and signer == record.by,
        }
    superseded = set()
    for key, entry in records.items():
        old = entry["record"]["supersedes"]
        if not old:
            continue
        target = records.get(old)
        if target is None:
            result["errors"].append(
                {
                    "file": entry["file"],
                    "message": "Supersedes a record that is not here",
                }
            )
        elif (target["record"]["by"], target["record"]["dimension"]) != (
            entry["record"]["by"],
            entry["record"]["dimension"],
        ) or [s["statement"] for s in target["record"]["subjects"]] != [
            s["statement"] for s in entry["record"]["subjects"]
        ]:
            result["errors"].append(
                {
                    "file": entry["file"],
                    "message": "Only its author can supersede a record, "
                    "for the same statements and dimension",
                }
            )
        elif entry["signed"]:
            superseded.add(old)
    for key, entry in records.items():
        subjects = entry["record"]["subjects"]
        now = [context(snapshot, s["statement"]) for s in subjects]
        if key in superseded:
            entry["applicability"] = "superseded"
        elif None in now:
            entry["applicability"] = "orphaned"
        elif now != [s["context"] for s in subjects]:
            entry["applicability"] = "stale"
        else:
            entry["applicability"] = "matching"
        result["records"].append(entry)
    return result


def canonical(record: BaseModel) -> bytes:
    """The bytes of a record: every field, keys sorted, no spaces."""
    return encode(record.model_dump(mode="json"))


def write_example(path: Path, record: Mapping) -> Path:
    """The canonical file for a record, without the checks of records.py. For
    tests and documentation only."""
    model = KINDS[record["kind"]].model_validate_json(json.dumps(record))
    body = canonical(model)
    target = path / RECORDS / record["kind"] / (digest(body) + ".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    return target
