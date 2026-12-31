"""Orders to the Partner in an opened project: the switch, the run, the
question on the page, the proposal, Keep and Discard, through the web app.

pi is a stand-in here (tests/bench.py), except in the last test, which runs
the real pi, the real package and MathHarness with a scripted model.
"""

import copy as copying
import json
import os
import subprocess
import time
from pathlib import Path

import pytest

import bench
from mathfactory import local
from mathfactory.harness import HarnessAdapter
from mathfactory.partner import pi
from mathfactory.partner.repository import Repository
from mathfactory.partner.web import create_chat_app

HEAD = {"Authorization": "Bearer t"}
WRITES = """
text = order()
open("notes.md", "w").write("from the Partner\\n")
say(type="tool_execution_start", toolCallId="1", args={"path": "notes.md"})
say(type="tool_execution_end", toolCallId="1", toolName="write", isError=False, result={})
say(type="message_end", message={"role": "assistant", "stopReason": "stop",
    "content": [{"type": "text", "text": "Wrote it. " + text}]})
say(type="agent_settled", aborted=False)
"""
ASKS = """
order()
say(type="extension_ui_request", id="q", method="select", title="May I?",
    options=["Yes, once", "No"])
said = hear()
say(type="message_end", message={"role": "assistant", "stopReason": "stop",
    "content": [{"type": "text", "text": "You said " + str(said.get("value"))}]})
say(type="agent_settled", aborted=False)
"""


def git(path, *args):
    done = subprocess.run(
        ["git", "-C", str(path), *args], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


@pytest.fixture(autouse=True)
def _identity(tmp_path, monkeypatch):
    config = tmp_path / "gitconfig"
    config.write_text(
        "[user]\n\tname = someone\n\temail = 1+someone@users.noreply.github.com\n"
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


@pytest.fixture
def project(tmp_path):
    path = tmp_path / "project"
    path.mkdir()
    (path / "mh.toml").write_text('name = "example"\n')
    (path / "blueprint.md").write_text("A statement\n")
    git(path, "init", "-q")
    git(path, "add", "-A")
    git(path, "commit", "-qm", "first")
    return path


class Page:
    """What the page does, as requests."""

    def __init__(self, client, scope):
        self.client, self.scope = client, scope
        self.thread = "f" * 32
        self.count = 0

    def post(self, path, **data):
        return self.client.post(
            f"/chat/{path}?project=example", json=data, headers=HEAD
        )

    def get(self, path):
        return self.client.get(f"/chat/{path}?project=example", headers=HEAD).json()

    def order(self, text="Go.", **more):
        self.count += 1
        data = {"id": f"{self.count:032x}", "thread": self.thread, "question": text}
        return self.post("orders", **{**data, **more})

    def last(self):
        return self.get("turns")[-1]

    def until(self, done, seconds=60):
        limit = time.monotonic() + seconds
        while time.monotonic() < limit:
            row = self.last()
            if done(row):
                return row
            time.sleep(0.05)
        raise AssertionError(f"did not happen: {row}")

    def finished(self):
        row = self.until(lambda r: r["state"] != "running")
        self.scope.controller.worker.join()
        return row

    def proposal(self):
        return self.post("proposal", thread=self.thread)


@pytest.fixture
def page(project, tmp_path, monkeypatch, client_for):
    data = json.loads(
        (Path(__file__).parent / "fixtures/erdos-excerpt.json").read_text()
    )
    data["nodes"][0].update(id="main", title="Test", proof="Original proof", uses=[])
    monkeypatch.setattr(
        HarnessAdapter,
        "snapshot",
        lambda self, path: {**copying.deepcopy(data), "name": path.name},
    )
    yield from opened(project, tmp_path, client_for, tmp_path / "mh")


def opened(project, tmp_path, client_for, mh):
    place = local.remember(tmp_path / "data", project)
    scope = Repository(project, place, "example", mh)
    app = create_chat_app(scope, "t", "testserver", scopes={"example": scope})
    with client_for(app) as client:
        yield Page(client, scope)
    scope.close()


def use(tmp_path, body, **more):
    program = bench.stand_in_pi(tmp_path, body)
    chosen = pi.Choice(program, bench.PROVIDER, bench.MODEL, **more)
    pi.configured = lambda provider="", model="": chosen
    pi._fences[str(program)] = (time.monotonic(), pi.Fence(False, "None here."))


def test_working_is_off_until_it_is_switched_on_for_the_project(page, tmp_path):
    use(tmp_path, WRITES)
    assert page.get("working") == {
        "on": False,
        "model": "scripted/scripted-1",
        "missing": "",
        "fence": {"up": False, "why": "None here."},
    }
    refused = page.order()
    assert refused.status_code == 409 and "switched on" in refused.json()["detail"]
    assert page.post("working", on=True).json()["on"] is True
    assert page.order().status_code == 202
    page.finished()
    page.post("working", on=False)
    assert page.order().status_code == 409


def test_without_a_chosen_model_nothing_runs(page, tmp_path):
    page.post("working", on=True)
    pi.configured = lambda provider="", model="": None
    assert "Settings" in page.get("working")["missing"]
    refused = page.order()
    assert refused.status_code == 409 and "Settings" in refused.json()["detail"]


def test_an_order_is_kept_as_one_commit(page, project, tmp_path):
    use(tmp_path, WRITES)
    page.post("working", on=True)
    first = git(project, "rev-parse", "HEAD")
    page.order("Write a note.", ref="main", quote="the text")
    row = page.finished()
    assert row["state"] == "complete" and row["provider"] == "pi"
    # The model reads which statement and which words are meant.
    assert "Write a note." in row["answer"] and "`main`" in row["answer"]
    assert "the text" in row["answer"]
    assert row["work"]["steps"][0]["what"] == "notes.md"
    assert row["work"]["open"] is True
    assert not (project / "notes.md").exists()
    shown = page.proposal().json()
    assert [c["path"] for c in shown["changes"]] == ["notes.md"]
    kept = page.post("proposal/keep", thread=page.thread, seen=shown["tree"])
    assert kept.status_code == 200, kept.text
    commit = kept.json()["commit"]
    assert git(project, "rev-parse", "HEAD") == commit
    assert git(project, "rev-parse", "HEAD^") == first
    assert "Model: scripted/scripted-1" in git(project, "log", "-1", "--format=%B")
    assert (project / "notes.md").read_text() == "from the Partner\n"
    row = page.last()
    assert row["work"]["kept"] == commit and not row["work"]["open"]
    assert page.proposal().json() == {"exists": False}
    # The project is read afresh: the next record names the new commit.
    assert page.scope.base == commit and not page.scope.dirty


def test_discard_leaves_nothing(page, project, tmp_path):
    use(tmp_path, WRITES)
    page.post("working", on=True)
    page.order()
    page.finished()
    assert page.post("proposal/discard", thread=page.thread).status_code == 200
    assert page.last()["work"]["discarded"] is True
    assert page.proposal().json() == {"exists": False}
    assert git(project, "status", "--porcelain") == ""
    assert not list(tmp_path.glob("data/**/notes.md"))


def test_an_order_without_changes_leaves_no_copy(page, tmp_path):
    use(tmp_path, ASKS)
    page.post("working", on=True)
    page.order()
    page.until(lambda r: r.get("asks"))
    page.post("orders/answer", turn=page.last()["id"], question="q", option=1)
    row = page.finished()
    assert row["work"]["open"] is False and "kept" not in row["work"]


def test_a_question_waits_for_the_person(page, tmp_path):
    use(tmp_path, ASKS)
    page.post("working", on=True)
    page.order()
    row = page.until(lambda r: r.get("asks"))
    assert row["asks"] == {
        "id": "q",
        "title": "May I?",
        "options": ["Yes, once", "No"],
    }
    wrong = page.post("orders/answer", turn=row["id"], question="other", option=0)
    assert wrong.status_code == 409
    beyond = page.post("orders/answer", turn=row["id"], question="q", option=7)
    assert beyond.status_code == 409
    page.post("orders/answer", turn=row["id"], question="q", option=0)
    row = page.finished()
    assert row["answer"] == "You said Yes, once" and "asks" not in row


def test_stop_while_a_question_is_open(page, tmp_path):
    use(tmp_path, ASKS)
    page.post("working", on=True)
    page.order()
    row = page.until(lambda r: r.get("asks"))
    assert page.post(row["id"] + "/cancel").status_code == 200
    assert page.finished()["state"] == "cancelled"


def test_nothing_is_kept_or_discarded_while_an_order_runs(page, tmp_path):
    use(tmp_path, ASKS)
    page.post("working", on=True)
    page.order()
    row = page.until(lambda r: r.get("asks"))
    for path in ("proposal/keep", "proposal/discard"):
        more = {"seen": "a" * 40} if path.endswith("keep") else {}
        refused = page.post(path, thread=page.thread, **more)
        assert refused.status_code == 409 and "running" in refused.json()["detail"]
    page.post(row["id"] + "/cancel")
    page.finished()


def test_a_failure_says_why_and_the_time_limit_is_the_chosen_one(page, tmp_path):
    use(tmp_path, "sys.stderr.write('no such thing')\nsys.exit(3)", minutes=7)
    page.post("working", on=True)
    page.order()
    row = page.finished()
    assert row["state"] == "failed" and "no such thing" in row["work"]["reason"]
    assert row["work"]["minutes"] == 7


def test_uncommitted_changes_are_said_to_be_left_out(page, project, tmp_path):
    use(tmp_path, WRITES)
    (project / "draft.md").write_text("mine")
    page.post("working", on=True)
    page.order()
    page.finished()
    assert page.proposal().json()["left_out"] == ["draft.md"]


def test_a_conflict_names_the_files(page, project, tmp_path):
    use(tmp_path, WRITES)
    page.post("working", on=True)
    page.order()
    page.finished()
    (project / "notes.md").write_text("mine, not committed")
    seen = page.proposal().json()["tree"]
    refused = page.post("proposal/keep", thread=page.thread, seen=seen)
    assert refused.status_code == 409 and "notes.md" in refused.json()["detail"]
    assert (project / "notes.md").read_text() == "mine, not committed"
    assert page.last()["work"]["open"]


def test_a_thread_is_a_name_and_never_a_path(page, tmp_path):
    use(tmp_path, WRITES)
    page.post("working", on=True)
    assert page.order(thread="../../x").status_code == 422
    assert page.post("proposal/discard", thread="..").status_code == 422


@pytest.mark.skipif(bool(bench.WHY_NOT), reason=bench.WHY_NOT or "installed")
def test_the_whole_way_with_the_real_pi(tmp_path, monkeypatch, client_for):
    scripted = bench.ScriptedModel(
        {
            "step": [
                ["write", {"path": "blueprint/step.md", "content": bench.STEP}],
                ["bash", {"command": "mh check"}],
                "I wrote the lemma.",
            ]
        }
    )
    env = bench.home(tmp_path / "home", scripted.port)
    for name in list(os.environ):
        monkeypatch.delenv(name)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    project = bench.practice(tmp_path, env)
    pi.configured = lambda provider="", model="": pi.Choice(
        bench.PI, bench.PROVIDER, bench.MODEL
    )
    pages = opened(project, tmp_path, client_for, bench.MH)
    page = next(pages)
    try:
        page.post("working", on=True)
        page.order("Write the step lemma.")
        assert page.finished()["state"] == "complete"
        shown = page.proposal().json()
        (change,) = shown["changes"]
        assert change["title"] == "From one square to the next"
        # The state is MathHarness's own reading of the copy.
        assert change["status"] == "claimed"
        assert (
            page.post(
                "proposal/keep", thread=page.thread, seen=shown["tree"]
            ).status_code
            == 200
        )
        body = git(project, "log", "-1", "--format=%B")
        assert "Written-with: pi " in body and "pi.math" in body
        assert (project / "blueprint/step.md").read_text() == bench.STEP
    finally:
        next(pages, None)
        scripted.close()
