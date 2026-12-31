"""Reading a project runs no program it names in its own `.git/config`."""

import os
import subprocess

import pytest

from mathfactory import files, reading, shared
from mathfactory.partner import repository

IDENTITY = {
    "user.name": "someone",
    "user.email": "1+someone@users.noreply.github.com",
}
SIGNED = """tree {tree}
author a <a> 1 +0000
committer a <a> 1 +0000
gpgsig -----BEGIN {kind} SIGNATURE-----
 
 abc
 -----END {kind} SIGNATURE-----

signed
"""


def git(path, *args, stdin=None):
    return subprocess.run(
        ["git", "-C", str(path), *args],
        check=True,
        capture_output=True,
        text=True,
        input=stdin,
    ).stdout.strip()


def make(path):
    path.mkdir()
    git(path, "init", "-q")
    for key, value in IDENTITY.items():
        git(path, "config", key, value)
    (path / "mh.toml").write_text('name = "x"\n')
    (path / "f.txt").write_text("aa\n")
    (path / ".gitattributes").write_text("*.txt filter=evil\n")
    git(path, "add", "-A")
    git(path, "commit", "-qm", "one")
    return path


@pytest.fixture
def hostile(tmp_path):
    """A project whose configuration names a program for every occasion, and
    the mark that program leaves."""
    path = make(tmp_path / "project")
    mark = tmp_path / "ran"
    program = tmp_path / "program.sh"
    program.write_text(f'#!/bin/sh\necho "$@" >> "{mark}"\ncat\n')
    program.chmod(0o755)
    tree = git(path, "rev-parse", "HEAD^{tree}")
    commit = git(
        path,
        "hash-object",
        "-t",
        "commit",
        "-w",
        "--stdin",
        stdin=SIGNED.format(tree=tree, kind="PGP"),
    )
    git(path, "update-ref", "HEAD", commit)
    for key, value in {
        "filter.evil.clean": program,
        "gpg.program": program,
        "gpg.ssh.program": program,
        "core.fsmonitor": program,
        "log.showSignature": "true",
    }.items():
        git(path, "config", key, str(value))
    # Same size, newer: Git must compare the content, through the filter.
    (path / "f.txt").write_text("bb\n")
    os.utime(path / "f.txt", (2_000_000_000, 2_000_000_000))
    return path, mark, program


READS = {
    "files": files.listing,
    "one file": lambda p: files.read(p, "f.txt"),
    "commits": files.commits,
    "version": repository.version,
    "signature": lambda p: shared.Signatures(p).principal("HEAD", b"a ssh-ed25519 A"),
}


@pytest.mark.parametrize("name", READS)
def test_reading_starts_no_program_of_the_project(hostile, name):
    path, mark, _ = hostile
    READS[name](path)
    assert not mark.exists()


def test_plain_git_would_have_started_them(hostile):
    """The trap works: otherwise the test above would prove nothing."""
    path, mark, _ = hostile
    git(path, "status", "--porcelain")
    assert mark.exists()
    mark.unlink()
    subprocess.run(["git", "-C", str(path), "log"], capture_output=True, check=False)
    assert mark.exists()


def test_reading_still_sees_the_project(hostile):
    path, _, _ = hostile
    states = {f["path"]: f["state"] for f in files.listing(path)["files"]}
    assert states["f.txt"] == "M"
    assert files.read(path, "f.txt")["head"] == "aa\n"
    assert files.commits(path)["commits"][0]["subject"] == "signed"


def test_a_missing_file_is_not_fetched(hostile):
    path, mark, program = hostile
    # Git waits for an answer here: leave the mark and end, do not read on.
    program.write_text(f'#!/bin/sh\necho ran >> "{mark}"\nexit 1\n')
    for key in ("filter.evil.clean", "core.fsmonitor"):
        git(path, "config", "--unset", key)
    blob = git(path, "rev-parse", "HEAD:f.txt")
    (path / ".git/objects" / blob[:2] / blob[2:]).unlink()
    for key, value in {
        "core.repositoryformatversion": "1",
        "extensions.partialClone": "far",
        "remote.far.url": str(path),
        "remote.far.promisor": "true",
        "remote.far.uploadpack": str(program),
    }.items():
        git(path, "config", key, value)
    assert files.read(path, "f.txt")["head"] is None
    assert not mark.exists()
    subprocess.run(
        ["git", "-C", str(path), "show", "HEAD:f.txt"],
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert mark.exists()


def test_a_submodule_starts_nothing_either(hostile, tmp_path):
    path, mark, program = hostile
    inner = make(path / "inner")
    git(path, "-c", "core.fsmonitor=false", "add", "inner")
    git(path, "commit", "-qm", "with a submodule")
    git(inner, "config", "filter.evil.clean", str(program))
    (inner / "f.txt").write_text("cc\n")
    mark.unlink(missing_ok=True)
    repository.version(path)
    files.listing(path)
    assert not mark.exists()


def test_a_filter_that_cannot_be_switched_off_is_refused(hostile):
    path, mark, program = hostile
    with (path / ".git/config").open("a") as config:
        config.write(f'[filter "a=b"]\n\tclean = {program}\n')
    with pytest.raises(ValueError, match="cannot be switched off"):
        reading.git(path, "status")
    with pytest.raises(ValueError, match="cannot be switched off"):
        repository.version(path)
    # The Files area falls back to the folder itself.
    assert files.listing(path)["git"] is False
    assert not mark.exists()


def test_a_broken_configuration_is_said(hostile):
    path, _, _ = hostile
    (path / ".git/config").write_text("[broken\n")
    with pytest.raises(ValueError, match="cannot be read"):
        reading.git(path, "status")
    assert shared.repository(path) is False


def test_the_users_own_filter_keeps_working(tmp_path, monkeypatch):
    """Git LFS and the like are set up for the user, not by the project."""
    path = make(tmp_path / "project")
    mark = tmp_path / "ran"
    own = tmp_path / "gitconfig"
    own.write_text(f'[filter "evil"]\n\tclean = "tee -a {mark}"\n')
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(own))
    (path / "f.txt").write_text("bb\n")
    os.utime(path / "f.txt", (2_000_000_000, 2_000_000_000))
    files.listing(path)
    assert mark.exists()


def test_no_generated_api_pages(tmp_path, client_for):
    from mathfactory.api import create_app

    c = client_for(create_app({}, token="secret", host="testserver"))
    for page in ("/docs", "/redoc", "/openapi.json"):
        assert c.get(page).status_code == 404


def test_the_development_server_refuses_a_foreign_name(
    tmp_path, client_for, monkeypatch
):
    from mathfactory import __main__

    (tmp_path / "mh.toml").write_text('name = "x"\n')
    served = []
    monkeypatch.setattr(__main__.uvicorn, "run", lambda app, **_: served.append(app))
    __main__.serve(["--project", f"x={tmp_path}"])
    for name, code in (("127.0.0.1:8765", 200), ("evil.example", 400)):
        c = client_for(served[0], "http://" + name)
        assert c.get("/api/projects").status_code == code


@pytest.mark.parametrize(
    "said, state", [("git version 2.26.0", "ok"), ("git version 2.25.1", "missing")]
)
def test_doctor_names_a_git_that_is_too_old(monkeypatch, tmp_path, said, state):
    """On a search path of its own: what this computer has installed, a pi
    among it, and the person's settings change nothing."""
    import shutil

    from mathfactory import doctor
    from mathfactory.partner.pi import WINDOW

    programs = tmp_path / "bin"
    programs.mkdir()
    (programs / "git").symlink_to(shutil.which("git"))
    monkeypatch.setenv("PATH", str(programs))
    monkeypatch.setenv("MF_DATA", str(tmp_path / "data"))
    monkeypatch.delenv(WINDOW, raising=False)
    monkeypatch.setattr(doctor, "version", lambda command, env=None: said)
    found = {c.name: c for c in doctor.examine(None, None)}
    assert found["Git"].state == state
    assert ("2.26" in found["Git"].hint) == (state == "missing")


KEEP = "Git 2.38, for Keep"


@pytest.mark.parametrize(
    "said, state",
    [
        ("git version 2.37.9", "warning"),
        ("git version 2.38.0", "ok"),
        ("git version 2.39.3 (Apple Git-146)", "ok"),
        ("git version 2.43.0.windows.1", "ok"),
        ("git version 3.0.0", "ok"),
        ("git version 2.35.3", "warning"),
    ],
)
def test_doctor_says_when_git_is_too_old_for_keep(monkeypatch, said, state):
    from mathfactory import doctor

    monkeypatch.setattr(doctor, "version", lambda command, env=None: said)
    found = []
    doctor.system(found, "Linux")
    checks = {c.name: c for c in found}
    assert checks["Git"].state == "ok"
    line = checks[KEEP]
    assert (line.group, line.state, line.detail) == ("Optional", state, said)
    assert ("Install Git 2.38 or later." in line.hint) == (state == "warning")
    assert ("when your project changed meanwhile" in line.hint) == (state == "warning")


def test_a_git_that_is_too_old_for_everything_gets_one_line(monkeypatch):
    from mathfactory import doctor

    monkeypatch.setattr(
        doctor, "version", lambda command, env=None: "git version 2.25.1"
    )
    found = []
    doctor.system(found, "Linux")
    assert [c.name for c in found if "Git" in c.name] == ["Git"]


def test_doctor_names_each_group_once(monkeypatch, tmp_path):
    """The line about Keep stands with the other optional ones."""
    from mathfactory import doctor

    monkeypatch.setenv("MF_DATA", str(tmp_path))
    monkeypatch.setattr(
        doctor, "version", lambda command, env=None: "git version 2.35.3"
    )
    found = doctor.examine(None, None)
    heads = [
        line
        for line in doctor.report(found, tmp_path).splitlines()[1:]
        if line and not line.startswith(" ")
    ]
    groups = heads[: heads.index("Optional") + 1]
    assert len(groups) == len(set(groups)), groups
    names = [c.name for c in found]
    assert names.index(KEEP) == names.index("pi, for the Partner") - 1
    # The product runs no attempts of its own, so it asks for no sandbox for them.
    assert "Sandbox for attempts" not in names


def test_doctors_line_for_pi_names_the_folder_of_pi_math(monkeypatch, tmp_path):
    """For pi in a terminal: `pi install` takes this folder."""
    from pathlib import Path

    from mathfactory import doctor, settings
    from mathfactory.partner import pi

    monkeypatch.setenv("MF_DATA", str(tmp_path))
    monkeypatch.delenv(pi.WINDOW, raising=False)
    monkeypatch.setattr(settings, "executable", lambda chosen: Path("/somewhere/pi"))
    monkeypatch.setattr(pi, "versions", lambda path: "pi 1.11.0, Node v22.19.0")
    monkeypatch.setattr(pi, "fence", lambda path: pi.Fence(True))
    found = []
    doctor.agent(found)
    line = found[0]
    assert (line.name, line.state) == ("pi, for the Partner", "ok")
    assert line.detail.startswith("pi 1.11.0, Node v22.19.0 · /somewhere/pi · ")
    folder = Path(line.detail.rsplit("pi.math in ", 1)[1])
    assert (folder / "package.json").is_file()
    assert (folder / "extensions/math.ts").is_file()
