"""The local installation: where its data lives, which projects were opened,
which MathHarness is used and how the browser is reached. See ADR 0015."""

from __future__ import annotations

import hashlib
import html
import json
import os
import platform
import re
import shutil
import tomllib
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

APP = "mathfactory"
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")


def data_home(
    env: Mapping[str, str] | None = None,
    system: str | None = None,
    home: Path | None = None,
) -> Path:
    """The folder for local data. MF_DATA overrides the platform's convention."""
    env = os.environ if env is None else env
    system = system or platform.system()
    home = home or Path.home()
    if env.get("MF_DATA"):
        return Path(env["MF_DATA"]).expanduser()
    if system == "Darwin":
        return home / "Library" / "Application Support" / APP
    if system == "Windows":
        return Path(env.get("APPDATA") or home / "AppData" / "Roaming") / APP
    # XDG: a relative value is invalid and is ignored.
    base = env.get("XDG_DATA_HOME", "")
    return (Path(base) if Path(base).is_absolute() else home / ".local/share") / APP


def wsl(release: Path = Path("/proc/sys/kernel/osrelease")) -> bool:
    """Linux inside the Windows Subsystem for Linux."""
    try:
        return "microsoft" in release.read_text().lower()
    except OSError:
        return False


def platform_name(system: str | None = None, inside_wsl: bool | None = None) -> str:
    system = system or platform.system()
    if system == "Linux":
        return "WSL2" if (wsl() if inside_wsl is None else inside_wsl) else "Linux"
    return {"Darwin": "macOS"}.get(system, system)


def settings(repository: Path) -> dict:
    """The project's mh.toml. A project without one is not a MathHarness project."""
    path = repository / "mh.toml"
    if not path.is_file():
        raise ValueError(f"Not a MathHarness project (no mh.toml): {repository}")
    try:
        return tomllib.loads(path.read_text())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Unreadable mh.toml in {repository}: {exc}") from exc


def project_id(repository: Path, taken: set[str]) -> str:
    """A short, address-safe name: the project's name, else its folder's."""
    try:
        name = str(settings(repository).get("name") or "")
    except ValueError:
        name = ""
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", name or repository.name).strip("-_")[:56]
    slug = slug if slug and ID.fullmatch(slug) else "project"
    candidate, n = slug, 1
    while candidate in taken:
        n += 1
        candidate = f"{slug}-{n}"
    taken.add(candidate)
    return candidate


def folder(data: Path, repository: Path) -> Path:
    """One folder per project, keyed by its absolute path."""
    key = hashlib.sha256(str(repository).encode()).hexdigest()[:12]
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", repository.name).strip("-_")[:40]
    return data / "projects" / f"{name or 'project'}-{key}"


def remember(data: Path, repository: Path) -> Path:
    """Note that a project was opened. Private to the user."""
    place = folder(data, repository)
    for step in (data, data / "projects", place):
        step.mkdir(parents=True, exist_ok=True, mode=0o700)
        step.chmod(0o700)
    record = place / "project.json"
    record.write_text(
        json.dumps(
            {
                "path": str(repository),
                "opened": datetime.now(UTC).isoformat(timespec="microseconds"),
            },
            indent=2,
        )
        + "\n"
    )
    record.chmod(0o600)
    return place


def recent(data: Path) -> list[dict]:
    """Projects opened before, most recent first. Moved or deleted ones are left out."""
    found = []
    for record in (data / "projects").glob("*/project.json"):
        try:
            entry = json.loads(record.read_text())
            if Path(entry["path"]).is_dir():
                found.append({"path": entry["path"], "opened": entry["opened"]})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(found, key=lambda e: e["opened"], reverse=True)


class Library:
    """The projects of one session, and those opened before (ADR 0015, step 1).

    Opening a project records it in the data folder, so that it is offered
    again next time.
    """

    def __init__(self, data: Path):
        self.data = data
        self.taken: set[str] = set()
        self.paths: dict[str, Path] = {}

    def add(self, repository: Path | str) -> str:
        path = Path(repository).expanduser().resolve()
        if not path.is_dir():
            raise ValueError(f"No such folder: {path}")
        settings(path)
        remember(self.data, path)
        for key, known in self.paths.items():
            if known == path:
                return key
        key = project_id(path, self.taken)
        self.paths[key] = path
        return key

    def place(self, key: str) -> Path:
        return folder(self.data, self.paths[key])

    def recent(self) -> list[dict]:
        """Projects opened before, most recent first, with the name they
        have in this session if they are open."""
        open_now = {path: key for key, path in self.paths.items()}
        found = []
        for entry in recent(self.data):
            path = Path(entry["path"])
            try:
                name = str(settings(path).get("name") or path.name)
            except ValueError:
                # No longer a MathHarness project: left out.
                continue
            found.append({**entry, "name": name, "open": open_now.get(path)})
        return found


def find_mh(
    explicit: str | None = None, env: Mapping[str, str] | None = None
) -> Path | None:
    """The trusted MathHarness executable: named, from MF_MH, or on the PATH."""
    env = os.environ if env is None else env
    named = explicit or env.get("MF_MH")
    found = named if named and os.sep in named else shutil.which(named or "mh")
    if not found:
        return None
    path = Path(found).expanduser().absolute()
    return path if path.is_file() and os.access(path, os.X_OK) else None


def launch_page(place: Path, link: str) -> Path:
    """A local page that forwards to the private link, readable only by the user,
    so that the link does not appear in the arguments of the browser process."""
    place.mkdir(parents=True, exist_ok=True, mode=0o700)
    place.chmod(0o700)
    page = place / "open.html"
    page.unlink(missing_ok=True)
    descriptor = os.open(page, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as out:
        target = html.escape(link, quote=True)
        out.write(
            '<!DOCTYPE html><meta charset="utf-8">'
            f'<meta http-equiv="refresh" content="0;url={target}">'
            f'<title>Math Factory</title><a href="{target}">Open Math Factory</a>\n'
        )
    return page
