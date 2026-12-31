"""Signing in to a provider of models, from Settings (ADR 0025).

pi signs in and keeps the credential in its own file, the one that pi in a
terminal uses. Here its questions become a form of the page and the answers go
back to pi. What is entered is not kept, not logged and not part of any state
that can be read again.
"""

from __future__ import annotations

import json
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from . import pi

MINUTES = 15
OPTIONS = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
KINDS = ("oauth", "api_key")


def _process(program: Path, folder: str):
    extension = str(pi.package() / "extensions/signin.ts")
    return pi._Process(
        pi.Choice(program, "", ""),
        ["-e", extension, "--no-session"],
        mh="mh",
        folder=folder,
    )


def _event(record: dict) -> dict[str, Any] | None:
    """A notice of signin.ts. Other notices of pi are not for this form."""
    if (record.get("type"), record.get("method")) != ("extension_ui_request", "notify"):
        return None
    try:
        found = json.loads(str(record.get("message")))
    except ValueError:
        return None
    return found if isinstance(found, dict) and "type" in found else None


def providers(program: Path) -> list[dict]:
    """Who can be signed in to, and how, in pi's order."""
    with (
        tempfile.TemporaryDirectory() as folder,
        _process(program, folder) as process,
    ):
        process.send(id="order", type="prompt", message="/signin-providers")
        limit = time.monotonic() + 60
        while time.monotonic() < limit:
            found = _event(process.read(0.2) or {})
            if found and found["type"] == "end":
                if "providers" not in found:
                    raise pi.PiError(str(found.get("failed"))[:600])
                return found["providers"]
    raise pi.PiError("pi does not answer.")


class SignIn:
    """One sign-in at a time."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.state = "none"  # none, running, done, failed, cancelled
        self.provider = ""
        self.said: list[dict] = []
        self.reason = ""
        self.question: dict[str, Any] | None = None
        self.answers: list[tuple[str, str | None]] = []
        self.stop = threading.Event()

    def view(self) -> dict[str, Any]:
        with self.lock:
            return {
                "state": self.state,
                "provider": self.provider,
                "said": list(self.said),
                "question": self.question,
                "reason": self.reason,
            }

    def start(self, program: Path, provider: str, kind: str) -> None:
        if not OPTIONS.match(provider) or kind not in KINDS:
            raise ValueError("Unknown sign-in")
        with self.lock:
            if self.state == "running":
                raise ValueError("A sign-in is running. Finish or cancel it first.")
            self.state, self.provider, self.reason = "running", provider, ""
            self.said, self.answers, self.question = [], [], None
            self.stop = threading.Event()
        threading.Thread(
            target=self._run, args=(program, provider, kind, self.stop), daemon=True
        ).start()

    def answer(self, key: str, value: str) -> None:
        with self.lock:
            asked = self.question
            if self.state != "running" or not asked or asked["id"] != key:
                raise ValueError("This question is no longer open.")
            if asked["type"] == "select" and value not in asked["options"]:
                raise ValueError("Choose one of the answers.")
            self.question = None
            self.answers.append((key, value))

    def cancel(self) -> None:
        self.stop.set()

    def _run(self, program, provider, kind, stop) -> None:
        state, reason = "failed", ""
        try:
            with (
                tempfile.TemporaryDirectory() as folder,
                _process(program, folder) as process,
            ):
                message = f"/signin {provider} {kind}"
                process.send(id="order", type="prompt", message=message)
                state, reason = self._follow(process, stop)
        except (OSError, ValueError) as exc:
            reason = str(exc)[:600]
        finally:
            with self.lock:
                self.state, self.reason, self.question = state, reason, None
                self.answers = []

    def _follow(self, process, stop) -> tuple[str, str]:
        limit = time.monotonic() + MINUTES * 60
        while not stop.is_set():
            if time.monotonic() > limit:
                return "failed", f"Nothing was entered for {MINUTES} minutes."
            with self.lock:
                given, self.answers = self.answers, []
            for key, value in given:
                process.send(type="extension_ui_response", id=key, value=value)
            record = process.read(0.2)
            if record is None:
                continue
            if event := _event(record):
                if event["type"] == "end":
                    if event.get("done"):
                        return "done", ""
                    return "failed", str(event.get("failed"))[:600]
                with self.lock:
                    if event["type"] == "closed":
                        self.question = None
                    else:
                        self.said = [*self.said, _shown(event)][-20:]
            elif record.get("method") in ("input", "select"):
                asked = json.loads(str(record.get("title")))
                with self.lock:
                    self.question = {
                        "id": str(record["id"]),
                        "type": str(asked["type"]),
                        "message": str(asked["message"])[:600],
                        "placeholder": str(asked.get("placeholder") or "")[:200],
                        "options": [str(o) for o in record.get("options") or []],
                    }
        return "cancelled", ""


def _shown(event: dict) -> dict[str, str]:
    """What the page shows: words, a code to enter, and a web address."""
    links = event.get("links") or [{}]
    url = str(
        event.get("url") or event.get("verificationUri") or links[0].get("url") or ""
    )
    return {
        "text": str(event.get("message") or event.get("instructions") or "")[:600],
        "code": str(event.get("userCode") or "")[:80],
        "url": url if url.startswith("https://") else "",
    }
