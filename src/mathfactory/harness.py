"""Read the MathHarness CLI without inventing mathematical status.

Only configured, trusted local projects are admitted. This is not a sandbox.
No shell, model calls, verification execution, or project mutations.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter, ValidationError

from .snapshot import Action, Snapshot


def asked(problem: str) -> str:
    """PROBLEM.md without its headings and hints: empty for the template that
    `mh init` writes, so that nobody is asked to accept a blank question."""
    text = re.sub(r"<!--.*?(-->|\Z)", "", problem, flags=re.DOTALL)
    return re.sub(r"^ {0,3}#{1,6}([ \t].*)?$", "", text, flags=re.MULTILINE).strip()


class HarnessError(RuntimeError):
    """The upstream snapshot is unavailable or invalid."""


class HarnessAdapter:
    def __init__(self, executable: str = "mh", timeout: float = 20):
        self.executable = executable
        self.timeout = timeout

    def _read_json(self, project: Path, args: list[str]) -> Any:
        try:
            proc = subprocess.run(
                [self.executable, "-C", str(project), *args],
                cwd=project,
                shell=False,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                encoding="utf-8",
                timeout=self.timeout,
                check=False,
            )
        except (UnicodeError, OSError, subprocess.TimeoutExpired) as exc:
            raise HarnessError(
                f"MathHarness unavailable: {type(exc).__name__}"
            ) from exc
        if proc.returncode != 0:
            raise HarnessError(f"MathHarness returned exit code {proc.returncode}")
        try:
            data = json.loads(proc.stdout)
            json.dumps(data, allow_nan=False, ensure_ascii=False).encode()
            return data
        except (ValueError, RecursionError) as exc:
            raise HarnessError("MathHarness returned invalid JSON") from exc

    def snapshot(self, project: Path) -> dict[str, Any]:
        data = self._read_json(project, ["status", "--all", "--json"])
        try:
            Snapshot.model_validate(data)
        except ValidationError as exc:
            raise HarnessError("Invalid MathHarness snapshot") from exc
        return data

    def next_steps(self, project: Path) -> list[dict[str, Any]]:
        data = self._read_json(project, ["next", "--json"])
        try:
            TypeAdapter(list[Action]).validate_python(data, strict=True)
        except ValidationError as exc:
            raise HarnessError("Invalid MathHarness next-step response") from exc
        return data
