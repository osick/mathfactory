"""The Partner on a person's project (ADR 0016)."""

import copy
import json
import os
import sqlite3
import subprocess
import threading
from pathlib import Path

import pytest
from pydantic import ValidationError

import bench
from mathfactory import __main__ as cli
from mathfactory import local, work
from mathfactory.harness import HarnessAdapter
from mathfactory.partner.chat import Turn
from mathfactory.partner.repository import Repository, version
from mathfactory.partner.web import create_chat_app

# Every commit made by a test is made under the noreply identity.
IDENTITY = [
    "-c",
    "user.name=someone",
    "-c",
    "user.email=1+someone@users.noreply.github.com",
]


def git(path, *args):
    subprocess.run(
        ["git", *IDENTITY, "-C", str(path), *args], check=True, capture_output=True
    )


def commit(path, message="change"):
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "project"
    path.mkdir()
    (path / "mh.toml").write_text('name = "example"\n')
    (path / ".gitignore").write_text("build/\n")
    (path / "blueprint.md").write_text("A statement\n")
    git(path, "init", "-q")
    commit(path, "first")
    return path


@pytest.fixture
def sample(monkeypatch):
    """A stored MathHarness excerpt instead of a run of mh. Its statements can
    be changed by a test."""
    data = json.loads(
        (Path(__file__).parent / "fixtures/erdos-excerpt.json").read_text()
    )
    data["nodes"][0].update(id="main", title="Test", proof="Original proof", uses=[])
    monkeypatch.setattr(
        HarnessAdapter,
        "snapshot",
        lambda self, path: {**copy.deepcopy(data), "name": path.name},
    )
    return data


@pytest.fixture
def scope(repo, sample, tmp_path):
    place = local.remember(tmp_path / "data", repo)
    opened = Repository(repo, place, "example", tmp_path / "mh")
    yield opened
    opened.close()


def turn(key="a", ref="main"):
    return Turn(id=key * 32, thread="f" * 32, question="Which factor?", ref=ref)


def test_version_names_the_commit_and_the_changed_files(repo):
    first = version(repo)
    assert len(first["commit"]) == 40 and first["uncommitted"] == []
    # An ignored file is not part of a version.
    (repo / "build").mkdir()
    (repo / "build/big.olean").write_bytes(b"\0" * 1000)
    assert version(repo) == first
    (repo / "notes.md").write_text("new")
    second = version(repo)
    assert second["commit"] == first["commit"]
    assert second["uncommitted"] == ["notes.md"]
    assert second["revision"] != first["revision"]
    (repo / "notes.md").write_text("newer")
    assert version(repo)["revision"] != second["revision"]
    (repo / "notes.md").unlink()
    assert version(repo) == first
    (repo / "blueprint.md").unlink()
    assert version(repo)["uncommitted"] == ["blueprint.md"]
    (repo / "blueprint.md").write_text("A statement\n")
    (repo / "link").symlink_to("blueprint.md")
    assert version(repo)["uncommitted"] == ["link"]
    (repo / "link").unlink()
    (repo / "name with space.md").write_text("x")
    assert version(repo)["uncommitted"] == ["name with space.md"]
    commit(repo)
    third = version(repo)
    assert third["commit"] != first["commit"] and third["uncommitted"] == []


def test_version_refuses_what_is_not_the_projects_own_repository(tmp_path, repo):
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(ValueError, match="Git repository with at least one commit"):
        version(plain)
    empty = tmp_path / "empty"
    empty.mkdir()
    git(empty, "init", "-q")
    # `mh init` leaves a repository without a commit: the refusal says what to do.
    with pytest.raises(ValueError, match="at least one commit") as refused:
        version(empty)
    assert "git commit" in str(refused.value)
    assert "Research Partner" in str(refused.value)
    inner = repo / "inner"
    inner.mkdir()
    with pytest.raises(ValueError, match="own Git repository"):
        version(inner)


def test_turns_record_their_version_and_stay_visible(scope, repo, monkeypatch):
    bench.answers(monkeypatch, lambda prompt, emit, stop: emit("draft") or "complete")
    first = scope.base
    bench.send(scope, turn())
    scope.worker.join()
    row = scope.turns()[0]
    assert row["answer"] == "draft" and not row["earlier"]
    record = scope.db.execute("SELECT provenance FROM turns").fetchone()[0]
    assert json.loads(record)["base"] == first
    assert json.loads(record)["uncommitted"] is False
    # The records are kept outside the project: it stays clean.
    assert version(repo)["uncommitted"] == []
    (repo / "notes.md").write_text("draft")
    prompt = scope.preview(turn("b"))[0]
    assert "with uncommitted changes" in prompt and "draft" in prompt
    row = scope.turns()[0]
    assert row["earlier"] and row["commit"] == first
    scope.save(row["id"])
    assert scope.turns()[0]["saved"]
    commit(repo)
    scope.fresh()
    assert scope.base != first and not scope.dirty


def test_decisions_follow_the_statement_not_the_folder(scope, repo, sample):
    data = scope.db
    listing = work.personal_work(scope)
    pin = listing["trackable"]["main"]
    decision = work.Decision(
        item=pin["item"], expected=pin["expected"], action="track", note="Mine"
    )
    work.personal_work(scope, decision)

    def tracked():
        rows = work.personal_work(scope)["items"]
        return next(i for i in rows if i["kind"] == "personal" and i["ref"] == "main")

    row = tracked()
    decision = work.Decision(
        item=row["id"], expected=row["expected"], action="resolve", note="Done"
    )
    work.personal_work(scope, decision)
    assert tracked()["phase"] == "resolved"
    # Another file changes: the decision stays.
    (repo / "notes.md").write_text("unrelated")
    commit(repo)
    assert tracked()["phase"] == "resolved"
    # The statement changes: it is pending again, with its history.
    sample["nodes"][0]["statement"] = "A different statement"
    (repo / "blueprint.md").write_text("A different statement\n")
    row = tracked()
    assert row["phase"] == "pending"
    assert [e["action"] for e in row["events"]] == ["track", "resolve"]
    assert data.execute("SELECT count(*) FROM work_events").fetchone()[0] == 2


def test_a_decision_on_something_that_is_gone_does_not_hide_the_rest(scope):
    """A store can hold a decision on an item the project no longer has, such
    as one made under another name of the project."""
    before = work.personal_work(scope)["items"]
    assert before
    with scope.db:
        scope.db.execute(
            "INSERT INTO work_events(project,revision,item,version,at,action,note)"
            " VALUES(?,?,?,?,?,?,?)",
            ("example", scope.tree, "9" * 64, "8" * 64, "2026-01-01", "accept", "old"),
        )
    assert work.personal_work(scope)["items"] == before


def test_only_a_persons_own_decisions_are_taken(scope):
    pin = work.personal_work(scope)["trackable"]["main"]
    for action in ("accept", "investigate", "reject"):
        with pytest.raises(ValidationError):
            work.Decision(item=pin["item"], expected=pin["expected"], action=action)


def test_a_store_from_before_opens_and_a_new_one_has_only_its_own_tables(
    repo, sample, tmp_path
):
    """Stores made before 29 December 2026 hold an empty table of the
    laboratory. It is left as it is, and no new store gets one."""
    place = local.remember(tmp_path / "data", repo)
    old = sqlite3.connect(place / "partner.sqlite")
    with old:
        old.execute(
            "CREATE TABLE pilot_attempts(id TEXT PRIMARY KEY, catalog TEXT,"
            " record TEXT, checksum TEXT)"
        )
        old.execute("INSERT INTO pilot_attempts VALUES('a','b','c','d')")
    old.close()
    opened = Repository(repo, place, "example", tmp_path / "mh")
    try:
        rows = opened.db.execute("SELECT * FROM pilot_attempts").fetchall()
        assert [tuple(r) for r in rows] == [("a", "b", "c", "d")]
        assert work.personal_work(opened)["trackable"]
    finally:
        opened.close()
    other = tmp_path / "fresh"
    other.mkdir()
    (other / "mh.toml").write_text("")
    git(other, "init", "-q")
    commit(other)
    fresh = Repository(
        other, local.remember(tmp_path / "data", other), "fresh", tmp_path / "mh"
    )
    try:
        tables = fresh.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        assert [t[0] for t in tables] == ["turns", "work_events"]
    finally:
        fresh.close()


def test_a_question_about_the_workflow_is_answered_from_the_project(
    scope, sample, monkeypatch
):
    sample["next"] = [{"node": "main", "action": "prove", "why": "It is the goal."}]
    scope.read_snapshot()
    asked = Turn(
        id="a" * 32,
        thread="f" * 32,
        question="What is the workflow for the next step?",
        ref="main",
    )
    prompt, _, sources, _ = scope.preview(asked)
    assert "MathHarness suggestions" in sources
    assert "main · prove · It is the goal." in prompt
    assert "worker" not in prompt and "Factory workflow" not in prompt
    assert "assignment" not in prompt
    bench.answers(monkeypatch, lambda prompt, emit, cancelled: emit("x") or "complete")
    bench.send(scope, asked)
    scope.worker.join()
    record = scope.db.execute("SELECT provenance FROM turns").fetchone()[0]
    assert json.loads(record)["context_version"] == 2


@pytest.mark.parametrize(
    "question",
    [
        "What is the workflow here?",
        "Which process do you propose?",
        "Can you delegate this to somebody?",
        "Which assignment would you give?",
    ],
)
def test_each_word_about_the_way_of_working_brings_the_suggestions(
    scope, sample, question
):
    """One word each: a question that holds two of them isolates neither."""
    sample["next"] = [{"node": "main", "action": "prove", "why": "It is the goal."}]
    scope.read_snapshot()
    asked = Turn(id="b" * 32, thread="f" * 32, question=question, ref="main")
    prompt, _, sources, _ = scope.preview(asked)
    assert "MathHarness suggestions" in sources
    assert "main · prove · It is the goal." in prompt
    assert "worker" not in prompt and "Factory workflow" not in prompt


def test_one_process_per_project(scope, repo, tmp_path):
    with pytest.raises(BlockingIOError):
        Repository(repo, scope.place, "example", tmp_path / "mh")
    assert oct((scope.place / "partner.sqlite").stat().st_mode & 0o777) == "0o600"


def test_web_app_for_repositories(
    scope, repo, sample, tmp_path, client_for, monkeypatch
):
    other_repo = tmp_path / "other"
    other_repo.mkdir()
    (other_repo / "mh.toml").write_text("")
    git(other_repo, "init", "-q")
    commit(other_repo)
    other = Repository(
        other_repo,
        local.remember(tmp_path / "data", other_repo),
        "other",
        tmp_path / "mh",
        controller=scope,
    )
    scopes = {"example": scope, "other": other}
    c = client_for(create_chat_app(scope, "secret", "testserver", scopes=scopes))
    assert c.get("/chat/turns").status_code == 401
    assert c.get("/api/projects").status_code == 401
    c.headers.update({"Authorization": "Bearer secret"})
    assert c.get("/api/projects").json() == [{"id": "example"}, {"id": "other"}]
    # The one page, with the Partner's dock.
    page = c.get("/").text
    assert "Local · Partner" in page and "data-edition" not in page
    assert c.get("/api/projects/erdos/snapshot").status_code == 404
    assert c.get("/api/projects/capture/snapshot").status_code == 404
    # Nothing of the laboratory answers, and not the address no page called.
    for gone in (
        "/api/venues",
        "/api/projects/example/attempts",
        "/chat/project?project=example",
    ):
        assert c.get(gone).status_code == 404
    assert c.get("/api/projects/example/graph").json()["project"] == "example"
    items = c.get("/api/projects/other/work").json()["items"]
    assert items and not any(i["events"] for i in items)
    started = threading.Event()
    release = threading.Event()

    def reply(prompt, emit, cancelled):
        emit("Only in example")
        started.set()
        release.wait(5)
        return "complete"

    bench.answers(monkeypatch, reply)
    data = turn().model_dump()
    try:
        assert bench.ask(c, data, "example").status_code == 202
        assert started.wait(2)
        # One reply at a time, across the projects of a session.
        busy = bench.ask(c, turn("b", None).model_dump(), "other")
        assert busy.status_code == 409
        release.set()
        scope.worker.join()
        assert c.get("/chat/turns?project=other").json() == []
        assert c.get("/chat/turns?project=example").json()[0]["answer"]
        plan = {"id": "c" * 32, "turn": data["id"], "kind": "proof", "seconds": 5}
        for gone, body in (
            ("/chat/plans", plan),
            ("/chat/approvals", {"plan": plan, "expected": "0" * 64}),
            ("/chat/jobs/" + "d" * 64 + "/cancel", None),
        ):
            assert c.post(gone + "?project=example", json=body).status_code == 404
        # The other project's records are in its own folder.
        assert not other.db.execute("SELECT count(*) FROM turns").fetchone()[0]
    finally:
        release.set()
        other.close()


def test_actions_in_the_partner_app_for_repositories(scope, repo, tmp_path, client_for):
    """`mathfactory open --partner` offers the Workbench's actions (W5a) on the
    projects it opened by their folder, with that project's mh."""
    mh = tmp_path / "mh"
    mh.write_text('#!/bin/sh\necho "$@"\n')
    mh.chmod(0o755)
    c = client_for(
        create_chat_app(scope, "secret", "testserver", scopes={"example": scope})
    )
    base = "/api/projects/example/actions"
    assert c.get(base).status_code == 401
    c.headers.update({"Authorization": "Bearer secret"})
    assert c.get(base).json() == {"available": True, "current": None}
    shown = c.post(base + "/preview", json={"action": "sign", "statement": "main"})
    assert shown.json()["command"] == "mh sign --yes -- main"
    assert c.post(base, json={"action": "paper", "confirm": True}).status_code == 202
    for _ in range(200):
        job = c.get(base).json()["current"]
        if job["state"] != "running":
            break
        threading.Event().wait(0.02)
    assert job["state"] == "done"
    assert job["output"] == f"-C {repo.resolve()} paper"
    assert c.get("/api/projects/nope/actions").status_code == 404
    # W5b: the same app records a review, as one file in the repository.
    records = "/api/projects/example/records"
    ask = {
        "form": "review",
        "result": "correct",
        "statement": "main",
        "scope": "The proof",
        "source": "A synthetic letter",
        "by": "someone",
        "role": "author",
    }
    seen = c.post(records + "/preview", json=ask).json()
    assert not (repo / seen["file"]).exists()
    done = c.post(
        records, json={**ask, "confirm": True, "at": seen["at"], "id": seen["id"]}
    )
    assert done.status_code == 201
    assert (repo / seen["file"]).read_text() == seen["text"]
    assert [r["id"] for r in c.get(records).json()["records"]] == [seen["id"]]


def test_open_partner_refuses_a_folder_without_git(tmp_path, monkeypatch, capsys):
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "mh.toml").write_text("")
    mh = tmp_path / "mh"
    mh.write_text("#!/bin/sh\n")
    mh.chmod(0o755)
    monkeypatch.setenv("MF_DATA", str(tmp_path / "data"))
    assert (
        cli.main(["open", str(plain), "--partner", "--mh", str(mh), "--no-browser"])
        == 1
    )
    assert "Git repository" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        cli.main(["open", str(plain), "--providers", "--mh", str(mh)])


def test_open_partner_names_projects_by_their_folders(
    tmp_path, repo, sample, monkeypatch, capsys
):
    erdos = tmp_path / "erdos"
    erdos.mkdir()
    (erdos / "mh.toml").write_text("")
    git(erdos, "init", "-q")
    commit(erdos)
    mh = tmp_path / "mh"
    mh.write_text("#!/bin/sh\n")
    mh.chmod(0o755)
    monkeypatch.setenv("MF_DATA", str(tmp_path / "data"))
    seen = {}

    def serve(args, library, found, session, scopes, opener):
        seen.update(scopes)
        # One session runs replies for all projects.
        assert session is not None
        assert all(s.controller is session for s in scopes.values())
        assert list(library.paths) == list(scopes)
        return 0

    monkeypatch.setattr(cli, "serve_link", serve)
    for name in ("codex", "claude"):
        monkeypatch.delenv("MF_" + name.upper() + "_CLI", raising=False)
    previous = os.umask(0o022)
    try:
        assert (
            cli.main(
                [
                    "open",
                    str(erdos),
                    str(repo),
                    "--partner",
                    "--browser",
                    "--mh",
                    str(mh),
                ]
            )
            == 0
        )
    finally:
        os.umask(previous)
    # No name is kept back: a folder called erdos is the project erdos.
    assert list(seen) == ["erdos", "example"]
    # Settings name the model from now on, read from the data folder.
    from mathfactory.partner import pi

    assert pi.configured is not None and pi.configured() is None
    # Closed at the end, so the project can be opened again.
    again = Repository(repo, seen["example"].place, "example", mh)
    again.close()


def test_open_partner_reports_a_project_already_open(
    tmp_path, scope, repo, monkeypatch, capsys
):
    mh = tmp_path / "mh"
    mh.write_text("#!/bin/sh\n")
    mh.chmod(0o755)
    monkeypatch.setenv("MF_DATA", str(tmp_path / "data"))
    assert (
        cli.main(["open", str(repo), "--partner", "--mh", str(mh), "--no-browser"]) == 1
    )
    assert (
        "Another Math Factory Partner has this project open" in capsys.readouterr().err
    )


def test_browser_partner_on_a_repository(scope, repo, client_for, monkeypatch):
    if not os.getenv("MF_FIREFOX"):
        pytest.skip("Set MF_FIREFOX for the interactive UI test")
    from playwright.sync_api import expect, sync_playwright

    bench.answers(monkeypatch, lambda prompt, emit, stop: emit("A draft") or "complete")
    host = "127.0.0.1:8767"
    client = client_for(create_chat_app(scope, "test", host, scopes={"example": scope}))
    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.getenv("MF_FIREFOX"))
        page = browser.new_page(viewport={"width": 1400, "height": 900})

        def serve(route):
            r = route.request
            headers = {
                k: v
                for k, v in r.headers.items()
                if k in {"origin", "authorization", "content-type"}
            }
            res = client.request(
                r.method, r.url, headers=headers, content=r.post_data_buffer
            )
            route.fulfill(
                status=res.status_code,
                body=res.content,
                content_type=res.headers["content-type"],
            )

        page.route("**/*", serve)
        page.goto("http://" + host + "/#test")
        expect(page.locator("#reader h1")).to_have_text("Test")
        page.click("#toggle")
        page.fill("#question", "Which factor?")
        page.click("#send")
        expect(page.locator("#messages")).to_contain_text("A draft")
        expect(page.locator("#messages")).to_contain_text("not checked")
        # A finished answer offers one thing: to keep it.
        expect(page.locator("#messages button")).to_have_text(["Keep as a note"])
        page.locator("#work").dispatch_event("click")
        expect(page.locator(".process")).to_contain_text("Conversation")
        # After a commit, the turn is marked as made on an earlier version.
        (repo / "notes.md").write_text("later")
        commit(repo)
        page.reload()
        page.click("#toggle")
        expect(page.locator("#messages .earlier")).to_contain_text(
            "About the project as it was on"
        )
        browser.close()


def test_browser_partner_on_a_new_project_without_a_model(
    scope, sample, client_for, monkeypatch
):
    """The first minutes of a newcomer: `mh init`, no statement, no model.
    The Partner opens, and says where to choose one."""
    if not os.getenv("MF_FIREFOX"):
        pytest.skip("Set MF_FIREFOX for the interactive UI test")
    from playwright.sync_api import expect, sync_playwright

    sample.update(
        nodes=[],
        route=[],
        goals=["main"],
        journal=[],
        problem_frozen=False,
        problem="# Squares\n\n## The question\n\n<!-- In your own words. -->\n",
    )
    monkeypatch.setattr("mathfactory.partner.pi.configured", None)
    host = "127.0.0.1:8767"
    client = client_for(create_chat_app(scope, "test", host, scopes={"example": scope}))
    sent = []
    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.getenv("MF_FIREFOX"))
        page = browser.new_page(viewport={"width": 1400, "height": 900})

        def serve(route):
            r = route.request
            if r.method == "POST":
                sent.append(r.url)
            headers = {
                k: v
                for k, v in r.headers.items()
                if k in {"origin", "authorization", "content-type"}
            }
            res = client.request(
                r.method, r.url, headers=headers, content=r.post_data_buffer
            )
            route.fulfill(
                status=res.status_code,
                body=res.content,
                content_type=res.headers["content-type"],
            )

        page.route("**/*", serve)
        page.goto("http://" + host + "/#test")
        # A blank template is not a problem to accept.
        expect(page.locator("#library")).to_contain_text(
            "Write the problem in PROBLEM.md"
        )
        expect(page.locator("#library")).not_to_contain_text("Accept the problem")
        expect(page.locator("#toggle")).to_be_enabled()
        page.click("#toggle")
        expect(page.locator("#messages")).to_contain_text("No model is chosen yet")
        # No field to write into, and no way to begin: Settings instead.
        expect(page.locator("#question")).to_be_hidden()
        expect(page.locator("#suggestions button")).to_have_count(0)
        page.locator("#messages").get_by_text("Open Settings").click()
        expect(page.locator("#library")).to_have_attribute("data-area", "settings")
        assert sent == []
        browser.close()
