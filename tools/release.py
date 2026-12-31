"""Checks a release before CI builds it, and writes its notes.

    python tools/release.py check [TAG]   version, window, pi.math, citation and changelog agree
    python tools/release.py notes         the changelog section of this version
    python tools/release.py installer FOLDER   install.sh for the packages there

The version is written once, in `pyproject.toml`. The window and pi.math carry
the same in npm's spelling: 0.2.0a1 is 0.2.0-alpha.1 there. `CITATION.cff`
carries it as it is.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# What install.sh chooses from; a release has all of them.
PACKAGES = ("amd64.deb", "x86_64.AppImage", "arm64.dmg", "x64.dmg")
STAGES = {"a": "alpha", "b": "beta", "rc": "rc"}


def version(root: Path) -> str:
    return tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]


def window(value: str) -> str:
    found = re.fullmatch(r"(\d+\.\d+\.\d+)(?:(a|b|rc)(\d+))?", value)
    if not found:
        raise ValueError(f"Not a version of this project: {value}")
    number, stage, count = found.groups()
    return number + (f"-{STAGES[stage]}.{count}" if stage else "")


def notes(root: Path) -> str:
    """The changelog's section for the version, without its heading."""
    text = (root / "CHANGELOG.md").read_text()
    heading = re.escape(version(root))
    found = re.search(
        rf"^## {heading}\b[^\n]*\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL
    )
    if not found or not found[1].strip():
        raise ValueError(f"CHANGELOG.md says nothing about {version(root)}")
    return found[1].strip() + "\n"


def installer(root: Path, files: Path) -> str:
    """tools/install.sh with the version and the packages' checksums."""
    value = version(root)
    sums = []
    for end in PACKAGES:
        package = files / f"MathFactory-{window(value)}-{end}"
        if not package.is_file():
            raise ValueError(f"There is no {package.name} in {files}")
        with package.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        sums.append(f"{digest}  {package.name}")
    text = (root / "tools/install.sh").read_text()
    for place, filled in (("@VERSION@", value), ("@SUMS@", "\n".join(sums))):
        if text.count(place) != 1:
            raise ValueError(f"tools/install.sh has not one place {place}")
        text = text.replace(place, filled)
    return text


def check(root: Path, tag: str | None = None) -> str:
    value = version(root)
    if tag is not None and tag != "v" + value:
        raise ValueError(f"The tag is {tag}, the version is {value}")
    for folder in ("desktop", "pi-math"):
        for name in ("package.json", "package-lock.json"):
            found = json.loads((root / folder / name).read_text())["version"]
            if found != window(value):
                raise ValueError(
                    f"{folder}/{name} is {found}, expected {window(value)}"
                )
    cited = re.search(
        r'^version:\s*"?([^"\n]+?)"?\s*$',
        (root / "CITATION.cff").read_text(),
        re.MULTILINE,
    )
    if not cited:
        raise ValueError("CITATION.cff names no version")
    if cited[1] != value:
        raise ValueError(f"CITATION.cff is {cited[1]}, expected {value}")
    if tag is not None and "unreleased" in notes_heading(root).lower():
        raise ValueError("CHANGELOG.md still calls this version unreleased")
    notes(root)
    return value


def notes_heading(root: Path) -> str:
    lines = (root / "CHANGELOG.md").read_text().splitlines()
    return next((x for x in lines if x.startswith("## " + version(root))), "")


def main(argv: list[str]) -> int:
    try:
        if argv[:1] == ["check"] and len(argv) <= 2:
            print(check(ROOT, argv[1] if len(argv) == 2 else None))
        elif argv == ["notes"]:
            print(notes(ROOT), end="")
        elif argv[:1] == ["installer"] and len(argv) == 2:
            print(installer(ROOT, Path(argv[1])), end="")
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except ValueError as exc:
        print(f"release: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
