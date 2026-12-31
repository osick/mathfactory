"""What Math Factory needs around it, and what is missing. Installs nothing."""

from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from . import local, window
from .harness import HarnessAdapter, HarnessError

OK, MISSING, WARNING, ABSENT = "ok", "missing", "warning", "absent"


@dataclass
class Check:
    group: str
    name: str
    state: str
    detail: str
    hint: str = ""


def version(command: list[str], env: dict[str, str] | None = None) -> str | None:
    """The first line a tool prints about itself, or None when it does not run."""
    try:
        done = subprocess.run(
            command,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            env=env,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = (done.stdout or done.stderr).strip().splitlines()
    return lines[0].strip() if done.returncode == 0 and lines else None


def system(found: list[Check], name: str) -> None:
    if name == "Windows":
        found.append(
            Check(
                "Required",
                "Platform",
                MISSING,
                "Windows without WSL2",
                "Install WSL2 and run Math Factory inside it.",
            )
        )
    else:
        found.append(Check("Required", "Platform", OK, name))
    python = ".".join(map(str, sys.version_info[:3]))
    good = sys.version_info >= (3, 11)
    found.append(
        Check(
            "Required",
            "Python",
            OK if good else MISSING,
            python,
            "" if good else "Math Factory needs Python 3.11 or later.",
        )
    )
    git = version(["git", "--version"]) if shutil.which("git") else None
    number = re.search(r"(\d+)\.(\d+)", git or "")
    # Reading a project safely asks Git where a setting comes from (reading.py).
    recent = number is not None and (int(number[1]), int(number[2])) >= (2, 26)
    found.append(
        Check(
            "Required",
            "Git",
            OK if recent else MISSING,
            git or "not found",
            ""
            if recent
            else "Math Factory needs Git 2.26 or later."
            if git
            else "Install Git: xcode-select --install"
            if name == "macOS"
            else "Install Git with your system's packages, "
            "for example: sudo apt install git",
        )
    )
    if recent and number is not None:
        # Keep joins two changes with `git merge-tree --write-tree` (workshop.py).
        joins = (int(number[1]), int(number[2])) >= (2, 38)
        found.append(
            Check(
                "Optional",
                "Git 2.38, for Keep",
                OK if joins else WARNING,
                git or "",
                ""
                if joins
                else "Keep cannot join your changes with the Partner's when your "
                "project changed meanwhile. Install Git 2.38 or later.",
            )
        )


def harness(found: list[Check], mh: Path | None) -> None:
    said = version([str(mh), "--version"]) if mh else None
    if mh and said:
        found.append(Check("Required", "MathHarness", OK, f"{said} · {mh}"))
    else:
        found.append(
            Check(
                "Required",
                "MathHarness",
                MISSING,
                f"{mh} does not run" if mh else "mh not found",
                "Install MathHarness and put `mh` on the PATH, or pass --mh or set MF_MH.",
            )
        )
    elan = version(["elan", "--version"]) if shutil.which("elan") else None
    found.append(
        Check(
            "Lean",
            "elan",
            OK if elan else MISSING,
            elan or "not found",
            "" if elan else "Install elan to check Lean proofs: https://lean-lang.org",
        )
    )


def toolchains() -> set[str]:
    try:
        done = subprocess.run(
            ["elan", "toolchain", "list"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return set()
    return {line.split()[0] for line in done.stdout.splitlines() if line.strip()}


def project(found: list[Check], repository: Path, mh: Path | None) -> None:
    try:
        config = local.settings(repository)
    except ValueError as exc:
        found.append(Check("Project", "Project", MISSING, str(exc)))
        return
    found.append(
        Check("Project", "Project", OK, f"{config.get('name') or repository.name}")
    )
    if mh:
        try:
            count = len(HarnessAdapter(str(mh)).snapshot(repository)["nodes"])
            found.append(
                Check("Project", "MathHarness reads it", OK, f"{count} statements")
            )
        except (HarnessError, KeyError, TypeError) as exc:
            found.append(
                Check(
                    "Project",
                    "MathHarness reads it",
                    MISSING,
                    str(exc)[:200],
                    f"Run `mh -C {repository} status` to see why.",
                )
            )
    lean = repository / str((config.get("lean") or {}).get("dir") or "lean")
    wanted = lean / "lean-toolchain"
    if not wanted.is_file():
        found.append(Check("Project", "Lean toolchain", ABSENT, "no Lean part"))
        return
    toolchain = wanted.read_text().strip()
    have = toolchains()
    # Older elan names a toolchain by its folder: leanprover--lean4---v4.9.0.
    folder = toolchain.replace("/", "--").replace(":", "---")
    installed = toolchain in have or folder in have
    found.append(
        Check(
            "Project",
            "Lean toolchain",
            OK if installed else MISSING,
            toolchain + ("" if installed else " not installed"),
            "" if installed else f"Run `elan toolchain install {toolchain}`.",
        )
    )
    try:
        packages = json.loads((lean / "lake-manifest.json").read_text())["packages"]
        uses = any(p.get("name") == "mathlib" for p in packages)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        uses = False
    if not uses:
        found.append(Check("Project", "Mathlib", ABSENT, "not used by this project"))
        return
    mathlib = lean / ".lake" / "packages" / "mathlib"
    built = any(
        (mathlib / place / "Mathlib.olean").is_file()
        for place in (".lake/build/lib/lean", ".lake/build/lib", "build/lib")
    )
    found.append(
        Check(
            "Project",
            "Mathlib cache",
            OK if built else MISSING,
            "built" if built else "not downloaded",
            "" if built else f"Run `lake exe cache get` in {lean}.",
        )
    )


def desktop(found: list[Check], name: str) -> None:
    """The window: `mathfactory open` needs it; `--browser` does not."""
    if name == "WSL2":
        found.append(
            Check(
                "Required",
                "Window",
                ABSENT,
                "not yet on WSL2",
                "Use `mathfactory open --browser`; Windows opens the link.",
            )
        )
        return
    command = window.locate()
    found.append(
        Check(
            "Required",
            "Window",
            OK if command else WARNING,
            " ".join(command) if command else "not installed",
            ""
            if command
            else "Install it (install guide, 'The window'), or use "
            "`mathfactory open --browser`.",
        )
    )


def optional(found: list[Check], name: str) -> None:
    agent(found)


def agent(found: list[Check]) -> None:
    """pi, with which the Partner answers, works and reviews (ADR 0025)."""
    from . import settings
    from .partner import pi

    try:
        path = settings.executable(settings.load(local.data_home()))
    except ValueError:
        path = settings.executable(settings.Settings())
    state, detail, hint = ABSENT, "not found", ""
    if path:
        where = "in the window" if pi.windows(path) else str(path)
        try:
            state, detail = OK, f"{pi.versions(path)} · {where}"
        except ValueError as exc:
            state, detail, hint = WARNING, where, str(exc)
        try:
            # For pi in a terminal: `pi install` takes this folder.
            detail += f" · pi.math in {pi.package()}"
        except ValueError:
            pass
    else:
        hint = (
            "The window's package brings it along. For the Partner without that "
            "package: npm install -g @earendil-works/pi-coding-agent@1.11.0 "
            "@anthropic-ai/sandbox-runtime@0.0.84"
        )
    found.append(Check("Optional", "pi, for the Partner", state, detail, hint))
    if path is None or state != OK:
        return
    fence = pi.fence(path)
    found.append(
        Check(
            "Optional",
            "Sandbox for the Partner",
            OK if fence.up else WARNING,
            "it holds" if fence.up else "none: the Partner asks before each program",
            fence.why,
        )
    )


def examine(repository: Path | None, mh: Path | None) -> list[Check]:
    found: list[Check] = []
    name = local.platform_name()
    system(found, name)
    desktop(found, name)
    harness(found, mh)
    if repository:
        project(found, repository, mh)
    # An optional line of the system stands with the other optional ones.
    early = [c for c in found if c.group == "Optional"]
    found[:] = [c for c in found if c.group != "Optional"] + early
    optional(found, name)
    return found


def summary(found: list[Check]) -> list[str]:
    """What stops Math Factory, apart from what only Lean proofs need."""
    missing = [c.name for c in found if c.state == MISSING and c.group != "Lean"]
    lean = [c.name for c in found if c.state == MISSING and c.group == "Lean"]
    lines = [
        "Missing: " + ", ".join(missing) if missing else "Everything required is there."
    ]
    if lean:
        lines.append("Only needed for Lean proofs: " + ", ".join(lean))
    return lines


def report(found: list[Check], data: Path) -> str:
    marks = {OK: "ok", MISSING: "MISSING", WARNING: "check", ABSENT: "-"}
    lines = [f"Math Factory doctor · data in {data}"]
    group = None
    for c in found:
        if c.group != group:
            group = c.group
            lines.append("")
            lines.append(group)
        lines.append(f"  {marks[c.state]:<8} {c.name:<22} {c.detail}")
        if c.hint and c.state != OK:
            lines.append(f"  {'':<8} {'':<22} {c.hint}")
    lines.append("")
    lines += summary(found)
    return "\n".join(lines)


def main(args) -> int:
    mh = local.find_mh(args.mh)
    repository = Path(args.repository).resolve() if args.repository else None
    if repository is None and (Path.cwd() / "mh.toml").is_file():
        repository = Path.cwd()
    found = examine(repository, mh)
    data = local.data_home()
    if args.json:
        print(
            json.dumps(
                {
                    "platform": local.platform_name(),
                    "machine": platform.machine(),
                    "data": str(data),
                    "data_exists": data.is_dir(),
                    "checks": [asdict(c) for c in found],
                },
                indent=2,
            )
        )
    else:
        print(report(found, data))
    required = {"Required", "Project"}
    return int(any(c.state == MISSING and c.group in required for c in found))
