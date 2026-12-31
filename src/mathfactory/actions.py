"""The Workbench's actions (ADR 0020, step W5a): MathHarness commands, run on
the mathematician's click.

Math Factory decides nothing here. Each action is one fixed `mh` command, built
from checked fields, never through a shell. The page shows its sentence and its
exact command first, and runs it only on confirmation. MathHarness writes the
record (PROBLEM.md, mh.toml, blueprint/, journal/, checks/, paper/), so the
status stays MathHarness's, the History area shows it, and the user commits it, there or in Git.
One command runs at a time in a project: no concurrent writers.
"""

from __future__ import annotations

import os
import re
import shlex
import signal
import subprocess
import threading
import uuid
from collections import deque
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from . import reading
from .harness import asked
from .partner import blind, pi
from .settings import MODEL, PROVIDER

ACTIONS = (
    "accept_problem",
    "answer",
    "dead_end",
    "decision",
    "new_statement",
    "sign",
    "verify",
    "review_via",
    "packet",
    "paper",
)
KINDS = (
    "definition",
    "lemma",
    "proposition",
    "theorem",
    "corollary",
    "conjecture",
    "computation",
)
IDENT = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
# What a finished command keeps of its output: the end, which says how it went.
KEEP = 2000


class ActionError(ValueError):
    """The action cannot be run as asked."""


class Request(BaseModel):
    """What the page asks for. Every field is checked for its action."""

    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal[ACTIONS]  # type: ignore[valid-type]
    statement: str | None = Field(default=None, max_length=64)
    question: str | None = Field(default=None, max_length=200)
    statements: list[str] = Field(default=[], max_length=50)
    title: str = Field(default="", max_length=200)
    text: str = Field(default="", max_length=20000)
    reopen_if: str = Field(default="", max_length=2000)
    verdict: Literal["pass", "gap", "false"] | None = None
    kind: Literal[KINDS] | None = None  # type: ignore[valid-type]
    ident: str = Field(default="", max_length=64)
    # The model of a review, as pi names it.
    provider: str | None = Field(default=None, pattern=PROVIDER)
    model: str | None = Field(default=None, pattern=MODEL)


class Run(Request):
    """A request confirmed on the page. `pay` confirms a command that may cost."""

    confirm: Literal[True]
    pay: bool = False


class Plan(BaseModel):
    """What the page shows before anything runs."""

    action: str
    said: str
    command: str
    writes: str
    long: bool = False
    costs: bool = False
    argv: list[str] = Field(default=[], exclude=True)
    stdin: str | None = Field(default=None, exclude=True)
    # A review by an agent: pi with its model, and the statement (blind.py).
    review: Any = Field(default=None, exclude=True)


def _line(value: str, name: str, *, needed=True) -> str:
    value = value.strip()
    if needed and not value:
        raise ActionError(f"Write {name}.")
    if "\n" in value or "\r" in value:
        raise ActionError(f"{name.capitalize()} is one line.")
    return value


def _text(value: str, name: str) -> str:
    value = value.strip()
    if not value:
        raise ActionError(f"Write {name}.")
    return value


def plan(request: Request, snapshot: Mapping[str, Any], folder: Path) -> Plan:
    """The command for a request, checked against the project as it stands."""
    nodes = {n["id"]: n for n in snapshot.get("nodes", [])}

    def statement() -> str:
        ref = request.statement
        if not ref or ref not in nodes:
            raise ActionError("Choose a statement of this project.")
        return ref

    def title(ref: str) -> str:
        return nodes[ref].get("title") or ref

    def refs() -> list[str]:
        unknown = [r for r in request.statements if r not in nodes]
        if unknown:
            raise ActionError("Unknown statement: " + ", ".join(unknown))
        return list(dict.fromkeys(request.statements))

    def about(found: list[str]) -> list[str]:
        return ["--node=" + ",".join(found)] if found else []

    a = request.action
    if a == "accept_problem":
        if snapshot.get("problem_frozen"):
            raise ActionError("The problem is accepted as it stands.")
        if not asked(snapshot.get("problem") or ""):
            raise ActionError(
                "PROBLEM.md has no question yet, only headings and hints. "
                "Write the problem first."
            )
        reason = _line(request.text, "why the question changed", needed=False)
        args = ["problem", "accept"] + (["--reason=" + reason] if reason else [])
        return Plan(
            action=a,
            said="Accept the problem as PROBLEM.md states it. MathHarness freezes "
            "it: a later change needs a reason and goes into the journal.",
            command=_shown(args),
            writes="mh.toml, and a journal entry if the question changed",
            argv=args,
        )
    if a == "answer":
        open_ = {
            e["id"]: e
            for e in snapshot.get("journal", [])
            if e.get("kind") == "question"
            and e.get("open", True)
            and not e.get("answer")
        }
        question = request.question
        if question is None or question not in open_:
            raise ActionError("This question is not open.")
        text = _text(request.text, "the answer")
        args = ["answer", "--", question, text]
        return Plan(
            action=a,
            said="Answer the question “" + open_[question]["title"] + "”.",
            command=_shown(args),
            writes="the question's file in journal/, with your Git name",
            argv=args,
        )
    if a == "dead_end":
        name = _line(request.title, "what was tried")
        why = _line(request.text, "what killed it")
        found = refs()
        args = ["log", "--dead-end", "--why=" + why]
        reopen = _line(request.reopen_if, "when to try again", needed=False)
        if reopen:
            args.append("--reopen-if=" + reopen)
        args += about(found) + ["--", name]
        return Plan(
            action=a,
            said="Record a dead end: “" + name + "”, so nobody tries it again "
            "without a new reason.",
            command=_shown(args),
            writes="a new entry in journal/",
            argv=args,
        )
    if a == "decision":
        name = _line(request.title, "the decision")
        found = refs()
        body = request.text.strip()
        args = ["log", "--decision", *about(found)]
        if body:
            args.append("--body=-")
        args += ["--", name]
        return Plan(
            action=a,
            said="Record your decision: “" + name + "”.",
            command=_shown(args) + (" < your text" if body else ""),
            writes="a new entry in journal/",
            argv=args,
            stdin=body or None,
        )
    if a == "new_statement":
        if request.kind is None:
            raise ActionError("Choose the kind of statement.")
        ident = request.ident.strip()
        if not IDENT.match(ident):
            raise ActionError(
                "The id is lower-case letters, digits, - and _, at most 64."
            )
        if ident in nodes:
            raise ActionError(f"{ident} exists already.")
        name = _line(request.title, "its title")
        found = refs()
        args = ["new", "--title=" + name]
        if found:
            args.append("--uses=" + ",".join(found))
        args += ["--", request.kind, ident]
        return Plan(
            action=a,
            said=f"Start a new {request.kind}, “{name}”, from MathHarness's "
            "template. You write its statement and proof in the file.",
            command=_shown(args),
            writes=f"a new file in blueprint/ for {ident}",
            argv=args,
        )
    if a == "sign":
        ref = statement()
        verdict = request.verdict or "pass"
        args = ["sign", "--yes"]
        if verdict == "pass":
            note = request.text.strip()
            if note:
                args.append("--note=" + note)
            said = (
                "Sign “" + title(ref) + "”: you read it and found it correct as "
                "written."
            )
        else:
            why = _text(request.text, "why")
            args.append(f"--{verdict}={why}")
            said = (
                "Reject “"
                + title(ref)
                + "”: "
                + (
                    "the proof does not hold as written."
                    if verdict == "gap"
                    else "the statement is false."
                )
            )
        args += ["--", ref]
        return Plan(
            action=a,
            said=said,
            command=_shown(args),
            writes=f"a new check in checks/{ref}/, under your Git name",
            argv=args,
        )
    if a == "verify":
        one = statement() if request.statement is not None else None
        args = ["verify"] + (["--", one] if one else [])
        return Plan(
            action=a,
            said=(
                "Run the machine checks of “" + title(one) + "”"
                if one
                else "Run the machine checks on the route to the goal"
            )
            + ": Lean builds and computations. This runs the project's own code "
            "on this computer, and can take minutes.",
            command=_shown(args),
            writes="a new check in checks/ for each statement checked",
            long=True,
            argv=args,
        )
    if a == "review_via":
        ref = statement()
        if not (request.provider and request.model):
            raise ActionError("Choose the model that reviews.")
        chosen = pi.configured and pi.configured(request.provider, request.model)
        if not chosen:
            raise ActionError("pi was not found. Settings says how to get it.")
        args = ["review", "--via=pi", "--model=" + chosen.name, "--", ref]
        same = chosen.name in _models_of(folder, nodes[ref].get("file"))
        return Plan(
            action=a,
            said=f"Ask {chosen.name} for a blind review of “{title(ref)}”. "
            "MathHarness starts pi with the review packet in a copy of your "
            "project, without the journal, the notes and the history. The model "
            "can read every file there, and what it reads goes to its provider. "
            + (
                "It can compute with Python, in a sandbox: no network, no other "
                "files, and nothing in the copy is changed. "
                if pi.fence(chosen.program).up
                else "It cannot compute: there is no sandbox on this computer. "
            )
            + "Its verdict is a check by an agent, not a review by a "
            "person. It can take up to half an hour."
            + (
                " This model also wrote in this statement. Another one is the "
                "better reviewer."
                if same
                else ""
            ),
            command=_shown(args),
            writes=f"a check in checks/{ref}/ and the cost in journal/runs.jsonl",
            long=True,
            costs=True,
            argv=args,
            review=(chosen, ref),
        )
    if a == "packet":
        ref = statement()
        args = ["packet", "--", ref]
        return Plan(
            action=a,
            said="Show what a reviewer of “" + title(ref) + "” reads, and how they "
            "report. Copy it to send it yourself.",
            command=_shown(args),
            writes="nothing",
            argv=args,
        )
    # paper
    exists = (folder / "paper" / "main.tex").is_file()
    args = ["paper"]
    return Plan(
        action=a,
        said="Write the blueprint as a LaTeX paper skeleton, to edit into the paper.",
        command=_shown(args),
        writes="paper/main.tex"
        + (", replacing the one that is there" if exists else ""),
        argv=args,
    )


def _models_of(folder: Path, file: str | None) -> set[str]:
    """The models that wrote in a file, as the commits of Keep name them."""
    if not file:
        return set()
    done = reading.git(
        folder,
        *("log", "--format=%(trailers:key=Model,valueonly)", "--", file),
    )
    if done.returncode:
        return set()
    lines = done.stdout.decode("utf-8", "replace").splitlines()
    return {name.strip() for line in lines for name in line.split(",") if name.strip()}


def _shown(args: list[str]) -> str:
    return shlex.join(["mh", *args])


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


class Job:
    """One `mh` command running in a project, and what it printed."""

    def __init__(self, plan: Plan, executable: str, folder: Path):
        self.id = uuid.uuid4().hex[:12]
        self.plan = plan
        self.state = "running"
        self.code: int | None = None
        self.started = _now()
        self.finished: str | None = None
        self.lines: deque[str] = deque(maxlen=KEEP)
        self.lock = threading.Lock()
        self.stopped = False
        self.process = subprocess.Popen(
            blind.start(plan.review[0], folder, executable, plan.review[1])
            if plan.review
            else [executable, "-C", str(folder), *plan.argv],
            cwd=folder,
            shell=False,
            stdin=subprocess.PIPE if plan.stdin is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            # Its own process group, so Stop reaches a Lean build it started.
            start_new_session=os.name == "posix",
        )
        threading.Thread(target=self._follow, daemon=True).start()

    def _follow(self) -> None:
        process = self.process
        if self.plan.stdin is not None and process.stdin:
            try:
                process.stdin.write(self.plan.stdin)
                process.stdin.close()
            except OSError:
                pass
        assert process.stdout is not None
        for line in process.stdout:
            with self.lock:
                self.lines.append(line.rstrip("\n"))
        code = process.wait()
        with self.lock:
            self.code = code
            self.finished = _now()
            if self.stopped:
                self.state = "stopped"
            else:
                self.state = "done" if code == 0 else "failed"

    def stop(self) -> None:
        with self.lock:
            if self.state != "running":
                return
            self.stopped = True
        try:
            if os.name == "posix":
                os.killpg(self.process.pid, signal.SIGTERM)
            else:  # pragma: no cover - Windows
                self.process.terminate()
        except (ProcessLookupError, PermissionError):
            pass

    def wait(self, timeout: float | None = None) -> None:
        self.process.wait(timeout)
        # The reader thread sets the state just after the process ends.
        for _ in range(200):
            with self.lock:
                if self.state != "running":
                    return
            threading.Event().wait(0.01)

    def view(self) -> dict[str, Any]:
        with self.lock:
            return {
                "id": self.id,
                "action": self.plan.action,
                "said": self.plan.said,
                "command": self.plan.command,
                "writes": self.plan.writes,
                "state": self.state,
                "code": self.code,
                "started": self.started,
                "finished": self.finished,
                "output": "\n".join(self.lines),
            }


class Actions:
    """The last command of each project. A new one waits for the running one."""

    def __init__(self) -> None:
        self.jobs: dict[str, Job] = {}
        self.lock = threading.Lock()

    def start(
        self, project: str, request: Run, snapshot, folder: Path, executable: str
    ) -> Job:
        found = plan(request, snapshot, folder)
        if found.costs and not request.pay:
            raise ActionError("Confirm that this may cost money.")
        with self.lock:
            last = self.jobs.get(project)
            if last is not None and last.view()["state"] == "running":
                raise ActionError(
                    "Another MathHarness command is running in this project."
                )
            try:
                job = Job(found, executable, folder)
            except OSError as exc:
                raise ActionError(f"MathHarness could not be started: {exc}") from exc
            self.jobs[project] = job
            return job

    def current(self, project: str) -> Job | None:
        return self.jobs.get(project)

    def alone(self, project: str, call: Callable[[], Any]) -> Any:
        """Run a write of Math Factory's own while no command runs or starts
        in the project (records.py)."""
        with self.lock:
            last = self.jobs.get(project)
            if last is not None and last.view()["state"] == "running":
                raise ActionError(
                    "A MathHarness command is running in this project. Wait for it."
                )
            return call()


def action_routes(
    app,
    folder: Callable[[str], Path],
    snapshot: Callable[[str], Mapping[str, Any]],
    executable: Callable[[str], str],
) -> Actions:
    """The routes, for the private link of `mathfactory open` only: the page
    there is the only one that can call them."""
    from fastapi import HTTPException

    actions = Actions()

    def checked(call):
        try:
            return call()
        except ActionError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/projects/{project}/actions")
    def last_action(project: str):
        folder(project)
        job = actions.current(project)
        return {"available": True, "current": job.view() if job else None}

    @app.post("/api/projects/{project}/actions/preview")
    def preview(project: str, request: Request):
        where = folder(project)
        return checked(lambda: plan(request, snapshot(project), where)).model_dump()

    @app.post("/api/projects/{project}/actions", status_code=202)
    def run(project: str, request: Run):
        where = folder(project)
        return checked(
            lambda: actions.start(
                project, request, snapshot(project), where, executable(project)
            )
        ).view()

    @app.post("/api/projects/{project}/actions/stop")
    def stop(project: str):
        folder(project)
        job = actions.current(project)
        if job is None:
            raise HTTPException(404, "Nothing is running")
        job.stop()
        return job.view()

    return actions
