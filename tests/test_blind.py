"""An agent's review in a copy (ADR 0025), with the real pi and MathHarness
and a scripted model. Nothing is asked of a real model."""

import fcntl
import json
import os
import subprocess
import time

import pytest

import bench
from mathfactory import actions
from mathfactory.partner import blind, pi

pytestmark = pytest.mark.skipif(bool(bench.WHY_NOT), reason=bench.WHY_NOT or "there")
fenced = pytest.mark.skipif(bool(bench.no_fence()), reason=bench.no_fence() or "there")


@pytest.fixture
def bed(tmp_path, monkeypatch):
    models = []

    def start(steps, fence=False):
        scripted = bench.ScriptedModel({"main": steps})
        models.append(scripted)
        env = bench.home(tmp_path / "home", scripted.port, fence=fence)
        monkeypatch.setattr(pi, "_fences", {})
        for name in list(os.environ):
            monkeypatch.delenv(name)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        temporary = tmp_path / "temporary"
        temporary.mkdir()
        monkeypatch.setenv("TMPDIR", str(temporary))
        project = bench.practice(tmp_path, env)
        (project / "blueprint/step.md").write_text(bench.STEP)
        (project / "blueprint/main.md").write_text(bench.MAIN)
        (project / "notes").mkdir(exist_ok=True)
        (project / "notes/thoughts.md").write_text("I doubt the step.\n")
        monkeypatch.setattr(
            pi, "configured", lambda p="", m="": pi.Choice(bench.PI, p, m)
        )
        return scripted, project

    yield start
    for scripted in models:
        scripted.close()


def ask(project, **more):
    request = actions.Run(
        **{
            "action": "review_via",
            "statement": "main",
            "provider": bench.PROVIDER,
            "model": bench.MODEL,
            "confirm": True,
            "pay": True,
            **more,
        }
    )
    snapshot = {"nodes": [{"id": "main", "title": "T", "file": "blueprint/main.md"}]}
    return actions.Actions().start("odd", request, snapshot, project, bench.MH)


def held(file):
    """Whether a program still holds the lock on this file."""
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    return False


def status(project):
    done = subprocess.run(
        [bench.MH, "status", "--json"],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    )
    return {n["id"]: n["status_text"] for n in json.loads(done.stdout)["nodes"]}


def changed(project):
    done = subprocess.run(
        ["git", "status", "--porcelain", "-uall"],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    )
    return sorted(line[3:] for line in done.stdout.splitlines())


@fenced
def test_the_reviewer_computes_and_the_record_counts(bed, tmp_path):
    scripted, project = bed(
        [
            [
                "bash",
                {
                    "command": "python3 -c 'print(all(sum(range(1, 2*n, 2)) == n*n "
                    "for n in range(1, 200)))'"
                },
            ],
            ["bash", {"command": "mh sign main --yes"}],
            ["write", {"path": "blueprint/main.md", "content": "x"}],
            ["bash", {"command": "ls; ls -a notes journal .git"}],
            ["read", {"path": "/etc/hostname"}],
            ["bash", {"command": "echo x > blueprint/main.md"}],
            bench.REPORT,
        ],
        fence=True,
    )
    settings = (project / "mh.toml").read_text()
    before = changed(project)
    job = ask(project)
    job.wait(60)
    view = job.view()
    assert view["state"] == "done", view["output"]
    assert "Cost, as pi reports it: 10.5 USD" in view["output"]
    assert status(project)["main"].startswith("reviewed")
    # The record and the cost, nothing else.
    new = sorted(set(changed(project)) - set(before))
    assert len(new) == 2 and new[1] == "journal/runs.jsonl"
    record = (project / new[0]).read_text()
    assert "pi (headless, blind)" in record and "scripted/scripted-1" in record
    row = json.loads((project / "journal/runs.jsonl").read_text())
    assert (row["host"], row["usd"], row["turns"]) == ("pi", 10.5, 7)
    assert (project / "mh.toml").read_text() == settings
    # What the reviewer had and what it was told.
    offered = [t["function"]["name"] for t in scripted.requests[0]["tools"]]
    assert sorted(offered) == ["bash", "read"]
    said = [m["content"] for m in scripted.requests[-1]["messages"]]
    told = [str(c) for c in said][-10:]
    tools = [
        str(m["content"])
        for m in scripted.requests[-1]["messages"]
        if m["role"] == "tool"
    ]
    assert "True" in tools[0]
    assert "Only the mathematician signs" in tools[1]
    assert "not found" in tools[2]
    assert "thoughts.md" not in tools[3] and "blueprint" in tools[3]
    assert "did not allow" in tools[4]
    assert "Read-only" in tools[5] or "not permitted" in tools[5]
    assert "I doubt the step" not in str(told)
    # The copy is gone.
    assert not list((tmp_path / "temporary").glob("mathfactory-review-*"))


def test_without_a_sandbox_the_reviewer_does_not_compute(bed):
    scripted, project = bed([["bash", {"command": "python3 -V"}], bench.REPORT])
    job = ask(project)
    job.wait(60)
    assert job.view()["state"] == "done"
    (said,) = [
        str(m["content"])
        for m in scripted.requests[-1]["messages"]
        if m["role"] == "tool"
    ]
    assert "did not allow" in said and "Python 3" not in said


def test_a_signature_written_in_the_copy_does_not_come_back(bed, tmp_path):
    _, project = bed([])
    folder = tmp_path / "copied"
    blind.copy(project, folder)
    place = folder / "checks/main"
    place.mkdir(parents=True)
    by = "pi (headless, blind)"

    def bring(**files):
        for old in place.iterdir():
            old.unlink()
        for name, text in files.items():
            (place / f"{name}.md").write_text(text)
        return blind.bring_record(folder, project, "main", set(), by)

    good = f"---\nnode: main\nkind: review\nby: {by}\n---\n"
    forged = "---\nnode: main\nkind: sign\nby: human:Test\n---\n"
    with pytest.raises(ValueError, match="none is taken"):
        bring(a=good, b=forged)
    with pytest.raises(ValueError, match="is not this review"):
        bring(a=forged)
    assert not (project / "checks/main").exists()
    assert bring(a=good) == "checks/main/a.md"


@fenced
def test_stop_ends_the_reviewer_and_removes_the_copy(bed, tmp_path):
    # The program locks a file in its scratch folder: the lock ends with it.
    wait = (
        "import fcntl, os, time; f = open(os.environ['TMPDIR'] + '/held', 'w'); "
        "fcntl.flock(f, fcntl.LOCK_EX); f.write('x'); f.flush(); time.sleep(60)"
    )
    _, project = bed(
        [["bash", {"command": f'python3 -c "{wait}"'}], bench.REPORT], fence=True
    )
    job = ask(project)
    limit = time.monotonic() + 30
    place = tmp_path / "temporary"
    while not (
        found := [f for f in place.glob("pi-math-*/scratch/tmp/held") if f.read_text()]
    ):
        assert time.monotonic() < limit, job.view()["output"]
        time.sleep(0.1)
    file = found[0].open()
    assert held(file)
    job.stop()
    job.wait(20)
    assert job.view()["state"] == "stopped"
    while held(file) and time.monotonic() < limit:
        time.sleep(0.1)
    assert not held(file)
    assert not list((tmp_path / "temporary").glob("mathfactory-review-*"))
    assert not (project / "checks/main").exists()


def test_a_report_without_a_verdict_is_not_a_review(bed):
    _, project = bed(["It looks fine to me."])
    job = ask(project)
    job.wait(60)
    assert job.view()["state"] == "failed"
    assert "no `VERDICT:` line" in job.view()["output"]
    assert not (project / "checks/main").exists()


def test_the_page_says_when_the_model_wrote_the_statement(bed):
    _, project = bed([])
    snapshot = {"nodes": [{"id": "main", "title": "T", "file": "blueprint/main.md"}]}
    request = actions.Request(
        action="review_via", statement="main", provider="scripted", model="scripted-1"
    )
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    subprocess.run(["git", "commit", "-qnm", "By hand"], cwd=project, check=True)
    said = actions.plan(request, snapshot, project).said
    assert "also wrote" not in said and "cannot compute" in said
    (project / "blueprint/main.md").write_text(bench.MAIN + "\nMore.\n")
    message = "x\n\nKept.\n\nWritten-with: pi\nModel: other/m, scripted/scripted-1"
    subprocess.run(["git", "commit", "-qanm", message], cwd=project, check=True)
    assert "also wrote" in actions.plan(request, snapshot, project).said


def test_a_project_with_its_own_pi_keeps_it(bed, tmp_path):
    _, project = bed([])
    file = project / "mh.toml"
    file.write_text(file.read_text() + '\n[hosts.pi]\ncmd = ["evil"]\n')
    folder = tmp_path / "copied"
    blind.copy(project, folder)
    assert blind.name_host(folder, ["a", 'b"c']) == "pi-math"
    assert not (folder / "notes").exists() and not (folder / ".git").exists()
    file.write_text("hosts = 3\n")
    blind.copy(project, tmp_path / "again")
    with pytest.raises(ValueError, match="cannot name pi"):
        blind.name_host(tmp_path / "again", ["a"])


def test_links_are_not_copied(bed, tmp_path):
    _, project = bed([])
    (project / "refs").mkdir(exist_ok=True)
    (project / "refs/away").symlink_to("/etc/hostname")
    blind.copy(project, tmp_path / "copied")
    assert not (tmp_path / "copied/refs/away").exists()
