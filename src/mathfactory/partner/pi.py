"""Driving pi, the agent program, with the package pi.math (ADR 0022).

pi runs in its RPC mode: one process, orders and answers as lines of JSON. It
works in the folder it is given, which is a copy (workshop.py), never the
mathematician's own. The rules are pi.math's and MathHarness's; what they put
to the person comes here as a question and goes to the page. Math Factory
reads and stores no key: pi has the person's own sign-in.

pi itself runs with the rights of the account. The programs it starts run in a
sandbox of the operating system, which pi.math puts up and tries (ADR 0026).
Where there is none, `fence` says why, and pi.math asks before each program.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import select
import shutil
import signal
import subprocess
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .. import doctor

# Set by `mathfactory open`: what Settings say about pi, read afresh each time.
configured: Callable[..., Choice | None] | None = None

NODE = (22, 19)
# One line of pi holds at most what a tool gave back; more is not pi.
LINE = 32 * 1024 * 1024
STEPS = 300
# Variables that would point pi, or the Git it starts, at another folder.
ELSEWHERE = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY")
# With these set, Claude Code would use and bill a key instead of the plan.
KEYS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL")
BRIDGE = "claude-bridge"  # the provider that pi-claude-bridge adds
# Set by the window: the pi it brings along, and the program that runs it.
WINDOW, WINDOW_NODE = "MF_WINDOW_PI", "MF_WINDOW_NODE"
# Read by pi.math (lib/fence.js): further folders a fenced program may read.
READ = "PI_MATH_READ"
AGAIN = 60  # seconds after which a sandbox that was not there is looked for again
# pi's own instructions are for a coding agent. A question gets this instead;
# pi adds the name of the model and of the empty folder it starts in.
ANSWERING = "You answer a mathematician's question from the text you are given."


class PiError(ValueError):
    """pi cannot be used as asked. The text is for the person."""


@dataclass(frozen=True)
class Choice:
    """What the person chose at setup. There is no default model."""

    program: str | Path
    provider: str
    model: str
    minutes: int = 10
    # The one further extension the person may switch on (settings.py).
    extension: Path | None = None

    @property
    def name(self) -> str:
        return f"{self.provider}/{self.model}"


@dataclass(frozen=True)
class Question:
    id: str
    title: str
    options: list[str]


@dataclass
class Result:
    # complete, truncated, cancelled, timeout or failed
    state: str = "failed"
    text: str = ""
    reason: str = ""
    steps: list[dict] = field(default_factory=list)
    # What pi counted: answers of the model, and their price as pi knows it.
    turns: int = 0
    usd: float = 0.0


CHOOSE = (
    "Choose pi's model in Settings first. No model is chosen beforehand, and "
    "without one the Partner cannot answer or work."
)


def chosen(provider: str = "", model: str = "") -> Choice:
    """The model of Settings, or the one named, with the pi that runs it."""
    found = configured(provider, model) if configured else None
    if found is None:
        raise PiError(CHOOSE)
    return found


def package() -> Path:
    """pi.math: beside the installed program, or in the checkout."""
    here = Path(__file__).resolve()
    for folder in (here.parents[1] / "pi-math", here.parents[3] / "pi-math"):
        if (folder / "extensions/math.ts").is_file():
            return folder
    raise PiError("The package pi.math is missing from this installation.")


def windows(program: str | Path) -> bool:
    """Whether this is the pi that the window brought along."""
    return bool(os.environ.get(WINDOW)) and str(program) == os.environ[WINDOW]


def environment(
    program: str | Path, mh: str | Path, provider: str = ""
) -> dict[str, str]:
    """The person's own environment, with this `mh` and pi's folder first."""
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("MF_")
        and name not in ELSEWHERE
        and not (provider == BRIDGE and name in KEYS)
    }
    if windows(program):
        env[WINDOW_NODE] = os.environ.get(WINDOW_NODE, "")
    folders = [str(Path(p).parent) for p in (mh, program) if Path(p).is_absolute()]
    env["PATH"] = os.pathsep.join([*folders, env.get("PATH", os.defpath)])
    env["MH_BIN"] = str(mh)
    # `mh` then refuses to sign, answer or accept, whoever starts it.
    env["MH_HEADLESS"] = "1"
    env["PI_SKIP_VERSION_CHECK"] = "1"
    return env


def _node(program: str | Path) -> tuple[str | None, dict[str, str]]:
    """The Node on which this pi runs, and the variables it needs."""
    env = environment(program, "mh")
    if windows(program):
        return env[WINDOW_NODE], {**env, "ELECTRON_RUN_AS_NODE": "1"}
    return shutil.which("node", path=env["PATH"]), env


@dataclass(frozen=True)
class Fence:
    """Whether what pi starts is kept in, and if not, why."""

    up: bool
    why: str = ""


_fences: dict[str, tuple[float, Fence]] = {}


def forget() -> None:
    """The next look at the sandbox tries it again."""
    _fences.clear()


def fence(program: str | Path) -> Fence:
    """Puts the sandbox up around an empty folder and takes it down again. For
    the person to read beforehand: in an order pi.math tries it by itself."""
    at, found = _fences.get(str(program), (0.0, None))
    if found and (found.up or time.monotonic() - at < AGAIN):
        return found
    node, env = _node(program)
    said = None
    if node:
        # In front of the window's own program: it finds sandbox-runtime there.
        script = str(package() / "lib/fence-check.mjs")
        said = doctor.version([node, script, str(program)], env)
    try:
        told = json.loads(said or "")
        found = Fence(told["up"] is True, str(told.get("why") or ""))
    except (ValueError, KeyError, TypeError):
        found = Fence(False, "It could not be tried.")
    _fences[str(program)] = (time.monotonic(), found)
    return found


def versions(program: str | Path) -> str:
    """The versions of pi and of the Node it runs on. Says what is missing."""
    env = environment(program, "mh")
    node, run = _node(program)
    found = doctor.version([node, "--version"], run) if node else None
    number = re.match(r"v(\d+)\.(\d+)", found or "")
    if not number or (int(number[1]), int(number[2])) < NODE:
        raise PiError(
            f"pi needs Node.js {NODE[0]}.{NODE[1]} or later; "
            + (f"found {found}." if found else "Node.js was not found.")
        )
    said = doctor.version([str(program), "--version"], env)
    if said is None:
        raise PiError(f"{program} did not answer --version.")
    return f"pi {said}, Node {found}"


class _Process:
    """One pi. It ends with the block that opened it."""

    def __init__(self, choice, arguments, *, mh, folder, read=()):
        self.errors = tempfile.TemporaryFile()  # noqa: SIM115 - closed in __exit__
        # Only pi.math, and the extension switched on in Settings: others of the
        # person's own pi bring tools whose questions this program does not know.
        more = ["-e", str(choice.extension)] if choice.extension else []
        command = [
            str(choice.program),
            *("--mode", "rpc", "--no-extensions", "--no-mcp"),
            *("-e", str(package()), *more, "--no-approve"),
            *arguments,
        ]
        try:
            self.child = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=self.errors,
                cwd=folder,
                env={
                    **environment(choice.program, mh, choice.provider),
                    READ: os.pathsep.join(map(str, read)),
                },
                start_new_session=True,
            )
        except OSError as exc:
            self.errors.close()
            raise PiError(f"pi does not start: {exc.strerror}") from exc
        assert self.child.stdin and self.child.stdout
        self.stdin, self.stdout = self.child.stdin, self.child.stdout
        self.pending = bytearray()
        self.searched = 0
        self.count = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        with contextlib.suppress(OSError):
            self.stdin.close()
        try:
            self.child.wait(timeout=0 if exc[0] else 1)
        except subprocess.TimeoutExpired:
            pass
        with contextlib.suppress(ProcessLookupError):
            os.killpg(self.child.pid, signal.SIGKILL)
        self.child.wait()
        self.stdout.close()
        self.errors.close()

    def said(self) -> str:
        """The end of what pi wrote on its error output."""
        self.errors.seek(0)
        lines = self.errors.read()[-4000:].decode("utf-8", "replace").splitlines()
        return " · ".join([s.strip() for s in lines if s.strip()][-4:])[-600:]

    def send(self, **record):
        try:
            self.stdin.write(json.dumps(record).encode() + b"\n")
            self.stdin.flush()
        except OSError as exc:
            raise self.ended() from exc

    def ended(self) -> PiError:
        said = self.said()
        return PiError("pi ended before it was done" + (f": {said}" if said else "."))

    def read(self, wait: float) -> dict | None:
        """The next record, or None when none came within `wait` seconds."""
        limit = time.monotonic() + wait
        while (end := self.pending.find(b"\n", self.searched)) < 0:
            self.searched = len(self.pending)
            left = limit - time.monotonic()
            if left <= 0 or not select.select([self.stdout], [], [], left)[0]:
                return None
            part = os.read(self.stdout.fileno(), 65536)
            if not part:
                raise self.ended()
            self.pending += part
            if len(self.pending) > LINE:
                raise PiError("pi sent a line that is too long.")
        line = bytes(self.pending[:end])
        del self.pending[: end + 1]
        self.searched = 0
        try:
            record = json.loads(line)
        except ValueError as exc:
            raise PiError("pi gave an answer that cannot be read.") from exc
        if not isinstance(record, dict):
            raise PiError("pi gave an answer that cannot be read.")
        return record

    def call(self, kind: str, *, cancelled=lambda: False, wait: float = 60) -> dict:
        """A command that pi answers at once."""
        self.count += 1
        key = f"call-{self.count}"
        self.send(id=key, type=kind)
        limit = time.monotonic() + wait
        while time.monotonic() < limit:
            if cancelled():
                raise InterruptedError
            record = self.read(0.2)
            if record is None:
                continue
            if record.get("type") == "response" and record.get("id") == key:
                if not record.get("success"):
                    raise PiError(str(record.get("error") or "pi refused.")[:600])
                return record.get("data") or {}
            self.close_question(record)
        raise PiError("pi does not answer.")

    def close_question(self, record):
        """A question that is not a choice, or that comes too late."""
        if record.get("type") == "extension_ui_request" and record.get("method") in (
            "select",
            "confirm",
            "input",
            "editor",
        ):
            self.send(type="extension_ui_response", id=record["id"], cancelled=True)


def _offered(process, **options) -> list[dict]:
    rows = process.call("get_available_models", **options).get("models") or []
    return [
        {
            "provider": str(row["provider"]),
            "id": str(row["id"]),
            "name": str(row.get("name") or row["id"]),
        }
        for row in rows
    ]


def models(program: str | Path, extension: Path | None = None) -> list[dict]:
    """The models pi offers with the person's sign-ins, in pi's order. No
    model is asked anything."""
    with (
        tempfile.TemporaryDirectory() as folder,
        _Process(
            Choice(program, "", "", extension=extension),
            ["--no-session"],
            mh="mh",
            folder=folder,
        ) as p,
    ):
        return _offered(p)


def _step(record: dict, arguments: dict) -> dict:
    """What a tool did, in one line."""
    given = arguments.get(record.get("toolCallId"), {})
    what = given.get("command") or given.get("path") or given.get("query")
    if what is None:
        what = given.get("id") or ""
    said = ""
    if record.get("isError"):
        parts = (record.get("result") or {}).get("content") or []
        said = " ".join(str(p.get("text", "")) for p in parts).strip()[:400]
    return {
        "tool": str(record.get("toolName") or ""),
        "what": str(what)[:400],
        "refused": bool(record.get("isError")),
        "said": said,
    }


def order(
    choice: Choice,
    message: str,
    *,
    mh: str | Path,
    folder: Path,
    sessions: Path,
    ask: Callable[[Question], str | None],
    cancelled: Callable[[], bool],
    seconds: float,
    place: str = "",
    read: Sequence[str | Path] = (),
    show: Callable[[Result], None] = lambda result: None,
) -> Result:
    """One order in `folder`, to its end. The conversation goes on where the
    last order in this folder left it. `place` tells the model where it works,
    and `read` names folders outside that a fenced program may read.
    The clock stands still while a question is open."""
    arguments = ["--session-dir", str(sessions), "--continue"]
    if place:
        arguments += ["--append-system-prompt", place]
    return _run(
        *(choice, arguments, message, mh, folder),
        *(ask, cancelled, seconds, show, read),
    )


def answer(
    choice: Choice,
    text: str,
    *,
    cancelled: Callable[[], bool],
    seconds: float = 300,
    show: Callable[[Result], None] = lambda result: None,
) -> Result:
    """An answer to exactly this text: no tool, no file, no memory of earlier
    questions, in an empty folder."""
    alone = ("--no-session", "--no-tools", "--no-skills", "--no-context-files")
    arguments = [*alone, "--system-prompt", ANSWERING]
    with tempfile.TemporaryDirectory() as folder:
        return _run(
            *(choice, arguments, text, "mh", Path(folder)),
            *(lambda question: None, cancelled, seconds, show),
        )


def referee(
    choice: Choice,
    packet: str,
    *,
    mh: str | Path,
    folder: Path,
    seconds: float,
    cancelled: Callable[[], bool] = lambda: False,
) -> Result:
    """A blind review of the packet, in a copy (blind.py). The reviewer reads
    files and computes in the sandbox, where nothing in the copy can be written.
    Whatever pi.math would ask is refused, without a sandbox also Python: nobody
    is asked in the middle of a review."""
    arguments = ["--no-session", "--no-context-files", "--no-skills"]
    arguments += ["--tools", "read,bash", "--math-frozen"]
    return _run(
        *(choice, arguments, packet, mh, folder),
        *(lambda question: None, cancelled, seconds, lambda result: None),
    )


def _run(
    choice, arguments, message, mh, folder, ask, cancelled, seconds, show, read=()
) -> Result:
    """pi, once, to its end. A failure is a result, not an exception."""
    result = Result()
    chosen = ["--provider", choice.provider, "--model", choice.model]
    try:
        with _Process(
            choice, [*arguments, *chosen], mh=mh, folder=folder, read=read
        ) as process:
            _agree(process, choice, cancelled)
            process.send(id="order", type="prompt", message=message)
            _follow(process, result, ask, cancelled, seconds, show)
    except InterruptedError:
        result.state = "cancelled"
    except PiError as exc:
        result.state, result.reason = "failed", str(exc)
    return result


def _agree(process, choice, cancelled):
    """The model is exactly the one the person chose, or nothing is sent. pi
    itself would go on with another name or another model."""
    name = choice.name
    offered = _offered(process, cancelled=cancelled)
    if not any(
        (m["provider"], m["id"]) == (choice.provider, choice.model) for m in offered
    ):
        raise PiError(
            f"pi does not offer the model {name} now. Sign in again or "
            "choose another model in Settings."
        )
    now = process.call("get_state", cancelled=cancelled).get("model") or {}
    if (now.get("provider"), now.get("id")) != (choice.provider, choice.model):
        raise PiError(f"pi would not use the chosen model {name}. Nothing was sent.")


def _follow(process, result, ask, cancelled, seconds, show):
    finished: list[str] = []
    current = ""
    arguments: dict = {}
    problem, cut = "", False
    limit = time.monotonic() + seconds

    def text():
        parts = [*finished, current.strip()]
        result.text = "\n\n".join(p for p in parts if p)
        show(result)

    while True:
        if cancelled() or time.monotonic() > limit:
            state = "cancelled" if cancelled() else "timeout"
            _wind_down(process)
            result.state = state
            return
        record = process.read(0.2)
        if record is None:
            continue
        kind = record.get("type")
        if kind == "extension_ui_request" and record.get("method") == "select":
            asked = time.monotonic()
            options = [str(o) for o in record.get("options") or []]
            value = ask(Question(str(record["id"]), str(record.get("title")), options))
            limit += time.monotonic() - asked
            answer = {"value": value} if value in options else {"cancelled": True}
            process.send(type="extension_ui_response", id=record["id"], **answer)
        elif kind == "extension_ui_request":
            process.close_question(record)
        elif kind == "message_update":
            event = record.get("assistantMessageEvent") or {}
            if event.get("type") == "text_delta":
                current += str(event.get("delta") or "")
                text()
        elif kind == "message_end":
            said = record.get("message") or {}
            if said.get("role") != "assistant":
                continue
            result.turns += 1
            cost = (said.get("usage") or {}).get("cost") or {}
            result.usd += float(cost.get("total") or 0)
            finished.append(
                "".join(
                    str(p.get("text") or "")
                    for p in said.get("content") or []
                    if p.get("type") == "text"
                ).strip()
            )
            current = ""
            cut = said.get("stopReason") == "length"
            failed = said.get("stopReason") == "error"
            problem = (
                str(said.get("errorMessage") or "The model did not answer.")
                if failed
                else ""
            )
            text()
        elif kind == "tool_execution_start":
            arguments[record.get("toolCallId")] = record.get("args") or {}
        elif kind == "tool_execution_end":
            if len(result.steps) < STEPS:
                result.steps.append(_step(record, arguments))
            show(result)
        elif kind == "response" and record.get("id") == "order":
            if not record.get("success"):
                raise PiError(str(record.get("error") or "pi refused.")[:600])
        elif kind == "agent_settled":
            if problem:
                raise PiError(problem[:600])
            result.state = "truncated" if cut else "complete"
            return


def _wind_down(process):
    """Asks pi to stop, so that it ends the programs it started, and waits a
    moment. What does not listen is ended with the process."""
    with contextlib.suppress(PiError):
        process.send(type="abort")
        limit = time.monotonic() + 3
        while time.monotonic() < limit:
            record = process.read(0.2)
            if record is None:
                continue
            if record.get("type") == "agent_settled":
                return
            process.close_question(record)
