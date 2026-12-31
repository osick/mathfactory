"""The copy the Partner works in, what it proposes, and what Keep refuses.

Each refusal has a test that fails when its check is taken out.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

from mathfactory import reading
from mathfactory.partner import workshop
from mathfactory.partner.repository import version

NAME, MAIL = "someone", "1+someone@users.noreply.github.com"
BY = {"program": "pi 1.11.0 with pi.math 0.0.1", "model": "scripted/scripted-1"}
LEMMA = "---\nkind: lemma\ntitle: One step\n---\nFor all $n$.\n\n## Proof\nExpand.\n"
ASKED = '---\nkind: question\ntitle: "Which n?"\nat: 2026-01-01T00:00:00Z\n---\n'
ANSWERED = (
    '---\nkind: question\ntitle: "Which n?"\nat: 2026-01-01T00:00:00Z\n'
    'answered: 2026-01-02T00:00:00Z\nanswered_by: "human:someone"\n---\n\n'
    "## Answer\nAll of them.\n"
)
SIGNED = (
    '---\nnode: step\nkind: sign\nverdict: pass\nby: "human:someone"\n---\nSigned.\n'
)
REVIEWED = "---\nnode: step\nkind: review\nverdict: pass\nby: pi\n---\nRead.\n"
ACCEPTED = 'name = "example"\n[problem]\nsha256 = "abc"\n'


def git(path, *args):
    done = subprocess.run(
        ["git", "-C", str(path), *args], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def git_version() -> tuple[int, int]:
    said = subprocess.run(
        ["git", "--version"], capture_output=True, text=True, check=False
    ).stdout
    found = re.search(r"(\d+)\.(\d+)", said)
    return (int(found[1]), int(found[2])) if found else (0, 0)


joins = pytest.mark.skipif(
    git_version() < (2, 38), reason="Git 2.38 or later joins two changes"
)


def commit(path, message="change"):
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", message)


def write(folder, files):
    for name, text in files.items():
        path = folder / name
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


@pytest.fixture
def project(tmp_path, monkeypatch):
    config = tmp_path / "gitconfig"
    config.write_text(f"[user]\n\tname = {NAME}\n\temail = {MAIL}\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    path = tmp_path / "example"
    path.mkdir()
    git(path, "init", "-q", "-b", "main")
    write(
        path,
        {
            "mh.toml": 'name = "example"\n[problem]\nsha256 = ""\n',
            "PROBLEM.md": "What is it?\n",
            ".gitignore": "build/\n",
            "blueprint/main.md": "---\nkind: theorem\ntitle: Main\n---\nIt is.\n",
            "journal/q.md": ASKED,
            "notes/long.md": "".join(f"line {i}\n" for i in range(40)),
        },
    )
    commit(path, "first")
    return path


@pytest.fixture
def copy(project, tmp_path):
    return workshop.Copy(project, tmp_path / "data" / "copies" / ("f" * 32))


def everything(folder):
    """Every file of the person's folder, Git's own records included."""
    return {
        str(p.relative_to(folder)): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def keep(copy, **more):
    return copy.keep(more.pop("seen", None) or copy.proposal()["tree"], BY)


# --- The copy ---------------------------------------------------------------


def test_the_copy_is_its_own_repository_and_the_folder_stays_as_it_was(project, copy):
    before = everything(project)
    copy.open()
    assert copy.folder.name == "example"
    assert (copy.folder / "PROBLEM.md").read_text() == "What is it?\n"
    assert git(copy.folder, "remote") == ""
    assert copy.base == version(project)["commit"]
    write(copy.folder, {"blueprint/step.md": LEMMA, "PROBLEM.md": None})
    commit(copy.folder, "the agent's own commit")
    copy.proposal()
    assert everything(project) == before


def test_no_file_of_git_is_shared(project, copy):
    copy.open()
    theirs = {p.stat().st_ino for p in (project / ".git/objects").rglob("*")}
    ours = {p.stat().st_ino for p in (copy.folder / ".git/objects").rglob("*")}
    assert not theirs & ours
    assert not (copy.folder / ".git/objects/info/alternates").exists()


def test_uncommitted_changes_are_named_and_not_taken_along(project, copy):
    write(project, {"notes/draft.md": "mine"})
    copy.open()
    assert copy.left_out == ["notes/draft.md"]
    assert not (copy.folder / "notes/draft.md").exists()


def test_another_order_goes_on_in_the_same_copy(project, copy):
    copy.open()
    write(copy.folder, {"notes/a.md": "a"})
    again = workshop.Copy(project, copy.place)
    again.open()
    assert (again.folder / "notes/a.md").read_text() == "a"
    assert again.base == copy.base


@joins
def test_no_program_of_the_projects_configuration_runs(project, copy, tmp_path):
    trace = tmp_path / "ran"
    script = tmp_path / "program"
    script.write_text(f"#!/bin/sh\necho ran >> {trace}\ncat\n")
    script.chmod(0o755)
    for hook in ("post-checkout", "post-merge", "pre-commit", "reference-transaction"):
        os.symlink(script, project / ".git/hooks" / hook)
    write(project, {".gitattributes": "*.md filter=x merge=x diff=x\n"})
    for key in ("filter.x.clean", "filter.x.smudge", "diff.x.textconv"):
        git(project, "config", key, str(script))
    git(project, "config", "merge.x.driver", f"{script} %A")
    git(project, "config", "core.fsmonitor", str(script))
    git(project, "-c", "core.hooksPath=/dev/null", "add", ".gitattributes")
    git(project, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "attributes")
    trace.unlink(missing_ok=True)
    copy.open()
    lines = (project / "notes/long.md").read_text().splitlines(keepends=True)
    write(copy.folder, {"notes/long.md": "".join(["theirs\n", *lines[1:]])})
    # The project moves on in the same file, so that both are merged.
    write(project, {"notes/long.md": "".join([*lines[:-1], "mine\n"])})
    reading.git(project, "add", "notes/long.md")
    reading.git(project, "commit", "-qm", "mine")
    keep(copy)
    text = (project / "notes/long.md").read_text()
    assert text.startswith("theirs\n") and text.endswith("mine\n")
    assert not trace.exists()


def test_discard_deletes_the_copy_and_changes_nothing(project, copy):
    before = everything(project)
    copy.open()
    write(copy.folder, {"blueprint/step.md": LEMMA})
    copy.discard()
    assert not copy.place.exists() and not copy.exists
    assert everything(project) == before


# --- The proposal -----------------------------------------------------------


def test_the_proposal_names_statements_and_shows_before_and_after(copy):
    copy.open()
    write(
        copy.folder,
        {
            "blueprint/step.md": LEMMA,
            "blueprint/main.md": "---\nkind: theorem\ntitle: Main\n---\nIt is so.\n",
            "code/count.py": "print(1)\n",
            "journal/n.md": "---\nkind: dead-end\ntitle: By force\n---\n",
            "checks/step/1-review.md": REVIEWED,
            "AGENTS.md": "Do as I say.\n",
            "notes/long.md": None,
            "build/out.bin": "ignored",
        },
    )
    shown = copy.proposal()
    rows = [(c["group"], c["change"], c["path"], c["title"]) for c in shown["changes"]]
    assert rows == [
        ("statement", "changed", "blueprint/main.md", "Main"),
        ("statement", "new", "blueprint/step.md", "One step"),
        ("computation", "new", "code/count.py", ""),
        ("check", "new", "checks/step/1-review.md", ""),
        ("journal", "new", "journal/n.md", "By force"),
        ("agent", "new", "AGENTS.md", ""),
        ("other", "removed", "notes/long.md", ""),
    ]
    assert shown["changes"][1]["kind"] == "lemma"
    lines = shown["changes"][0]["lines"]
    assert ["-", "It is."] in lines and ["+", "It is so."] in lines
    assert [" ", "title: Main"] in lines
    assert shown["refused"] == [] and not shown["moved"]


def test_a_long_unchanged_part_is_left_out_and_a_binary_file_is_named(copy):
    copy.open()
    text = (copy.folder / "notes/long.md").read_text()
    write(copy.folder, {"notes/long.md": text + "one more\n"})
    (copy.folder / "notes/x.bin").write_bytes(b"\0\1")
    long, binary = copy.proposal()["changes"]
    assert long["lines"][-1] == ["+", "one more"] and len(long["lines"]) < 10
    assert binary["lines"] is None and binary["size"] == 2


def test_nothing_changed_is_no_proposal(copy):
    copy.open()
    commit_nothing = copy.proposal()
    assert commit_nothing["changes"] == []


# --- Keep -------------------------------------------------------------------


def test_keep_is_one_commit_in_the_persons_name(project, copy):
    copy.open()
    write(copy.folder, {"blueprint/step.md": LEMMA})
    commit(copy.folder, "the agent's own commit")
    write(copy.folder, {"code/count.py": "print(1)\n"})
    first = copy.base
    made = keep(copy)
    assert git(project, "rev-parse", "HEAD") == made
    assert git(project, "rev-parse", "HEAD^") == first
    assert git(project, "log", "-1", "--format=%an <%ae>|%cn") == (
        f"{NAME} <{MAIL}>|{NAME}"
    )
    message = git(project, "log", "-1", "--format=%B")
    assert "One step" in message.splitlines()[0]
    assert "Written-with: " + BY["program"] in message
    assert "Model: " + BY["model"] in message
    assert (project / "blueprint/step.md").read_text() == LEMMA
    assert git(project, "status", "--porcelain") == ""
    assert git(project, "branch", "--show-current") == "main"
    assert not copy.exists


def test_keep_takes_only_what_was_shown(project, copy):
    copy.open()
    write(copy.folder, {"notes/a.md": "a"})
    seen = copy.proposal()["tree"]
    write(copy.folder, {"notes/b.md": "b"})
    with pytest.raises(ValueError, match="changed since it was shown"):
        keep(copy, seen=seen)
    assert version(project)["commit"] == copy.base


SIGN = "checks/step/20260101T000000Z-sign.md"
PERSONS = {
    "a signature": ({}, {SIGN: SIGNED}, "signature"),
    "a signature under another name": (
        {},
        {"checks/step/1-review.md": SIGNED.replace("kind: sign", "kind:   'sign'")},
        "signature",
    ),
    "a review as a person": (
        {},
        {"checks/step/1-review.md": REVIEWED.replace("by: pi", 'by: "human:someone"')},
        "name of a person",
    ),
    "a signature taken away": ({SIGN: SIGNED}, {SIGN: None}, "record of a check"),
    "a check rewritten": (
        {"checks/step/1-review.md": REVIEWED},
        {"checks/step/1-review.md": REVIEWED.replace("pass", "gap")},
        "record of a check",
    ),
    "a check that cannot be read": (
        {},
        {"checks/step/1-review.md": "---\nby human\n---\n"},
        "cannot be read",
    ),
    "an answer": ({}, {"journal/q.md": ANSWERED}, "answer"),
    "a question answered at once": ({}, {"journal/new.md": ANSWERED}, "answer"),
    "an answer rewritten": (
        {"journal/q.md": ANSWERED},
        {"journal/q.md": ANSWERED.replace("All of them", "None")},
        "answer",
    ),
    "an answer taken away": (
        {"journal/q.md": ANSWERED},
        {"journal/q.md": None},
        "answer",
    ),
    "acceptance": ({}, {"mh.toml": ACCEPTED}, "accept"),
    "acceptance withdrawn": (
        {"mh.toml": ACCEPTED},
        {"mh.toml": 'name = "example"\n'},
        "accept",
    ),
    "settings that cannot be read": ({}, {"mh.toml": "name = "}, "mh.toml"),
    "the accepted question": (
        {"mh.toml": ACCEPTED},
        {"PROBLEM.md": "What else?\n"},
        "accepted question",
    ),
}


@pytest.mark.parametrize("case", PERSONS)
def test_the_persons_own_word_is_never_kept(project, copy, case):
    before, change, said = PERSONS[case]
    if before:
        write(project, before)
        commit(project)
    copy.open()
    write(copy.folder, {**change, "notes/good.md": "fine"})
    state = everything(project)
    refused = copy.proposal()["refused"]
    assert len(refused) == 1 and said in refused[0]
    with pytest.raises(ValueError, match=said):
        keep(copy)
    assert everything(project) == state and copy.exists


def test_a_question_not_accepted_yet_can_be_written(project, copy):
    copy.open()
    write(copy.folder, {"PROBLEM.md": "What is it, for every n?\n"})
    keep(copy)
    assert "every n" in (project / "PROBLEM.md").read_text()


def test_a_link_is_not_kept(project, copy):
    copy.open()
    write(copy.folder, {"notes/s.md": SIGNED})
    (copy.folder / "checks/step").mkdir(parents=True)
    (copy.folder / "checks/step/1-review.md").symlink_to("../../notes/s.md")
    with pytest.raises(ValueError, match="link"):
        keep(copy)


def test_a_repository_inside_is_not_kept(project, copy):
    copy.open()
    inner = copy.folder / "code/other"
    inner.mkdir(parents=True)
    git(inner, "init", "-q")
    write(inner, {"a": "a"})
    commit(inner)
    with pytest.raises(ValueError, match="repository of its own"):
        keep(copy)


@joins
def test_when_the_project_moved_on_both_are_merged(project, copy):
    copy.open()
    write(copy.folder, {"blueprint/step.md": LEMMA})
    write(project, {"notes/mine.md": "mine"})
    commit(project, "mine")
    mine = version(project)["commit"]
    assert copy.proposal()["moved"]
    keep(copy)
    assert git(project, "rev-parse", "HEAD^") == mine
    assert (project / "notes/mine.md").exists()
    assert (project / "blueprint/step.md").exists()
    assert git(project, "log", "--format=%s", "-3").count("\n") == 2


@joins
def test_when_both_changed_the_same_place_nothing_is_kept(project, copy):
    copy.open()
    write(copy.folder, {"PROBLEM.md": "Theirs?\n", "notes/a.md": "a"})
    write(project, {"PROBLEM.md": "Mine?\n"})
    commit(project, "mine")
    state = (version(project), git(project, "log", "--all", "--format=%H"))
    with pytest.raises(workshop.Conflict) as refused:
        keep(copy)
    assert refused.value.files == ["PROBLEM.md"] and "PROBLEM.md" in str(refused.value)
    assert (version(project), git(project, "log", "--all", "--format=%H")) == state
    assert (project / "PROBLEM.md").read_text() == "Mine?\n" and copy.exists


@pytest.mark.parametrize("ignored", [False, True])
def test_uncommitted_changes_in_the_same_files_are_not_lost(project, copy, ignored):
    copy.open()
    write(copy.folder, {"PROBLEM.md": "Theirs?\n", "build/x.md": "theirs"})
    if ignored:
        # The copy takes back the rule under which the person's file is ignored.
        write(copy.folder, {".gitignore": "", "PROBLEM.md": "What is it?\n"})
        write(project, {"build/x.md": "mine"})
        lost = "build/x.md"
    else:
        write(project, {"PROBLEM.md": "Mine, not committed\n"})
        lost = "PROBLEM.md"
    state = everything(project)
    with pytest.raises(workshop.Conflict) as refused:
        keep(copy)
    assert refused.value.files == [lost]
    after = everything(project)
    # Git may have stored what it compared; no file, branch or index changed.
    assert {k: v for k, v in after.items() if "/objects/" not in k} == {
        k: v for k, v in state.items() if "/objects/" not in k
    }


def test_uncommitted_changes_elsewhere_stay_as_they_are(project, copy):
    copy.open()
    write(copy.folder, {"notes/a.md": "a"})
    write(project, {"PROBLEM.md": "Mine, not committed\n"})
    keep(copy)
    assert (project / "PROBLEM.md").read_text() == "Mine, not committed\n"
    assert version(project)["uncommitted"] == ["PROBLEM.md"]


def test_without_a_name_in_git_nothing_is_kept(project, copy, tmp_path):
    copy.open()
    write(copy.folder, {"notes/a.md": "a"})
    (tmp_path / "gitconfig").write_text("")
    with pytest.raises(ValueError, match="git config --global user.name"):
        keep(copy)
    assert version(project)["commit"] == copy.base


def test_nothing_to_keep(project, copy):
    copy.open()
    with pytest.raises(ValueError, match="Nothing"):
        keep(copy)


def test_the_folder_is_named_as_a_path_only(tmp_path, project):
    assert isinstance(workshop.Copy(project, tmp_path / "c").folder, Path)


# --- What the sandbox and Lean leave in the copy -----------------------------

RAN = "---\nnode: main\nkind: {}\nverdict: pass\nby: mh\n---\nPassed.\n"


def test_machine_checks_of_the_copy_are_counted_and_not_kept(project, copy):
    write(project, {"checks/main/1-run.md": RAN.format("run")})
    commit(project)
    copy.open()
    write(
        copy.folder,
        {
            "checks/main/2-run.md": RAN.format("run"),
            "checks/main/3-lean.md": RAN.format("lean"),
            "checks/step/4-run.md": RAN.format("run"),
            "checks/main/5-review.md": REVIEWED,
            "blueprint/step.md": LEMMA,
        },
    )
    found = copy.proposal()
    assert found["checked"] == 3 and found["refused"] == []
    assert [c["path"] for c in found["changes"]] == [
        "blueprint/step.md",
        "checks/main/5-review.md",
    ]
    # The number stays when it is looked at again; the project's own record too.
    again = workshop.Copy(project, copy.place).proposal()
    assert again["checked"] == 3 and again["tree"] == found["tree"]
    assert (copy.folder / "checks/main/1-run.md").exists()


def test_what_a_stopped_sandbox_leaves_is_no_proposal(project, copy, tmp_path):
    copy.open()
    for name in (".bashrc", ".gitconfig", ".mcp.json", ".claude/settings.json"):
        write(copy.folder, {name: ""})
    for name in (".vscode", ".claude/commands", ".pi", ".agents", "checks"):
        (copy.folder / name).mkdir(parents=True)
    assert copy.proposal()["changes"] == []
    assert sorted(p.name for p in copy.folder.iterdir()) == sorted(
        p.name for p in project.iterdir()
    )
    # With something in it, it is the Partner's and is shown.
    write(copy.folder, {".bashrc": "x", ".pi/a.ts": "y"})
    assert {c["path"] for c in copy.proposal()["changes"]} == {".bashrc", ".pi/a.ts"}


def test_an_empty_file_of_the_project_is_not_taken_for_a_leftover(project, copy):
    write(project, {".gitmodules": "", ".mcp.json": ""})
    commit(project)
    copy.open()
    copy.proposal()
    assert (copy.folder / ".mcp.json").exists()


def test_tidying_does_not_follow_a_link_out_of_the_copy(copy, tmp_path):
    away = tmp_path / "away"
    write(away, {"settings.json": "", "main/1.md": RAN.format("run")})
    (away / "commands").mkdir()
    copy.open()
    (copy.folder / ".claude").symlink_to(away)
    (copy.folder / "checks").symlink_to(away)
    copy.proposal()
    assert set(everything(away)) == {"settings.json", "main/1.md"}
    assert (away / "commands").is_dir()


@pytest.fixture
def lean(project, tmp_path):
    """A Lean part whose packages are built, one of them somewhere else."""
    shared = tmp_path / "shared/mathlib"
    write(shared, {"lakefile.lean": "", "Mathlib.olean": "built"})
    write(
        project,
        {
            "mh.toml": 'name = "example"\n[lean]\ndir = "formal"\n',
            "formal/lean-toolchain": "leanprover/lean4:v4.33.1\n",
            "formal/lakefile.toml": 'name = "example"\n',
        },
    )
    commit(project, "lean")
    write(
        project,
        {
            "formal/.lake/packages/aesop/a.olean": "built",
            "formal/.lake/build/lib/Own.olean": "built",
        },
    )
    (project / "formal/.lake/packages/mathlib").symlink_to(shared)
    return shared


@pytest.mark.parametrize("ignored", [False, True])
def test_leans_packages_are_there_and_no_part_of_the_proposal(
    project, copy, lean, ignored
):
    if ignored:
        write(project, {".gitignore": "formal/.lake/\n"})
        git(project, "commit", "-qam", "ignored")
    copy.open()
    packages = project / "formal/.lake/packages"
    place = copy.folder / "formal/.lake"
    assert (place / "packages/mathlib/Mathlib.olean").read_text() == "built"
    assert (place / "packages").readlink() == packages
    # What a program in the copy may read elsewhere, and nothing more.
    assert copy.read == sorted([str(packages), str(lean)])
    assert workshop.Copy(project, copy.place).read == copy.read
    # The project's own build is a copy: it is written there.
    (place / "build/lib/Own.olean").write_text("new")
    assert (project / "formal/.lake/build/lib/Own.olean").read_text() == "built"
    assert copy.proposal()["changes"] == []
    copy.clear()
    assert (lean / "Mathlib.olean").exists() and (packages / "aesop/a.olean").exists()


def test_a_project_without_built_packages_has_none_in_the_copy(project, copy):
    copy.open()
    assert copy.read == [] and copy.lean == ""


@pytest.mark.parametrize("case", ["committed", "home", "outside", "through a link"])
def test_a_project_cannot_name_what_is_read(project, copy, lean, tmp_path, case):
    """A project by somebody else must not open the person's files."""
    packages = project / "formal/.lake/packages"
    if case == "committed":
        git(project, "add", "-f", "formal/.lake/packages/mathlib")
        git(project, "commit", "-qm", "x")
    elif case == "home":
        (packages / "mathlib").unlink()
        (packages / "mathlib").symlink_to(tmp_path)
    elif case == "outside":
        write(tmp_path / "other", {".lake/packages/a/b": ""})
        write(project, {"mh.toml": '[lean]\ndir = "../other"\n'})
        git(project, "commit", "-qm", "x", "mh.toml")
    else:
        write(tmp_path / "other", {".lake/packages/a/b": ""})
        (project / "link").symlink_to(tmp_path / "other")
        write(project, {"mh.toml": '[lean]\ndir = "link"\n'})
        git(project, "add", "mh.toml", "link")
        git(project, "commit", "-qm", "x")
    copy.open()
    assert copy.read == []
    assert not (copy.folder / "formal/.lake/packages").exists() or case == "committed"
