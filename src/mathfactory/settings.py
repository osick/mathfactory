"""The user's settings for an installed Math Factory (ADR 0019, ADR 0025).

One file, `settings.json` in the data folder, readable only by the user. It
names the model with which the Partner answers, works and reviews, and the
editor for "Open in editor". It never holds a secret.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

FILE = "settings.json"
PROVIDER = r"^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,79}$"
MODEL = r"^[A-Za-z0-9@~][A-Za-z0-9._:/@~+-]{0,199}$"
BRIDGE = "pi-claude-bridge"
# Each editor with the program it runs; its arguments are fixed in the window.
EDITORS = {
    "auto": None,
    "code": "code",
    "codium": "codium",
    "zed": "zed",
    "subl": "subl",
    "folder": None,
}


class Pi(BaseModel):
    """The agent program (ADR 0022, ADR 0025). The model has no default: it is
    empty until the person chooses one."""

    model_config = ConfigDict(extra="forbid")
    # Absolute; empty: the one in the window, or found on the PATH.
    command: str | None = Field(default=None, max_length=4096)
    provider: str | None = Field(default=None, pattern=PROVIDER)
    model: str | None = Field(default=None, pattern=MODEL)
    minutes: int = Field(default=10, ge=1, le=60)
    # Also load the extension that starts Claude Code with the person's plan.
    claude: bool = False


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1] = 1
    pi: Pi = Pi()
    editor: Literal["auto", "code", "codium", "zed", "subl", "folder"] = "auto"

    @model_validator(mode="before")
    @classmethod
    def earlier(cls, given):
        """Files written before ADR 0025 name Codex and Claude Code, which the
        app no longer starts."""
        if isinstance(given, dict):
            return {k: v for k, v in given.items() if k != "providers"}
        return given


def path(data: Path) -> Path:
    return data / FILE


def load(data: Path) -> Settings:
    """The saved settings, or the defaults when there are none. A file that
    cannot be read is reported, not replaced."""
    try:
        raw = path(data).read_text(encoding="utf-8")
    except FileNotFoundError:
        return Settings()
    try:
        return Settings.model_validate(json.loads(raw))
    except (ValueError, ValidationError) as exc:
        raise ValueError(f"The settings in {path(data)} cannot be read") from exc


def checked(settings: Settings) -> Settings:
    """Refuse a command that is not an executable file named pi."""
    if settings.pi.command:
        file = Path(settings.pi.command)
        if not file.is_absolute():
            raise ValueError("The pi command must be an absolute path")
        if file.name != "pi":
            raise ValueError("The pi command must be a program named pi")
        if not file.is_file() or not os.access(file, os.X_OK):
            raise ValueError(f"No program at {file}")
    return settings


def save(data: Path, settings: Settings) -> Settings:
    checked(settings)
    data.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = path(data)
    temporary = target.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as out:
        out.write(settings.model_dump_json(indent=2) + "\n")
    os.replace(temporary, target)
    return settings


def executable(settings: Settings) -> Path | None:
    """The pi that runs: the one named in Settings, else the one the window
    brought along, else the one on the PATH."""
    from .partner.pi import WINDOW

    if settings.pi.command:
        return Path(settings.pi.command)
    found = os.environ.get(WINDOW) or shutil.which("pi")
    return Path(found) if found and Path(found).is_absolute() else None


def bridge() -> Path | None:
    """The extension for a Claude plan, where `pi install` puts it. The person
    installs it; the app does not bring it along (ADR 0025)."""
    home = os.environ.get("PI_CODING_AGENT_DIR") or "~/.pi/agent"
    folder = Path(home).expanduser() / "npm/node_modules" / BRIDGE
    return folder if (folder / "package.json").is_file() else None


def choice(settings: Settings, provider: str = "", model: str = ""):
    """pi with a model: the one given, or the one chosen in Settings. None when
    pi or the model is missing."""
    from .partner.pi import Choice

    program = executable(settings)
    if not (provider and model):
        provider, model = settings.pi.provider or "", settings.pi.model or ""
    if not (program and provider and model):
        return None
    extension = bridge() if settings.pi.claude else None
    return Choice(program, provider, model, settings.pi.minutes, extension)


def resolver(data: Path):
    """For the Partner and the reviews: pi and a model, read afresh each time,
    so a change applies to the next message."""

    def configured(provider: str = "", model: str = ""):
        try:
            return choice(checked(load(data)), provider, model)
        except ValueError:
            return None

    return configured


def overview(data: Path) -> dict:
    """The settings with what was found on this computer, for the page."""
    from .partner.pi import WINDOW

    settings = load(data)
    return {
        "settings": settings.model_dump(),
        "pi": {
            "found": str(executable(Settings()) or ""),
            "window": bool(os.environ.get(WINDOW)),
            "bridge": str(bridge() or ""),
        },
        "editors": {
            key: bool(program and shutil.which(program))
            for key, program in EDITORS.items()
            if program
        },
        "data": str(data),
        "data_from_environment": bool(os.environ.get("MF_DATA")),
    }
