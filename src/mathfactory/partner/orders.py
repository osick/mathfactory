"""Orders to the Partner in a project opened by its folder (ADR 0022).

A question is answered from what is sent (chat.py). An order is work: pi runs
in a copy of the project (pi.py, workshop.py), its questions go to the page,
and what it changed is a proposal that the person keeps or discards. Both are
turns of the same conversation and are kept in the same private store.

Work is off in each project until the person switches it on.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from ..basics import now
from ..harness import HarnessAdapter, HarnessError
from . import pi
from .chat import Id
from .repository import Repository
from .workshop import Copy

# Put to the model with every order, after pi's own instructions.
PLACE = (
    "You work in a copy of the mathematician's project, made for this conversation. "
    "Do not commit and do not push: when you are done, they look at what changed in "
    "the files and keep it or discard it. "
)
LEAN = (
    "Lean's packages are there, already built and read-only: `lake build` and `mh "
    "verify` work, `lake update` and `lake exe cache get` do not. "
)
NO_LEAN = (
    "Lean's packages are not built in this project, so do not build Lean here; say "
    "what would have to be checked. "
)
RECORDS = (
    "Machine checks that you run are for your own work: their records are not kept, "
    "and the mathematician runs them again. "
)
REPORT = (
    "End with a short report: what you wrote, what is only claimed, and what is "
    "missing."
)
PATIENCE = 0.4  # seconds between two writes of a growing answer


class Order(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: Id
    thread: Id
    question: Annotated[str, Field(min_length=1, max_length=4000)]
    ref: str | None = None
    quote: Annotated[str, Field(max_length=400)] = ""


class Switch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    on: bool


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    turn: Id
    question: Annotated[str, Field(max_length=200)]
    option: Annotated[int, Field(ge=0, le=20)]


class Conversation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    thread: Id


class Keep(Conversation):
    seen: Annotated[str, Field(pattern=r"^[a-f0-9]{40,64}$")]


class Orders:
    def __init__(self, scope: Repository):
        self.scope = scope
        self.asking: dict[str, Any] | None = None
        with scope.lock, scope.db:
            scope.db.execute(
                "CREATE TABLE IF NOT EXISTS working(project TEXT PRIMARY KEY, since TEXT)"
            )

    # --- The switch ---------------------------------------------------------

    def on(self) -> bool:
        with self.scope.lock:
            return bool(
                self.scope.db.execute(
                    "SELECT 1 FROM working WHERE project=?", (self.scope.project,)
                ).fetchone()
            )

    def switch(self, on: bool) -> None:
        with self.scope.lock, self.scope.db:
            self.scope.db.execute(
                "DELETE FROM working WHERE project=?", (self.scope.project,)
            )
            if on:
                self.scope.db.execute(
                    "INSERT INTO working VALUES(?,?)", (self.scope.project, now())
                )

    def state(self) -> dict[str, Any]:
        """Whether the Partner may work here, and with which model."""
        try:
            chosen = pi.chosen()
        except ValueError as exc:
            return {"on": self.on(), "model": "", "missing": str(exc)}
        fence = pi.fence(chosen.program)
        return {
            "on": self.on(),
            "model": chosen.name,
            "missing": "",
            "fence": {"up": fence.up, "why": fence.why},
        }

    # --- An order -----------------------------------------------------------

    def copy(self, thread: str) -> Copy:
        # `thread` was checked to be 32 hexadecimal digits: a name, not a path.
        return Copy(self.scope.path, self.scope.place / "copies" / thread)

    def submit(self, order: Order) -> None:
        scope = self.scope
        with scope.lock, scope.db:
            if scope.controller.active:
                raise ValueError("Another reply is running")
            if not self.on():
                raise ValueError("Working in this project is not switched on.")
            if not order.question.strip():
                raise ValueError("Missing message or source")
            chosen = pi.chosen()
            scope.fresh()
            if order.ref is not None and order.ref not in scope.docs:
                raise ValueError("Unknown statement")
            record = {
                "provider": "pi",
                "revision": scope.tree,
                "base": scope.base,
                "uncommitted": scope.dirty,
                "work": {
                    "model": chosen.name,
                    "minutes": chosen.minutes,
                    "steps": [],
                },
            }
            message = self._message(order)
            try:
                scope.db.execute(
                    "INSERT INTO turns VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        *(order.id, scope.project, scope.tree, order.thread),
                        *("Research Partner", order.ref, order.quote, order.question),
                        *("", "running", now(), 0, message, json.dumps(record)),
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("Duplicate turn") from exc
            scope.stop.clear()
            scope.controller.active = (scope.project, order.id)
            scope.controller.worker = threading.Thread(
                target=self._work, args=(order, chosen, message), daemon=True
            )
            scope.controller.worker.start()

    def _message(self, order: Order) -> str:
        parts = [order.question.strip()]
        if order.ref:
            node = next(n for n in self.scope.snapshot["nodes"] if n["id"] == order.ref)
            parts.append(
                f"This is about the statement `{order.ref}` ({node['title']})"
                + (f", in {node['file']}." if node.get("file") else ".")
            )
        if order.quote:
            parts.append(f"I marked these words in it: {order.quote}")
        return "\n\n".join(parts)

    def _work(self, order: Order, chosen: pi.Choice, message: str) -> None:
        scope = self.scope
        result = pi.Result()
        more: dict[str, Any] = {}
        written = 0.0

        def show(found: pi.Result) -> None:
            nonlocal written
            if time.monotonic() - written > PATIENCE:
                written = time.monotonic()
                self._store(order.id, "running", found, more)

        try:
            more["program"] = self._program(chosen)
            copy = self.copy(order.thread)
            copy.open()
            result = pi.order(
                chosen,
                message,
                mh=scope.mh,
                folder=copy.folder,
                sessions=copy.sessions,
                place=PLACE + (LEAN if copy.read else NO_LEAN) + RECORDS + REPORT,
                read=copy.read,
                ask=lambda question: self._ask(order.id, question),
                cancelled=scope.stop.is_set,
                seconds=chosen.minutes * 60,
                show=show,
            )
            if not copy.proposal()["changes"]:
                # Nothing to decide. The conversation can still go on.
                copy.clear()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            result.state = "failed"
            result.reason = result.reason or str(exc)[:600] or type(exc).__name__
        finally:
            with scope.lock:
                self.asking = None
                self._store(order.id, result.state, result, more)
                scope.controller.active = None

    def _program(self, chosen: pi.Choice) -> str:
        found = pi.versions(chosen.program).partition(",")[0]
        package = json.loads((pi.package() / "package.json").read_text())
        return f"{found} with pi.math {package['version']}"

    def _store(self, key, state, result: pi.Result, more) -> None:
        with self.scope.lock, self.scope.db:
            self._note(key, {"steps": result.steps, "reason": result.reason, **more})
            self.scope.db.execute(
                "UPDATE turns SET answer=?, state=? WHERE id=?",
                (result.text, state, key),
            )

    def _note(self, key: str, more: dict[str, Any]) -> None:
        (text,) = self.scope.db.execute(
            "SELECT provenance FROM turns WHERE id=?", (key,)
        ).fetchone()
        record = json.loads(text)
        record["work"].update(more)
        self.scope.db.execute(
            "UPDATE turns SET provenance=? WHERE id=?", (json.dumps(record), key)
        )

    # --- A question of pi.math ---------------------------------------------

    def _ask(self, turn: str, question: pi.Question) -> str | None:
        """Waits for the person, as long as it takes, or until Stop."""
        given = threading.Event()
        asking: dict[str, Any] = {
            "turn": turn,
            "question": question,
            "given": given,
            "value": None,
        }
        with self.scope.lock:
            self.asking = asking
        while not given.wait(0.1):
            if self.scope.stop.is_set():
                break
        with self.scope.lock:
            self.asking = None
            return asking["value"]

    def answer(self, answer: Answer) -> None:
        with self.scope.lock:
            asking = self.asking
            if (
                asking is None
                or asking["given"].is_set()
                or (asking["turn"], asking["question"].id)
                != (answer.turn, answer.question)
            ):
                raise ValueError("This question is no longer open.")
            if answer.option >= len(asking["question"].options):
                raise ValueError("Choose one of the answers.")
            asking["value"] = asking["question"].options[answer.option]
            asking["given"].set()

    # --- The conversation and its proposal ---------------------------------

    def rows(self, rows: list[dict]) -> list[dict]:
        """The turns, with the open question of an order and, at the last
        order of a conversation, whether a proposal waits there."""
        last = {row["thread"]: row for row in rows if row.get("work")}
        for row in rows:
            if row.get("work"):
                row["work"]["open"] = False
        for thread, row in last.items():
            row["work"]["open"] = row["state"] != "running" and self.copy(thread).exists
        with self.scope.lock:
            asking = self.asking
        if asking and not asking["given"].is_set():
            question = asking["question"]
            for row in rows:
                if row["id"] == asking["turn"]:
                    row["asks"] = {
                        "id": question.id,
                        "title": question.title,
                        "options": question.options,
                    }
        return rows

    def _idle(self, thread: str) -> Copy:
        """The copy of a conversation in which nothing runs."""
        active = self.scope.controller.active
        if active and active[0] == self.scope.project:
            running = self.scope.db.execute(
                "SELECT thread FROM turns WHERE id=?", (active[1],)
            ).fetchone()
            if running and running[0] == thread:
                raise ValueError("An order is still running in this conversation.")
        return self.copy(thread)

    def proposal(self, thread: str) -> dict[str, Any]:
        with self.scope.lock:
            copy = self._idle(thread)
            if not copy.exists:
                return {"exists": False}
            found = {"exists": True, **copy.proposal()}
            # What MathHarness says to the statements as they are in the copy.
            status, problem = {}, ""
            try:
                snapshot = HarnessAdapter(str(self.scope.mh)).snapshot(copy.folder)
                status = {n.get("file"): n["status_text"] for n in snapshot["nodes"]}
            except HarnessError as exc:
                problem = f"MathHarness cannot read the copy: {exc}"
            for change in found["changes"]:
                change["status"] = status.get(change["path"]) or ""
            return {**found, "problem": problem}

    def _decided(self, thread: str) -> list[dict]:
        """The orders of a conversation that no decision has closed yet."""
        rows = self.scope.db.execute(
            "SELECT id,provenance FROM turns WHERE project=? AND thread=? ORDER BY rowid",
            (self.scope.project, thread),
        ).fetchall()
        found = [{"id": r[0], **json.loads(r[1]).get("work", {})} for r in rows]
        closed = max(
            (i for i, w in enumerate(found) if w.get("kept") or w.get("discarded")),
            default=-1,
        )
        return [w for w in found[closed + 1 :] if w.get("model")]

    def keep(self, thread: str, seen: str) -> str:
        with self.scope.lock, self.scope.db:
            copy = self._idle(thread)
            orders = self._decided(thread)

            def each(name):
                values = [w[name] for w in orders if w.get(name)]
                return ", ".join(dict.fromkeys(values))

            commit = copy.keep(
                seen, {"program": each("program"), "model": each("model")}
            )
            if orders:
                self._note(orders[-1]["id"], {"kept": commit})
        # Made: a project that cannot be read now does not undo it.
        try:
            self.scope.fresh()
        except (ValueError, HarnessError):
            pass
        return commit

    def discard(self, thread: str) -> None:
        with self.scope.lock, self.scope.db:
            copy = self._idle(thread)
            if not copy.exists:
                raise ValueError("There is no copy of this conversation.")
            copy.discard()
            orders = self._decided(thread)
            if orders:
                self._note(orders[-1]["id"], {"discarded": True})


def order_routes(app, find, alone) -> None:
    """The routes, only for projects opened by their folder. `find` gives the
    orders of a project; `alone` runs a write while no `mh` command runs."""

    @app.get("/chat/working")
    def working(project: str):
        return find(project).state()

    @app.post("/chat/working")
    def switch(chosen: Switch, project: str):
        orders = find(project)
        orders.switch(chosen.on)
        return orders.state()

    @app.post("/chat/orders", status_code=202)
    def submit(order: Order, project: str):
        find(project).submit(order)
        return {"id": order.id}

    @app.post("/chat/orders/answer")
    def answer(given: Answer, project: str):
        find(project).answer(given)
        return {"id": given.turn}

    @app.post("/chat/proposal")
    def proposal(asked: Conversation, project: str):
        return find(project).proposal(asked.thread)

    @app.post("/chat/proposal/keep")
    def keep(chosen: Keep, project: str):
        orders = find(project)
        return {
            "commit": alone(project, lambda: orders.keep(chosen.thread, chosen.seen))
        }

    @app.post("/chat/proposal/discard")
    def discard(asked: Conversation, project: str):
        find(project).discard(asked.thread)
        return {"thread": asked.thread}
