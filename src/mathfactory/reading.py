"""Reading a project with Git, without running a program from it.

A project folder that arrived as an archive brings its own `.git/config`, and
that file can name programs: a file system monitor, hooks, content filters, the
signature programs, a remote to fetch missing files from. Plain `git status` or
`git log` may start them. Every read of a project goes through `git()`, which
switches them off. Filters and signature programs of the user's own global
configuration, such as Git LFS, keep working.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping
from pathlib import Path

# Asks for nothing from the network, not even files a partial clone lacks.
QUIET = {
    "GIT_OPTIONAL_LOCKS": "0",
    "GIT_ALLOW_PROTOCOL": "",
    "GIT_NO_LAZY_FETCH": "1",
    "GIT_TERMINAL_PROMPT": "0",
    "LC_ALL": "C",
}
ALWAYS = (
    "core.fsmonitor=false",
    "core.hooksPath=/dev/null",
    "log.showSignature=false",
)
# Git's own choice, when the project names another program.
SIGNATURES = {
    "gpg.program": "gpg",
    "gpg.openpgp.program": "gpg",
    "gpg.x509.program": "gpgsm",
    "gpg.ssh.program": "ssh-keygen",
}


def _run(
    path: Path,
    args: list[str],
    timeout: float,
    env: Mapping[str, str] | None = None,
    data: bytes = b"",
):
    return subprocess.run(
        ["git", "-C", str(path), *args],
        capture_output=True,
        input=data,
        env={**os.environ, **QUIET, **(env or {})},
        timeout=timeout,
        check=False,
    )


def _overrides(
    path: Path, timeout: float, env: Mapping[str, str] | None = None
) -> list[str]:
    """What the project's own configuration names, switched off."""
    found = _run(
        path,
        [
            "config",
            "--show-scope",
            "--name-only",
            "-z",
            "--get-regexp",
            r"^(filter\..*|merge\..*\.driver|gpg\.(.*\.)?program)$",
        ],
        timeout,
        env,
    )
    if found.returncode not in (0, 1):
        raise ValueError(
            "The project's Git configuration cannot be read: "
            + found.stderr.decode("utf-8", "replace").strip()[:300]
        )
    fields = found.stdout.decode("utf-8", "surrogateescape").split("\0")[:-1]
    off = list(ALWAYS)
    for scope, key in zip(fields[::2], fields[1::2], strict=True):
        if scope not in ("local", "worktree"):
            continue
        section = key.rpartition(".")[0]
        if key in SIGNATURES:
            off.append(f"{key}={SIGNATURES[key]}")
        elif section.startswith("filter."):
            # `-c` splits at the first "=", so such a name cannot be switched off.
            if "=" in section or "\n" in section:
                raise ValueError(
                    "The project's Git configuration names a filter that cannot "
                    "be switched off"
                )
            off += [f"{section}.{v}=" for v in ("clean", "smudge", "process")]
            off.append(f"{section}.required=false")
        elif section.startswith("merge."):
            if "=" in section or "\n" in section:
                raise ValueError(
                    "The project's Git configuration names a merge program that "
                    "cannot be switched off"
                )
            # An empty program would take one side in silence: this is what
            # Git itself does with a text.
            off.append(f"{section}.driver=git merge-file %A %O %B")
    return list(dict.fromkeys(off))


def git(
    path: Path,
    *args: str,
    timeout: float = 60,
    env: Mapping[str, str] | None = None,
    data: bytes = b"",
) -> subprocess.CompletedProcess:
    """Run a Git command in the project without its programs. The caller checks
    the result. `env` names another folder or index for the command, `data` is
    its input (partner/workshop.py)."""
    options = [
        part for value in _overrides(path, timeout, env) for part in ("-c", value)
    ]
    return _run(path, [*options, *args], timeout, env, data)
