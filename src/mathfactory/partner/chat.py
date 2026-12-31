"""Private, per-project conversations. Model replies cannot authorize research operations."""

import fcntl
import hmac
import json
import sqlite3
import threading
import time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .. import work
from ..basics import digest, encode, now
from . import context, pi

Id = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
Role = Literal["Research Partner", "Skeptic", "Formalizer"]
LONGEST = 32768  # characters of an answer
PATIENCE = 0.4  # seconds between two writes of a growing answer


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: Id
    thread: Id
    consent: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")] | None = None
    project_context: bool = True
    knowledge: bool = False
    role: Role = "Research Partner"
    ref: str | None = None
    question: Annotated[str, Field(min_length=1, max_length=1500)]
    quote: Annotated[str, Field(max_length=400)] = ""


class Chat:
    """What a conversation does. `repository.Repository` gives it the project:
    its name, its folder, and the version that is open now."""

    project: str
    base: str
    tree: str
    dirty = False
    # Set by submit for a running turn.
    worker: threading.Thread

    def open_store(self, folder, controller):
        """One reply runs at a time, across all projects of a session. Each
        project has its own records, in its data folder."""
        self.controller = controller or self
        if controller:
            self.lock = controller.lock
            self.stop = controller.stop
        else:
            self.lock = threading.RLock()
            self.stop = threading.Event()
            self.active = None
        self.owner = (folder / "partner.lock").open("a")
        fcntl.flock(self.owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        (folder / "partner.sqlite").touch(mode=0o600)
        for name in ("partner.lock", "partner.sqlite"):
            (folder / name).chmod(0o600)
        self.db = sqlite3.connect(folder / "partner.sqlite", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self.db:
            work.initialize(self.db)
            self.db.execute("""CREATE TABLE IF NOT EXISTS turns(
             id TEXT PRIMARY KEY, project TEXT, revision TEXT, thread TEXT, role TEXT,
             ref TEXT, quote TEXT, question TEXT, answer TEXT, state TEXT, created TEXT,
             saved INTEGER, prompt TEXT, provenance TEXT)""")
            self.db.execute(
                "UPDATE turns SET state='interrupted' WHERE state='running'"
            )

    def fresh(self):
        """Read the project again if it changed since it was read."""
        raise NotImplementedError

    def load(self, snapshot):
        self.snapshot = snapshot
        self.docs = {
            n["id"]: {
                k: n[k] or "" for k in ("title", "statement", "proof", "status_text")
            }
            for n in snapshot["nodes"]
        }
        self.name = snapshot["name"]
        return snapshot

    def turns(self, *, with_context=False):
        with self.lock:
            rows = []
            # Earlier versions stay visible. Each turn says which one it was
            # made on.
            for record in self.db.execute(
                """SELECT id,thread,role,ref,quote,question,answer,state,created,saved,
                provenance,revision FROM turns WHERE project=? ORDER BY rowid""",
                (self.project,),
            ):
                row = dict(record)
                info = json.loads(row.pop("provenance"))
                # Answers made before ADR 0025 came from other programs.
                row["provider"] = info.get("provider", "local")
                row["model"] = info.get("model") if row["provider"] == "pi" else None
                row["reason"] = info.get("reason", "")
                # Made on another version of the project than the one open now.
                row["earlier"] = row.pop("revision") != self.tree
                if row["earlier"]:
                    row["commit"] = info.get("base")
                if "work" in info:
                    row["work"] = info["work"]
                if with_context:
                    row["sources"] = info.get("sources", [])
                    row["edges"] = info.get("edges")
                rows.append(row)
            return rows

    def preview(self, turn):
        with self.lock:
            if turn.ref is not None and turn.ref not in self.docs:
                raise ValueError("Unknown statement")
            if not turn.question.strip() or (turn.quote and not turn.ref):
                raise ValueError("Missing message or source")
            self.fresh()
            if turn.knowledge and not turn.ref:
                raise ValueError("Attach a statement to include private Knowledge")
            return context.build(self, turn)

    def submit(self, turn, secret=None):
        with self.lock, self.db:
            if self.controller.active:
                raise ValueError("Another reply is running")
            prompt, previous, sources, edges = self.preview(turn)
            chosen = pi.chosen()
            if secret is None or not hmac.compare_digest(
                turn.consent or "", self.confirmation(turn, prompt, secret)
            ):
                raise ValueError("Review and confirm this external prompt first")
            identity = {
                "provider": "pi",
                "model": chosen.name,
                "sources": sources,
                "context_version": 2,
                "edges": edges,
                "revision": self.tree,
                "base": self.base,
                "uncommitted": self.dirty,
                "history": [r["id"] for r in previous],
                "prompt": digest(prompt.encode()),
            }
            try:
                self.db.execute(
                    "INSERT INTO turns VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        turn.id,
                        self.project,
                        self.tree,
                        turn.thread,
                        turn.role,
                        turn.ref,
                        turn.quote,
                        turn.question,
                        "",
                        "running",
                        now(),
                        0,
                        prompt,
                        json.dumps(identity),
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("Duplicate turn") from exc
            self.stop.clear()
            self.controller.active = (self.project, turn.id)
            self.controller.worker = threading.Thread(
                target=self._reply, args=(turn.id, prompt, chosen), daemon=True
            )
            self.controller.worker.start()

    def confirmation(self, turn, prompt, secret):
        """Binds a yes to this text and this model, and to nothing else."""
        chosen = pi.chosen()
        parts = [
            self.project,
            self.tree,
            turn.model_dump(exclude={"consent"}),
            prompt,
            [str(chosen.program), chosen.name, str(chosen.extension or "")],
        ]
        return hmac.digest(secret, encode(parts), "sha256").hex()

    def _reply(self, key, prompt, chosen):
        written = 0.0
        result = pi.Result()

        def store(found, state):
            with self.lock, self.db:
                text = found.text[:LONGEST]
                self.db.execute(
                    "UPDATE turns SET answer=?, state=? WHERE id=?", (text, state, key)
                )

        def show(found):
            nonlocal written
            if time.monotonic() - written > PATIENCE:
                written = time.monotonic()
                store(found, "running")

        try:
            result = pi.answer(chosen, prompt, cancelled=self.stop.is_set, show=show)
            if len(result.text) > LONGEST:
                result.state = "truncated"
            if result.state == "complete" and not result.text.strip():
                result.state, result.reason = "failed", "The model gave no answer."
        except (OSError, ValueError, TypeError, KeyError) as exc:
            result.state = "failed"
            result.reason = str(exc)[:600] or type(exc).__name__
        finally:
            with self.lock:
                if self.stop.is_set():
                    result.state = "cancelled"
                if result.reason:
                    with self.db:
                        self.db.execute(
                            "UPDATE turns SET provenance="
                            "json_set(provenance,'$.reason',?) WHERE id=?",
                            (result.reason, key),
                        )
                store(result, result.state)
                self.controller.active = None

    def cancel(self, key):
        with self.lock:
            if (self.project, key) != self.controller.active:
                raise ValueError("Turn is no longer active")
            self.stop.set()

    def save(self, key):
        with self.lock, self.db:
            changed = self.db.execute(
                "UPDATE turns SET saved=1 WHERE id=? AND project=?"
                " AND state IN ('complete','truncated') AND length(answer)>0",
                (key, self.project),
            )
            if not changed.rowcount:
                raise ValueError("No finished draft to save")
