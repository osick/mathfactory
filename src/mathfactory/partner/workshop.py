"""The copy in which the Partner works, and what becomes of it (ADR 0022).

An order never touches the mathematician's folder. It runs in a clone of its
own, made from the last commit. What is there in the end is the proposal. Keep
takes it into the project as one commit in the mathematician's name; Discard
deletes the copy.

The clone's own Git records are not trusted and not read: its files are read
with the project's repository (`GIT_DIR`) and an index of our own. Until Keep,
nothing is written to the project, not even an unused object.

Lean's packages, which are not in a commit, are linked from the project's own
folder. The sandbox lets a program read them there and not write (ADR 0026).
"""

from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import tempfile
import tomllib
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import reading
from .repository import version

LINK, REPOSITORY = "120000", "160000"
SHOWN = 300_000  # characters of a file that are compared line by line
AROUND = 3
# Files that tell an agent or a program what to do here.
STEERING = re.compile(
    r"(AGENTS|CLAUDE)(\.override)?\.md$|\.(claude|agents|pi|codex|github|git\w+)(/|$)"
    r"|mh\.toml$",
    re.IGNORECASE,
)
# What sandbox-runtime can leave when it is ended from outside: an empty file or
# folder in each place that it closes and that was not there.
STRAY = (
    *(".bash_profile", ".bashrc", ".profile", ".zprofile", ".zshrc"),
    *(".gitconfig", ".gitmodules", ".ripgreprc", ".mcp.json", ".vscode", ".idea"),
    *(".claude/commands", ".claude/agents", ".claude/skills", ".claude/hooks"),
    *(".claude/settings.json", ".claude/settings.local.json"),
    *(".claude", ".agents", ".pi", "mh.toml", "PROBLEM.md", "checks"),
)
MACHINE = ("run", "lean")  # the kinds of record that `mh verify` writes
GROUPS = ("statement", "computation", "check", "journal", "agent", "other")


class Conflict(ValueError):
    """Keeping would lose something of the mathematician's. Nothing was kept."""

    def __init__(self, said: str, files: list[str]):
        self.files = files
        super().__init__(said + " " + ", ".join(files))


class Unreadable(ValueError):
    pass


def header(text: str) -> dict[str, str]:
    """The header of a MathHarness record: one `key: value` a line. A list is
    kept as its text. Read as strictly as MathHarness reads it."""
    lines = text.split("\n")
    if lines[0].strip() != "---":
        return {}
    found: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return found
        if not line.strip() or line.lstrip().startswith(("#", "- ")):
            continue
        match = re.match(r"^([A-Za-z_][\w-]*)\s*:(?:\s+(.*)|\s*)$", line)
        if not match:
            raise Unreadable
        value = (match[2] or "").strip()
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        found[match[1]] = value
    raise Unreadable


@dataclass
class Change:
    path: str
    change: str  # new, changed, removed
    mode: str
    before: bytes | None
    after: bytes | None

    @property
    def group(self) -> str:
        path = self.path.casefold()
        for folder, group in (
            ("blueprint/", "statement"),
            ("code/", "computation"),
            ("checks/", "check"),
            ("journal/", "journal"),
        ):
            if path.startswith(folder):
                return group
        return "agent" if STEERING.match(self.path) else "other"

    def head(self, which: str = "after") -> dict[str, str]:
        data = getattr(self, which)
        return header(data.decode("utf-8", "replace")) if data else {}

    def view(self) -> dict[str, Any]:
        try:
            head = self.head("after" if self.after is not None else "before")
        except Unreadable:
            head = {}
        named = self.group in ("statement", "journal")
        old, new = _text(self.before), _text(self.after)
        data = self.after if self.after is not None else self.before
        return {
            "path": self.path,
            "change": self.change,
            "group": self.group,
            "title": head.get("title", "") if named else "",
            "kind": head.get("kind", "") if named else "",
            "size": len(data or b""),
            "lines": None if old is None or new is None else _lines(old, new),
        }


def _text(data: bytes | None) -> str | None:
    """The text of a file; None when it is not one, or too long to compare."""
    if data is None:
        return ""
    if len(data) > SHOWN or b"\0" in data:
        return None
    try:
        return data.decode()
    except UnicodeDecodeError:
        return None


def _lines(before: str, after: str) -> list[list[str]]:
    """Before and after, line by line: kept, taken out, put in. A long part
    without a change is one entry `["…", ""]`."""
    a, b = before.splitlines(), after.splitlines()
    rows: list[list[str]] = []
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for number, group in enumerate(matcher.get_grouped_opcodes(AROUND)):
        if number or group[0][1] > 0:
            rows.append(["…", ""])
        for tag, i, j, k, m in group:
            if tag == "equal":
                rows += [[" ", line] for line in a[i:j]]
            else:
                rows += [["-", line] for line in a[i:j]]
                rows += [["+", line] for line in b[k:m]]
    return rows


def _question(text: bytes | None) -> str:
    """The fingerprint under which the question was accepted, or empty."""
    if text is None:
        return ""
    try:
        problem = tomllib.loads(text.decode()).get("problem") or {}
        return str(problem.get("sha256") or "")
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, AttributeError) as exc:
        raise Unreadable from exc


def _a_persons(change: Change) -> str | None:
    """Why a change is not the Partner's to make: it is a word that only the
    person gives, or takes back. None when it is an ordinary change."""
    path = change.path.casefold()
    if change.mode == LINK:
        return f"{change.path} is a link to another place. Links are not kept."
    if change.mode == REPOSITORY:
        return f"{change.path} is a Git repository of its own. It is not kept."
    if path.startswith("checks/"):
        if change.before is not None:
            return (
                f"{change.path}: the record of a check would be changed or taken away."
            )
        try:
            head = change.head()
        except Unreadable:
            return f"{change.path}: this record of a check cannot be read."
        if head.get("kind") == "sign":
            return f"{change.path} is a signature. Only you sign."
        if head.get("by", "").startswith("human:"):
            return f"{change.path} is a check in the name of a person."
    if path.startswith("journal/"):
        try:
            before, after = change.head("before"), change.head()
        except Unreadable:
            return f"{change.path}: this entry of the journal cannot be read."
        if before.get("answered") or after.get("answered"):
            return f"{change.path}: this gives or changes an answer. Only you answer."
    return None


def refusals(changes: list[Change], accepted: str) -> list[str]:
    """Check (a) of Keep: nothing in the name of the person."""
    found = [said for change in changes if (said := _a_persons(change))]
    for change in changes:
        path = change.path.casefold()
        if path == "mh.toml":
            try:
                same = _question(change.after) == accepted
            except Unreadable:
                found.append("mh.toml cannot be read with this change.")
                continue
            if not same:
                found.append(
                    "mh.toml would accept the question, or take that back. "
                    "Only you accept it."
                )
        elif path == "problem.md" and accepted:
            found.append("PROBLEM.md: the accepted question would be changed.")
    return found


class Copy:
    """The copy of one conversation, in the project's data folder. The
    conversation itself (`sessions`) stays when the copy is kept."""

    def __init__(self, project: Path, place: Path):
        self.project = Path(project).resolve()
        self.place = Path(place)
        self.folder = self.place / "copy" / self.project.name
        self.sessions = self.place / "sessions"
        self.record = self.place / "copy.json"
        self._read()

    def _read(self):
        try:
            record = json.loads(self.record.read_text())
        except (OSError, ValueError):
            record = {}
        self.base: str = record.get("base", "")
        self.left_out: list[str] = record.get("left_out", [])
        # Lean's folder in the project, and what of it lies outside the copy.
        self.lean: str = record.get("lean", "")
        self.read: list[str] = record.get("read", [])
        # Machine checks that ran in the copy, by the name of their record.
        self.checked: list[str] = record.get("checked", [])

    def _write(self):
        names = ("base", "left_out", "lean", "read", "checked")
        self.record.write_text(
            json.dumps({name: getattr(self, name) for name in names})
        )

    @property
    def exists(self) -> bool:
        return bool(self.base) and self.folder.is_dir()

    def open(self) -> None:
        """Make the copy from the last commit, unless there is one."""
        if self.exists:
            return
        self.clear()
        now = version(self.project)
        for folder in (self.place, self.folder.parent, self.sessions):
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._git(
            *("clone", "--quiet", "--no-hardlinks", "--no-tags", "--single-branch"),
            *("--template=", "--", str(self.project), str(self.folder)),
            env={"GIT_ALLOW_PROTOCOL": "file"},
            timeout=600,
        )
        done = reading.git(self.folder, "remote", "remove", "origin")
        head = reading.git(self.folder, "rev-parse", "HEAD").stdout.decode().strip()
        if done.returncode or head != now["commit"]:
            self.clear()
            raise ValueError("The project changed while it was copied. Try again.")
        self.base, self.left_out = head, now["uncommitted"]
        self._bring_lean()
        self._write()

    def _bring_lean(self) -> None:
        """Lean's built packages as a link, and what was built of the project
        itself as files. Only into a fresh copy: later, a program could have put
        a link in the way."""
        settings = self._git("show", f"{self.base}:mh.toml", fine=(0, 128))
        try:
            part = tomllib.loads(settings.decode()).get("lean") or {}
            name = str(Path(str(part.get("dir") or "lean")))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError, AttributeError):
            return
        source, target = self.project / name, self.folder / name
        built = source / ".lake"
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or not target.is_dir()
            or target.resolve() != self.folder.resolve() / name
            or not (built / "packages").is_dir()
            # In a commit it would be somebody's word where to read, not Lean's.
            or self._line("ls-files", "--", f":(literal){name}/.lake")
        ):
            return
        packages = (built / "packages").resolve()
        places = {packages, *(p.resolve() for p in packages.iterdir() if p.is_dir())}
        if any(self.project.is_relative_to(p) or p == Path.home() for p in places):
            return
        (target / ".lake").mkdir()
        (target / ".lake/packages").symlink_to(packages)
        if (built / "build").is_dir():
            shutil.copytree(built / "build", target / ".lake/build", symlinks=True)
        exclude = self.folder / ".git/info/exclude"
        exclude.parent.mkdir(exist_ok=True)
        with exclude.open("a") as out:
            out.write("\n.lake\n")
        self.lean = name
        self.read = sorted(
            str(p) for p in places if p == packages or not p.is_relative_to(packages)
        )

    def _there(self, name: str) -> Path | None:
        """This name in the copy, unless a link leads there."""
        place = self.folder
        for part in Path(name).parts[:-1]:
            place /= part
            if place.is_symlink() or not place.is_dir():
                return None
        return place / Path(name).name

    def _tidy(self) -> None:
        """Takes out what the sandbox left behind, and the records of machine
        checks: a check that counts runs in the project, started by the person."""
        had = set(
            self._git("ls-tree", "-r", "-t", "-z", "--name-only", self.base).split(
                b"\0"
            )
        )
        for name in STRAY:
            place = self._there(name)
            if place is None or place.is_symlink() or name.encode() in had:
                continue
            with suppress(OSError):
                if place.is_dir():
                    place.rmdir()  # only when it is empty
                elif place.is_file() and not place.stat().st_size:
                    place.unlink()
        checks = self._there("checks")
        if checks is None or checks.is_symlink() or not checks.is_dir():
            return
        for folder in sorted(checks.iterdir()):
            if folder.is_symlink() or not folder.is_dir():
                continue
            for file in sorted(folder.iterdir()):
                name = f"checks/{folder.name}/{file.name}"
                if (
                    file.is_symlink()
                    or not file.is_file()
                    or file.stat().st_size > SHOWN
                    or os.fsencode(name) in had
                ):
                    continue
                try:
                    kind = header(file.read_text("utf-8", "replace")).get("kind")
                except Unreadable:
                    continue
                if kind in MACHINE:
                    file.unlink()
                    self.checked.append(name)
            with suppress(OSError):
                folder.rmdir()
        with suppress(OSError):
            if b"checks" not in had:
                checks.rmdir()
        self._write()

    def clear(self) -> None:
        """The files go; the conversation can continue in a new copy."""
        self.record.unlink(missing_ok=True)
        if self.folder.parent.exists():
            shutil.rmtree(self.folder.parent)
        self._read()

    def discard(self) -> None:
        """The copy goes, and with it what pi remembers of the conversation:
        it would otherwise count on files that are gone."""
        self.clear()
        if self.place.exists():
            shutil.rmtree(self.place)

    # --- Reading the copy with the project's own repository -----------------

    def _git(self, *args, env=None, data=b"", timeout=120, fine=(0,)) -> bytes:
        done = reading.git(self.project, *args, env=env, data=data, timeout=timeout)
        if done.returncode not in fine:
            said = done.stderr.decode("utf-8", "replace").strip()[-400:]
            raise ValueError(f"Git could not do this: {said}")
        return done.stdout

    def _line(self, *args, **more) -> str:
        return self._git(*args, **more).decode("utf-8", "surrogateescape").strip()

    def _tree(self, scratch: Path, *, store: bool) -> tuple[str, dict[str, str]]:
        """The files of the copy as one Git tree. Its objects go to `scratch`,
        or with `store` into the project."""
        git = self._line("rev-parse", "--absolute-git-dir")
        env = {"GIT_DIR": git, "GIT_INDEX_FILE": str(scratch / "index")}
        if not store:
            objects = self._line("rev-parse", "--git-path", "objects")
            (scratch / "objects").mkdir(exist_ok=True)
            env["GIT_OBJECT_DIRECTORY"] = str(scratch / "objects")
            env["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = str(
                (self.project / objects).resolve()
            )
        there = {**env, "GIT_WORK_TREE": str(self.folder)}

        def git_there(*args):
            done = reading.git(self.folder, *args, env=there, timeout=300)
            if done.returncode:
                said = done.stderr.decode("utf-8", "replace").strip()[-400:]
                raise ValueError(f"The copy cannot be read: {said}")
            return done.stdout.decode().strip()

        (scratch / "index").unlink(missing_ok=True)
        git_there("read-tree", self.base)
        built = f"{self.lean}/.lake"
        # Git refuses to leave out by name what it leaves out by itself.
        ignored = reading.git(
            self.folder, "check-ignore", "--quiet", "--", built, env=there
        )
        leave = self.lean and ignored.returncode != 0
        git_there(
            *("add", "--all", "--", "."),
            *([f":(exclude,literal){built}"] if leave else []),
        )
        return git_there("write-tree"), env

    def _changes(self, tree: str, env) -> list[Change]:
        raw = self._git(
            *("diff-tree", "-r", "-z", "--raw", "--no-renames", "--no-abbrev"),
            *("--ignore-submodules=none", self.base, tree),
            env=env,
        ).split(b"\0")[:-1]
        rows = [
            (line.decode().removeprefix(":").split(" "), name)
            for line, name in zip(raw[::2], raw[1::2], strict=True)
        ]
        wanted = [
            key
            for (old, mode, a, b, _), _name in rows
            for kind, key in ((old, a), (mode, b))
            if int(key, 16) and kind != REPOSITORY
        ]
        texts = self._blobs(wanted, env)
        return sorted(
            (
                Change(
                    # A name that is not UTF-8 is shown as well as it can be.
                    path=name.decode("utf-8", "replace"),
                    change={"A": "new", "D": "removed"}.get(status[0], "changed"),
                    mode=mode,
                    before=texts.get(a, b"") if int(a, 16) else None,
                    after=texts.get(b, b"") if int(b, 16) else None,
                )
                for (_old, mode, a, b, status), name in rows
            ),
            key=lambda c: (GROUPS.index(c.group), c.path),
        )

    def _blobs(self, keys: list[str], env) -> dict[str, bytes]:
        """The contents under these keys, in one call of Git."""
        asked = "".join(key + "\n" for key in keys).encode()
        out = self._git("cat-file", "--batch", env=env, data=asked)
        found, at = {}, 0
        for key in keys:
            end = out.index(b"\n", at)
            size = int(out[at:end].split(b" ")[2])
            found[key] = out[end + 1 : end + 1 + size]
            at = end + size + 2
        return found

    def _examined(self, tree, env) -> tuple[list[Change], list[str]]:
        changes = self._changes(tree, env)
        settings = self._git("show", f"{self.base}:mh.toml", fine=(0, 128))
        try:
            accepted = _question(settings)
        except Unreadable:
            # It could not be read before either: then nothing is accepted.
            accepted = ""
        return changes, refusals(changes, accepted)

    def _open_now(self):
        if not self.exists:
            raise ValueError("There is no copy of this conversation.")

    def proposal(self) -> dict[str, Any]:
        """What the copy would change in the project it was made from."""
        self._open_now()
        self._tidy()
        with tempfile.TemporaryDirectory(dir=self.place) as scratch:
            tree, env = self._tree(Path(scratch), store=False)
            changes, refused = self._examined(tree, env)
        return {
            "base": self.base,
            "tree": tree,
            "moved": self._line("rev-parse", "HEAD") != self.base,
            "left_out": self.left_out,
            "checked": len(self.checked),
            "changes": [change.view() for change in changes],
            "refused": refused,
        }

    # --- Keep ---------------------------------------------------------------

    def keep(self, seen: str, by: dict[str, str]) -> str:
        """The proposal as one commit in the project. `seen` is the tree the
        person was shown. Returns the commit; on a refusal nothing changed."""
        self._open_now()
        with tempfile.TemporaryDirectory(dir=self.place) as folder:
            scratch = Path(folder)
            tree, env = self._tree(scratch, store=False)
            if tree != seen:
                raise ValueError("The copy changed since it was shown. Look again.")
            changes, refused = self._examined(tree, env)
            if not changes:
                raise ValueError("Nothing was changed, so there is nothing to keep.")
            if refused:
                raise ValueError("Not kept. " + " ".join(refused))
            self._name()
            stored, _ = self._tree(scratch, store=True)
            if stored != seen:
                raise ValueError("The copy changed since it was shown. Look again.")
        head = self._line("rev-parse", "HEAD")
        merged = self._merged(head, tree)
        self._nothing_lost(head, merged)
        commit = self._line(
            "commit-tree", merged, "-p", head, "-F", "-", data=_message(changes, by)
        )
        # Moves the branch and the files in one step, or refuses both. The
        # options keep Git from setting the person's changes aside by itself.
        quiet = (
            *("merge.autoStash=false", "merge.verifySignatures=false"),
            *("submodule.recurse=false", "gc.auto=0", "maintenance.auto=false"),
        )
        self._git(
            *(part for value in quiet for part in ("-c", value)),
            *("merge", "--ff-only", "--quiet", "--no-stat", commit),
        )
        with suppress(OSError):
            self.clear()
        return commit

    def _name(self) -> None:
        """Git must know the person's name and address; it does not guess."""
        for who in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
            done = reading.git(
                self.project, "-c", "user.useConfigOnly=true", "var", who
            )
            if done.returncode:
                raise ValueError(
                    "Git does not know your name yet, and the commit is made in "
                    'your name. Set it once: git config --global user.name "…" '
                    "and git config --global user.email …"
                )

    def _merged(self, head: str, tree: str) -> str:
        """Check (b): the proposal together with what the project became since
        the copy was made."""
        if head == self.base:
            return tree
        theirs = self._line("commit-tree", tree, "-p", self.base, "-m", "proposal")
        done = reading.git(
            self.project,
            *("merge-tree", "--write-tree", "--name-only", "--no-messages", "-z"),
            *(head, theirs),
        )
        fields = done.stdout.decode("utf-8", "replace").split("\0")
        if done.returncode == 1:
            raise Conflict(
                "Not kept: you and the Partner changed the same place in",
                [name for name in fields[1:] if name],
            )
        if done.returncode:
            raise ValueError(
                "Not kept: the project changed since the copy was made, and Git "
                "cannot join the two. This needs Git 2.38 or later."
            )
        if fields[0] == self._line("rev-parse", f"{head}^{{tree}}"):
            raise ValueError("The project has all of this already.")
        return fields[0]

    def _nothing_lost(self, head: str, tree: str) -> None:
        """Check (c): no file that Keep writes has something in it that is in
        no commit. An ignored file counts too: Git itself would overwrite it."""
        open_changes = set(version(self.project)["uncommitted"])
        raw = self._git(
            *("diff-tree", "-r", "-z", "--name-status", "--no-renames", head, tree)
        ).split(b"\0")[:-1]
        lost = []
        for status, name in zip(raw[::2], raw[1::2], strict=True):
            path = name.decode("utf-8", "surrogateescape")
            if path in open_changes or (
                status == b"A" and os.path.lexists(self.project / path)
            ):
                lost.append(path)
        if lost:
            raise Conflict(
                "Not kept: these files have changes of yours that are not "
                "committed. Commit them first, then keep:",
                lost,
            )


def _message(changes: list[Change], by: dict[str, str]) -> bytes:
    """What was made, and with which program and model. The order itself stays
    in the conversation: a commit may become public."""
    views = [change.view() for change in changes]
    named = [v["title"] or v["path"] for v in views if v["group"] == "statement"]
    named = named or [v["path"] for v in views]
    subject = "; ".join(" ".join(name.split()) for name in named[:3])
    more = f" and {len(named) - 3} more" if len(named) > 3 else ""
    return (
        f"{(subject[:100] + more)}\n\n"
        "Proposed by the Partner in a copy of the project, looked at and kept by "
        "me.\nKeeping is not a signature.\n\n"
        f"Written-with: {by['program']}\nModel: {by['model']}\n"
    ).encode()
