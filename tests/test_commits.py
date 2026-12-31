"""A commit on the mathematician's click (ADR 0024): exactly the ticked files,
checked first, signed when their Git signs, and nothing changed on a refusal."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

import bench
from mathfactory import commits, local
from mathfactory.api import create_app
from mathfactory.harness import HarnessAdapter

posix = pytest.mark.skipif(os.name != "posix", reason="the stand-in is a script")
pytestmark = posix
NAMED = (
    "[user]\n\tname = someone\n"
    "\temail = 1+someone@users.noreply.github.com\n"
    "[init]\n\tdefaultBranch = main\n"
)


def run(folder, *args, fine=(0,)):
    done = subprocess.run(
        ["git", "-C", str(folder), *args], capture_output=True, check=False
    )
    assert done.returncode in fine, done.stderr
    return done.stdout.decode()


def fake_mh(folder: Path, code=0, body="") -> str:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "mh"
    path.write_text(f"#!/bin/sh\n{body}\nexit {code}\n")
    path.chmod(0o755)
    return str(path)


@pytest.fixture
def git_home(tmp_path, monkeypatch):
    """A Git configuration of the test's own, never the computer's."""
    config = tmp_path / "gitconfig"
    config.write_text(NAMED)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)
    for name in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "EMAIL"):
        monkeypatch.delenv(name, raising=False)
    return config


@pytest.fixture
def made(tmp_path, git_home):
    folder = tmp_path / "odd"
    (folder / "blueprint").mkdir(parents=True)
    (folder / "mh.toml").write_text('name = "odd"\n')
    (folder / "a.md").write_text("one\ntwo\n")
    (folder / "gone.md").write_text("old\n")
    run(folder, "init", "-q")
    run(folder, "add", "-A")
    run(folder, "commit", "-q", "-m", "Start")
    return folder


@pytest.fixture
def mh(tmp_path):
    return fake_mh(tmp_path / "bin")


def chosen(folder, *paths, message="A sentence."):
    seen = {f["path"]: f["seen"] for f in commits.state(folder)["files"]}
    files = [{"path": p, "seen": seen.get(p, "x")} for p in paths]
    return commits.Commit(files=files, message=message, confirm=True)


def everything(folder):
    """What Git and the folder hold, to see that nothing changed."""
    index = folder / ".git/index"
    return (
        run(folder, "for-each-ref"),
        run(folder, "rev-parse", "HEAD", fine=(0, 128)),
        run(folder, "status", "--porcelain"),
        run(folder, "ls-files", "--stage"),
        index.exists(),
    )


def test_the_page_sees_what_is_not_committed(made):
    (made / "a.md").write_text("one\n2\n")
    (made / "gone.md").unlink()
    (made / "blueprint/step.md").write_text("---\nkind: lemma\ntitle: Step\n---\nx\n")
    found = commits.state(made)
    assert found["problem"] == "" and found["branch"] == "main"
    assert found["name"].startswith("someone <") and found["signs"] is False
    rows = {f["path"]: f for f in found["files"]}
    assert {p: f["change"] for p, f in rows.items()} == {
        "a.md": "changed",
        "gone.md": "removed",
        "blueprint/step.md": "new",
    }
    assert ["-", "two"] in rows["a.md"]["lines"] and ["+", "2"] in rows["a.md"]["lines"]
    assert rows["blueprint/step.md"]["title"] == "Step"
    assert all(f["ticked"] for f in rows.values())


def test_exactly_the_ticked_files_are_committed(made, mh):
    (made / "a.md").write_text("mine\n")
    (made / "gone.md").unlink()
    (made / "new [1].md").write_text("a name Git could read as a pattern\n")
    (made / "new 1.md").write_text("not this one\n")
    (made / "staged.md").write_text("staged by hand\n")
    run(made, "add", "staged.md")
    before = run(made, "rev-parse", "HEAD").strip()
    commit = commits.commit(
        made, chosen(made, "a.md", "gone.md", "new [1].md"), executable=mh
    )
    assert run(made, "rev-parse", "HEAD").strip() == commit
    assert run(made, "rev-parse", "HEAD^").strip() == before
    changed = run(made, "show", "--name-status", "--format=%s|%an", "HEAD")
    assert changed.split("\n")[0] == "A sentence.|someone"
    assert set(changed.strip().split("\n")[2:]) == {
        "M\ta.md",
        "D\tgone.md",
        "A\tnew [1].md",
    }
    # What was staged by hand is still staged, the rest is untouched.
    assert run(made, "status", "--porcelain") == 'A  staged.md\n?? "new 1.md"\n'


def test_the_first_commit_of_a_project(tmp_path, git_home, mh):
    folder = tmp_path / "fresh"
    folder.mkdir()
    (folder / "mh.toml").write_text('name = "fresh"\n')
    run(folder, "init", "-q")
    assert commits.state(folder)["first"] is True
    commits.commit(folder, chosen(folder, "mh.toml", message="Start"), executable=mh)
    assert run(folder, "log", "--format=%s") == "Start\n"
    assert run(folder, "status", "--porcelain") == ""


def test_a_record_with_an_error_is_not_committed(made, tmp_path):
    (made / "a.md").write_text("mine\n")
    before = everything(made)
    bad = fake_mh(tmp_path / "bad", 1, "echo 'step.md: no kind'")
    with pytest.raises(commits.Refused, match="step.md: no kind"):
        commits.commit(made, chosen(made, "a.md"), executable=bad)
    assert everything(made) == before


def test_a_file_that_changed_since_it_was_shown_stops_the_commit(made, tmp_path, mh):
    (made / "a.md").write_text("mine\n")
    asked = chosen(made, "a.md")
    (made / "a.md").write_text("meanwhile\n")
    before = everything(made)
    with pytest.raises(commits.Refused, match="changed since it was shown"):
        commits.commit(made, asked, executable=mh)
    # Also while MathHarness looks at the record.
    asked = chosen(made, "a.md")
    late = fake_mh(tmp_path / "late", 0, f"echo late > '{made}/a.md'")
    with pytest.raises(commits.Refused, match="changed since it was shown"):
        commits.commit(made, asked, executable=late)
    assert everything(made) == before


def test_only_files_that_differ_can_be_named(made, mh):
    (made / "a.md").write_text("mine\n")
    for path in ("mh.toml", "../gitconfig", "nowhere.md", ".git/config"):
        with pytest.raises(commits.Refused):
            commits.commit(made, chosen(made, path), executable=mh)


def test_no_program_of_the_project_runs(made, mh, tmp_path):
    """A project from somebody else can bring hooks and a signature program."""
    trap = tmp_path / "ran"
    program = fake_mh(tmp_path / "trap", 1, f"touch '{trap}'")
    hook = made / ".git/hooks/pre-commit"
    hook.parent.mkdir(exist_ok=True)
    shutil.copy(program, hook)
    run(made, "config", "gpg.program", program)
    run(made, "config", "filter.x.clean", program)
    (made / ".gitattributes").write_text("*.md filter=x\n")
    (made / "a.md").write_text("mine\n")
    commits.commit(made, chosen(made, "a.md", ".gitattributes"), executable=mh)
    assert not trap.exists()
    assert run(made, "show", "HEAD:a.md") == "mine\n"


needs_keys = pytest.mark.skipif(not shutil.which("ssh-keygen"), reason="no ssh-keygen")


def key(tmp_path, git_home, passphrase):
    place = tmp_path / "key"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", passphrase, "-f", str(place)],
        check=True,
    )
    with git_home.open("a") as config:
        config.write(
            f"[user]\n\tsigningkey = {place}.pub\n"
            "[gpg]\n\tformat = ssh\n[commit]\n\tgpgsign = true\n"
        )


@needs_keys
def test_it_is_signed_when_git_signs(made, mh, tmp_path, git_home):
    key(tmp_path, git_home, "")
    (made / "a.md").write_text("mine\n")
    assert commits.state(made)["signs"] is True
    commits.commit(made, chosen(made, "a.md"), executable=mh)
    assert "gpgsig -----BEGIN SSH SIGNATURE-----" in run(made, "cat-file", "-p", "HEAD")


@needs_keys
def test_a_signature_that_fails_leaves_everything_as_it_was(
    made, mh, tmp_path, git_home, monkeypatch
):
    key(tmp_path, git_home, "a passphrase")
    monkeypatch.setenv("SSH_ASKPASS", "/bin/false")
    monkeypatch.setenv("SSH_ASKPASS_REQUIRE", "force")
    monkeypatch.delenv("SSH_AUTH_SOCK", raising=False)
    (made / "a.md").write_text("mine\n")
    (made / "staged.md").write_text("by hand\n")
    run(made, "add", "staged.md")
    before = everything(made)
    with pytest.raises(commits.Refused, match="could not sign"):
        commits.commit(made, chosen(made, "a.md"), executable=mh)
    assert everything(made) == before


def test_what_is_not_ticked_beforehand(made):
    names = [".env", "deploy.pem", "notes/my-password.txt", "secretary.md", "plan.md"]
    for name in names:
        (made / name).parent.mkdir(exist_ok=True)
        (made / name).write_text("x")
    with (made / "large.bin").open("wb") as large:
        large.truncate(commits.LARGE + 1)
    inner = made / "inner"
    inner.mkdir()
    run(inner, "init", "-q")
    (inner / "f").write_text("x")
    run(inner, "add", "f")
    run(inner, "commit", "-q", "-m", "x")
    rows = {f["path"]: f for f in commits.state(made)["files"]}
    assert {p for p, f in rows.items() if f["ticked"]} == {"secretary.md", "plan.md"}
    assert {p for p, f in rows.items() if not f["possible"]} == {"inner/"}
    assert rows["large.bin"]["lines"] is None


def test_a_repository_inside_is_refused(made, mh):
    inner = made / "inner"
    inner.mkdir()
    run(inner, "init", "-q")
    (inner / "f").write_text("x")
    run(inner, "add", "f")
    run(inner, "commit", "-q", "-m", "x")
    with pytest.raises(commits.Refused, match="repository of its own"):
        commits.commit(made, chosen(made, "inner/"), executable=mh)


def test_where_no_commit_can_be_made(made, tmp_path, git_home):
    (made / "a.md").write_text("mine\n")
    # Half a merge.
    (made / ".git/MERGE_HEAD").write_text("0" * 40 + "\n")
    assert "a merge is not finished" in commits.state(made)["problem"]
    (made / ".git/MERGE_HEAD").unlink()
    # No branch.
    run(made, "checkout", "-q", "--detach")
    assert "not on a branch" in commits.state(made)["problem"]
    # Inside another repository, and none at all.
    inside = made / "inside"
    inside.mkdir()
    assert "inside another Git repository" in commits.state(inside)["problem"]
    plain = tmp_path / "plain"
    plain.mkdir()
    assert "not a Git repository" in commits.state(plain)["problem"]


def test_a_conflict_is_named(made):
    run(made, "checkout", "-q", "-b", "other")
    (made / "a.md").write_text("theirs\n")
    run(made, "commit", "-q", "-am", "theirs")
    run(made, "checkout", "-q", "main")
    (made / "a.md").write_text("mine\n")
    run(made, "commit", "-q", "-am", "mine")
    run(made, "merge", "-q", "other", fine=(1,))
    (made / ".git/MERGE_HEAD").unlink()
    assert "a.md" in commits.state(made)["problem"]


def test_a_name_for_this_project_only(made, mh, git_home):
    git_home.write_text("")
    (made / "a.md").write_text("mine\n")
    assert commits.state(made)["name"] == ""
    with pytest.raises(commits.Refused, match="does not know your name"):
        commits.commit(made, chosen(made, "a.md"), executable=mh)
    for name, email in (("", "a@b"), ("A <b>", "a@b"), ("A\nb", "a@b"), ("A", "no")):
        with pytest.raises(commits.Refused):
            commits.set_name(made, commits.Name(name=name, email=email))
    said = commits.set_name(made, commits.Name(name="A", email="a@example.invalid"))
    assert said == "A <a@example.invalid>"
    assert git_home.read_text() == ""
    # A name that is there is not replaced.
    with pytest.raises(commits.Refused, match="knows your name"):
        commits.set_name(made, commits.Name(name="B", email="b@example.invalid"))
    commits.commit(made, chosen(made, "a.md"), executable=mh)
    assert run(made, "log", "-1", "--format=%an <%ae>").strip() == said


def test_the_routes_need_the_private_link_and_a_yes(made, tmp_path, mh, client_for):
    library = local.Library(tmp_path / "data")
    key = library.add(made)
    app = create_app(
        dict(library.paths),
        HarnessAdapter(mh),
        token="made-up",
        host="testserver",
        library=library,
    )
    c = client_for(app)
    base = f"/api/projects/{key}/uncommitted"
    assert c.get(base).status_code == 401
    c.headers.update({"Authorization": "Bearer made-up"})
    (made / "a.md").write_text("mine\n")
    file = c.get(base).json()["files"][0]
    body = {
        "files": [{"path": file["path"], "seen": file["seen"]}],
        "message": "Mine",
    }
    assert c.post(base + "/commit", json=body).status_code == 422
    done = c.post(base + "/commit", json={**body, "confirm": True})
    assert done.status_code == 200, done.text
    assert run(made, "rev-parse", "HEAD").strip() == done.json()["commit"]
    again = c.post(base + "/commit", json={**body, "confirm": True})
    assert again.status_code == 409
    # Read only, without the private link: there is no such route.
    plain = client_for(create_app({"odd": made}, HarnessAdapter(mh)))
    assert plain.get("/api/projects/odd/uncommitted").status_code == 404


@pytest.mark.skipif(not bench.MH, reason="MathHarness is not installed (MF_MH)")
def test_with_mathharness_itself(tmp_path, git_home):
    folder = tmp_path / "real"
    subprocess.run(
        [bench.MH, "init", str(folder)], check=True, stdout=subprocess.DEVNULL
    )
    files = [f["path"] for f in commits.state(folder)["files"]]
    commits.commit(folder, chosen(folder, *files, message="Start"), executable=bench.MH)
    (folder / "blueprint/bad.md").write_text("no header\n")
    before = everything(folder)
    with pytest.raises(commits.Refused, match="MathHarness found an error"):
        commits.commit(folder, chosen(folder, "blueprint/bad.md"), executable=bench.MH)
    assert everything(folder) == before
