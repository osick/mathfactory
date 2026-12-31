"""The Workbench's actions (ADR 0020, step W5a): MathHarness commands on the
mathematician's click, previewed, confirmed, one at a time per project."""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from mathfactory import local, settings
from mathfactory.actions import ActionError, Actions, Request, Run, plan
from mathfactory.api import create_app
from mathfactory.harness import HarnessAdapter
from mathfactory.partner import pi
from test_recent import IDENTITY, project

MODEL = {"provider": "one", "model": "a-1"}
SNAPSHOT = {
    "problem": "Is every n solvable?",
    "problem_frozen": False,
    "nodes": [
        {"id": "main", "title": "Every n is solvable"},
        {"id": "lemma-a", "title": ""},
    ],
    "journal": [
        {"id": "q-open", "kind": "question", "title": "How far?", "open": True},
        {"id": "q-done", "kind": "question", "title": "Done?", "answer": "yes"},
        {"id": "note", "kind": "note", "title": "A note"},
    ],
}


def made(tmp_path=Path("."), **fields):
    return plan(Request(**fields), SNAPSHOT, tmp_path)


def with_pi(monkeypatch):
    """pi is there and runs the model it is asked for. Nothing is started."""
    monkeypatch.setattr(
        pi, "configured", lambda provider="", model="": pi.Choice("pi", provider, model)
    )


def test_each_action_is_one_fixed_mh_command(tmp_path, monkeypatch):
    with_pi(monkeypatch)
    cases = {
        "accept_problem": ({}, ["problem", "accept"]),
        "answer": (
            {"question": "q-open", "text": "--yes, to 10^6"},
            ["answer", "--", "q-open", "--yes, to 10^6"],
        ),
        "dead_end": (
            {
                "title": "-Sieve",
                "text": "too weak",
                "reopen_if": "a better bound",
                "statements": ["main", "main"],
            },
            [
                "log",
                "--dead-end",
                "--why=too weak",
                "--reopen-if=a better bound",
                "--node=main",
                "--",
                "-Sieve",
            ],
        ),
        "decision": (
            {"title": "Stop at L", "text": "Because.\nReally."},
            ["log", "--decision", "--body=-", "--", "Stop at L"],
        ),
        "new_statement": (
            {
                "kind": "lemma",
                "ident": "new-one",
                "title": "A lemma",
                "statements": ["main"],
            },
            ["new", "--title=A lemma", "--uses=main", "--", "lemma", "new-one"],
        ),
        "sign": ({"statement": "main"}, ["sign", "--yes", "--", "main"]),
        "verify": ({}, ["verify"]),
        "review_via": (
            {"statement": "main", "provider": "one", "model": "a/b-1"},
            ["review", "--via=pi", "--model=one/a/b-1", "--", "main"],
        ),
        "packet": ({"statement": "lemma-a"}, ["packet", "--", "lemma-a"]),
        "paper": ({}, ["paper"]),
    }
    for action, (fields, argv) in cases.items():
        found = made(tmp_path, action=action, **fields)
        assert found.argv == argv, action
        assert found.command.startswith("mh ")
        assert found.said and found.writes
        # The page never receives the argument list, only the command shown.
        assert "argv" not in found.model_dump()
    assert made(tmp_path, action="decision", title="x", text="y").stdin == "y"
    assert made(tmp_path, action="decision", title="x").stdin is None
    assert made(tmp_path, action="verify").long
    monkeypatch.setattr(pi, "fence", lambda program: pi.Fence(False))
    via = made(tmp_path, action="review_via", statement="main", **MODEL)
    assert "every file there" in via.said and "goes to its provider" in via.said
    assert "cannot compute" in via.said
    monkeypatch.setattr(pi, "fence", lambda program: pi.Fence(True))
    via = made(tmp_path, action="review_via", statement="main", **MODEL)
    assert "in a sandbox" in via.said and "cannot compute" not in via.said
    assert via.costs and via.long
    assert "not a review by a person" in via.said
    assert made(tmp_path, action="packet", statement="lemma-a").writes == "nothing"


def test_sign_says_pass_gap_or_false(tmp_path):
    p = made(tmp_path, action="sign", statement="main", text="read twice")
    assert p.argv == ["sign", "--yes", "--note=read twice", "--", "main"]
    assert p.said.endswith("found it correct as written.")
    p = made(tmp_path, action="sign", statement="main", verdict="gap", text="step 2")
    assert p.argv == ["sign", "--yes", "--gap=step 2", "--", "main"]
    assert "does not hold" in p.said
    p = made(tmp_path, action="sign", statement="main", verdict="false", text="n=7")
    assert p.argv[2] == "--false=n=7"
    assert "is false" in p.said
    with pytest.raises(ActionError, match="why"):
        made(tmp_path, action="sign", statement="main", verdict="gap", text=" ")


def test_a_statement_verify_and_the_paper_say_what_they_touch(tmp_path):
    p = made(tmp_path, action="verify", statement="main")
    assert p.argv == ["verify", "--", "main"]
    assert "Every n is solvable" in p.said and "own code" in p.said
    assert made(tmp_path, action="paper").writes == "paper/main.tex"
    (tmp_path / "paper").mkdir()
    (tmp_path / "paper/main.tex").write_text("x")
    assert "replacing" in made(tmp_path, action="paper").writes


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"action": "sign", "statement": "nope"}, "Choose a statement"),
        ({"action": "sign"}, "Choose a statement"),
        ({"action": "answer", "question": "q-done", "text": "x"}, "not open"),
        ({"action": "answer", "question": "note", "text": "x"}, "not open"),
        ({"action": "answer", "question": "q-open", "text": "  "}, "the answer"),
        ({"action": "dead_end", "title": "a\nb", "text": "w"}, "one line"),
        ({"action": "dead_end", "title": "a", "text": ""}, "what killed it"),
        ({"action": "decision", "title": ""}, "the decision"),
        (
            {"action": "decision", "title": "t", "statements": ["main", "zz"]},
            "Unknown statement: zz",
        ),
        ({"action": "new_statement", "ident": "x", "title": "t"}, "kind"),
        (
            {"action": "new_statement", "kind": "lemma", "ident": "Bad Id"},
            "lower-case",
        ),
        (
            {"action": "new_statement", "kind": "lemma", "ident": "main"},
            "exists already",
        ),
        ({"action": "review_via", "statement": "main"}, "Choose the model"),
        (
            {"action": "review_via", "statement": "main", "provider": "one"},
            "Choose the model",
        ),
        ({"action": "accept_problem", "text": "a\nb"}, "one line"),
    ],
)
def test_a_request_that_does_not_fit_the_project_is_refused(fields, message):
    with pytest.raises(ActionError, match=message):
        made(**fields)


def test_the_problem_is_accepted_only_when_open_and_written(tmp_path):
    for change, message in (
        ({"problem_frozen": True}, "accepted as it stands"),
        ({"problem": "  "}, "no question yet"),
        ({"problem": "# T\n\n## The question\n\n<!-- Words. -->\n"}, "no question yet"),
    ):
        with pytest.raises(ActionError, match=message):
            plan(Request(action="accept_problem"), SNAPSHOT | change, tmp_path)
    p = made(tmp_path, action="accept_problem", text="clarified n")
    assert p.argv == ["problem", "accept", "--reason=clarified n"]


def test_a_review_without_pi_says_where_to_get_it(tmp_path, monkeypatch):
    for nothing in (None, lambda provider="", model="": None):
        monkeypatch.setattr(pi, "configured", nothing)
        with pytest.raises(ActionError, match="pi was not found"):
            made(tmp_path, action="review_via", statement="main", **MODEL)


def test_requests_are_strict():
    with pytest.raises(ValueError):
        Request(action="rm")
    with pytest.raises(ValueError):
        Request(action="paper", shell="yes")
    with pytest.raises(ValueError):
        Request(action="review_via", provider="one", model="--tools=bash")
    with pytest.raises(ValueError):
        Run(action="paper")  # not confirmed
    with pytest.raises(ValueError):
        Run(action="paper", confirm=False)


# ---- running -----------------------------------------------------------------


def fake_mh(folder: Path) -> Path:
    """A stand-in for mh: the snapshot for `status`, otherwise it prints its
    arguments and standard input; `verify` waits to be stopped."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "mh"
    snapshot = json.dumps(
        json.loads((Path(__file__).parent / "fixtures/erdos-excerpt.json").read_text())
        | {"problem": "Is it?", "problem_frozen": False}
    )
    path.write_text(
        f"#!{sys.executable}\n"
        "import json, sys, time\n"
        "args = sys.argv[3:]\n"
        "if args[:1] == ['status']:\n"
        f"    print({snapshot!r}); sys.exit(0)\n"
        "print('args', json.dumps(args), flush=True)\n"
        "if '--body=-' in args: print('stdin', sys.stdin.read(), flush=True)\n"
        "if args[:1] == ['verify']: time.sleep(60)\n"
        "if args[:1] == ['paper']: sys.exit(3)\n"
    )
    path.chmod(0o755)
    return path


def finished(c, path):
    for _ in range(500):
        job = c.get(path).json()["current"]
        if job["state"] != "running":
            return job
        time.sleep(0.02)
    raise AssertionError("still running")


@pytest.fixture
def opened(tmp_path, client_for):
    mh = fake_mh(tmp_path / "bin")
    library = local.Library(tmp_path / "data")
    library.add(project(tmp_path, "one"))
    app = create_app(
        dict(library.paths),
        HarnessAdapter(str(mh)),
        token="secret",
        host="testserver",
        library=library,
    )
    c = client_for(app)
    return c, next(iter(library.paths))


@pytest.mark.skipif(os.name != "posix", reason="the stand-in is a script")
def test_an_action_is_previewed_confirmed_run_and_kept(opened):
    c, key = opened
    base = f"/api/projects/{key}/actions"
    assert c.get(base).status_code == 401
    c.headers.update({"Authorization": "Bearer secret"})
    assert c.get(base).json() == {"available": True, "current": None}
    assert c.get("/api/projects/nope/actions").status_code == 404
    shown = c.post(base + "/preview", json={"action": "sign", "statement": "even"})
    assert shown.status_code == 200
    assert shown.json()["command"] == "mh sign --yes -- even"
    assert "argv" not in shown.json()
    refused = c.post(base + "/preview", json={"action": "sign", "statement": "odd"})
    assert refused.status_code == 409
    # Not confirmed: not run.
    assert c.post(base, json={"action": "sign", "statement": "even"}).status_code == 422
    started = c.post(
        base,
        json={"action": "decision", "title": "-Stop", "text": "why", "confirm": True},
    )
    assert started.status_code == 202
    job = finished(c, base)
    assert job["state"] == "done" and job["code"] == 0
    assert 'args ["log", "--decision", "--body=-", "--", "-Stop"]' in job["output"]
    assert "stdin why" in job["output"]
    assert job["said"].startswith("Record your decision")
    # A failing command is shown as failed, with its code.
    c.post(base, json={"action": "paper", "confirm": True})
    job = finished(c, base)
    assert (job["state"], job["code"]) == ("failed", 3)


@pytest.mark.skipif(os.name != "posix", reason="the stand-in is a script")
def test_one_command_at_a_time_and_stop(opened):
    c, key = opened
    c.headers.update({"Authorization": "Bearer secret"})
    base = f"/api/projects/{key}/actions"
    assert c.post(base + "/stop").status_code == 404
    assert c.post(base, json={"action": "verify", "confirm": True}).status_code == 202
    busy = c.post(base, json={"action": "paper", "confirm": True})
    assert busy.status_code == 409 and "running" in busy.json()["detail"]
    for _ in range(200):
        if "args" in c.get(base).json()["current"]["output"]:
            break
        time.sleep(0.02)
    c.post(base + "/stop")
    job = finished(c, base)
    assert job["state"] == "stopped"


def test_a_paid_command_needs_its_own_confirmation(tmp_path, monkeypatch):
    with_pi(monkeypatch)
    actions = Actions()
    request = Run(action="review_via", statement="main", confirm=True, **MODEL)
    with pytest.raises(ActionError, match="cost money"):
        actions.start("p", request, SNAPSHOT, tmp_path, "/bin/true")
    missing = Run(action="paper", confirm=True)
    with pytest.raises(ActionError, match="could not be started"):
        actions.start("p", missing, SNAPSHOT, tmp_path, str(tmp_path / "no-mh"))


def test_no_actions_without_the_private_link(tmp_path, client_for):
    folder = project(tmp_path, "one")
    c = client_for(create_app({"one": folder}, HarnessAdapter("mh")))
    assert c.get("/api/projects/one/actions").status_code == 404
    assert c.post("/api/projects/one/actions/preview", json={}).status_code in (
        404,
        405,
    )


@pytest.mark.skipif(not os.environ.get("MF_MH"), reason="needs MathHarness (MF_MH)")
@pytest.mark.skipif(not os.environ.get("MF_FIVE"), reason="needs the 5/n project")
def test_mathharness_writes_what_was_confirmed(tmp_path, client_for):
    """With the real mh: a signature and a dead end are MathHarness records,
    in checks/ and journal/, and the next snapshot has them."""
    folder = tmp_path / "five"
    shutil.copytree(
        os.environ["MF_FIVE"], folder, ignore=shutil.ignore_patterns(".git", ".lake")
    )
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *IDENTITY, "-C", str(folder), *args], check=True)
    library = local.Library(tmp_path / "data")
    key = library.add(folder)
    adapter = HarnessAdapter(os.environ["MF_MH"])
    c = client_for(
        create_app(
            dict(library.paths),
            adapter,
            token="secret",
            host="testserver",
            library=library,
        )
    )
    c.headers.update({"Authorization": "Bearer secret"})
    base = f"/api/projects/{key}/actions"
    before = adapter.snapshot(folder)
    signed = [c for n in before["nodes"] if n["id"] == "multiples" for c in n["checks"]]
    assert (
        c.post(
            base, json={"action": "sign", "statement": "multiples", "confirm": True}
        ).status_code
        == 202
    )
    assert finished(c, base)["state"] == "done"
    c.post(
        base,
        json={
            "action": "dead_end",
            "title": "Greedy expansion",
            "text": "it does not terminate",
            "statements": ["main"],
            "confirm": True,
        },
    )
    assert finished(c, base)["state"] == "done"
    after = adapter.snapshot(folder)
    checks = [c for n in after["nodes"] if n["id"] == "multiples" for c in n["checks"]]
    assert len(checks) == len(signed) + 1
    assert any(
        e["kind"] == "dead-end" and e["title"] == "Greedy expansion"
        for e in after["journal"]
    )
    changed = subprocess.run(
        ["git", "-C", str(folder), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    # Only MathHarness's records changed, and nothing was committed.
    assert changed and all(
        line[3:].startswith(("checks/", "journal/")) for line in changed.splitlines()
    )
    log = subprocess.run(
        ["git", "-C", str(folder), "rev-list", "--count", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert log.strip() == "1"


@pytest.mark.skipif(not os.environ.get("MF_MH"), reason="needs MathHarness (MF_MH)")
@pytest.mark.skipif(not os.environ.get("MF_FIVE"), reason="needs the 5/n project")
@pytest.mark.skipif(not os.environ.get("MF_FIREFOX"), reason="needs MF_FIREFOX")
def test_acting_from_the_workbench(tmp_path, client_for, monkeypatch):
    """In the window: answer a question, sign a statement, read a review
    packet; each previewed with its command, and the record shows at once."""
    from playwright.sync_api import expect, sync_playwright

    folder = tmp_path / "five"
    shutil.copytree(
        os.environ["MF_FIVE"], folder, ignore=shutil.ignore_patterns(".git", ".lake")
    )
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *IDENTITY, "-C", str(folder), *args], check=True)
    library = local.Library(tmp_path / "data")
    key = library.add(folder)
    host = "127.0.0.1:8771"
    with_pi(monkeypatch)
    monkeypatch.setattr(settings, "executable", lambda chosen: Path("/stand-in/pi"))
    monkeypatch.setattr(pi, "versions", lambda program: "stand-in")
    offered = [{"provider": "one", "id": "a-1", "name": "Stand-in"}]
    monkeypatch.setattr(pi, "models", lambda program, extension=None: offered)
    client = client_for(
        create_app(
            dict(library.paths),
            HarnessAdapter(os.environ["MF_MH"]),
            token="test",
            host=host,
            library=library,
        )
    )
    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.environ["MF_FIREFOX"])
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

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
        expect(page.locator("#reader h1")).not_to_be_empty()
        page.goto("http://" + host + f"/#/{key}/workbench/experiment")
        stage = page.locator(".bench-stage")
        expect(stage.locator(".bench-stage-head .bench-act")).to_have_text(
            ["Record a dead end", "Record a decision"]
        )
        # Experiment: answer the first open question.
        stage.locator(".bench-row", has_text="What exactly did B. M. Stewart").click()
        page.click(".bench-actions .bench-act:has-text('Answer')")
        dialog = page.locator(".action-dialog")
        dialog.locator("button:has-text('Continue')").click()
        expect(dialog.locator(".action-error")).to_contain_text("Your answer")
        dialog.locator("textarea").fill("He proved it for n below 10^9.")
        dialog.locator("button:has-text('Continue')").click()
        expect(dialog.locator(".action-command code")).to_contain_text("mh answer --")
        expect(dialog.locator(".action-writes")).to_contain_text("journal/")
        dialog.locator("button:has-text('Run')").click()
        expect(dialog.locator(".action-state")).to_contain_text("Done", timeout=30000)
        expect(dialog.locator(".action-output")).to_contain_text("Answered")
        dialog.locator(".action-buttons button:has-text('Close')").click()
        # Read again: the question is answered, so no longer listed.
        expect(
            page.locator(".bench-row", has_text="What exactly did B. M. Stewart")
        ).to_have_count(0, timeout=30000)
        # Results: sign a statement, then find the signature in History.
        page.click(".bench-rail [data-stage=results]")
        page.click(".bench-row[data-ref=multiples]")
        expect(page.locator(".bench-actions .bench-act")).to_have_text(
            [
                "Sign or reject",
                "Check again",
                "Ask an agent to review",
                "Record a dead end",
            ]
        )
        # A blind review by an agent may cost: Run waits for its own consent.
        page.click(".bench-actions .bench-act:has-text('Ask an agent')")
        # No model is chosen beforehand.
        choice = dialog.locator("select")
        expect(choice).to_contain_text("one/a-1 · Stand-in")
        expect(choice).to_have_value("")
        dialog.locator("button:has-text('Continue')").click()
        expect(dialog.locator(".action-error")).to_contain_text("model that reviews")
        choice.select_option('["one","a-1"]')
        dialog.locator("button:has-text('Continue')").click()
        expect(dialog.locator(".action-said")).to_contain_text("not a review by a")
        run = dialog.locator(".action-buttons button:has-text('Run')")
        expect(run).to_be_disabled()
        expect(dialog.locator(".action-pay")).to_contain_text("one/a-1")
        dialog.locator(".action-pay input").check()
        expect(run).to_be_enabled()
        dialog.locator("button:has-text('Cancel')").click()
        page.click(".bench-actions .bench-act:has-text('Sign or reject')")
        dialog.get_by_role("radio", name="The proof has a gap").check()
        dialog.locator("button:has-text('Continue')").click()
        expect(dialog.locator(".action-error")).to_contain_text("why")
        dialog.get_by_role("radio", name="Correct as written").check()
        dialog.locator("textarea").fill("Read line by line.")
        dialog.locator("button:has-text('Continue')").click()
        expect(dialog.locator(".action-command code")).to_have_text(
            "mh sign --yes '--note=Read line by line.' -- multiples"
        )
        dialog.locator("button:has-text('Run')").click()
        expect(dialog.locator(".action-state")).to_contain_text("Done", timeout=30000)
        dialog.locator("button:has-text('Open History')").click()
        page.click(".work-part[data-kind=check]")
        expect(page.locator(".history-entry").first).to_contain_text("sign")
        # Reviews: the packet a reviewer reads, to copy; nothing is written.
        page.goto("http://" + host + f"/#/{key}/workbench/reviews")
        page.click(".bench-stage-head .bench-act:has-text('Review packet')")
        dialog.locator("select").select_option("multiples")
        dialog.locator("button:has-text('Continue')").click()
        expect(dialog.locator(".action-writes")).to_have_text("Writes: nothing.")
        dialog.locator(".action-buttons button:has-text('Show')").click()
        expect(dialog.locator(".action-output")).to_contain_text(
            "Review packet", timeout=30000
        )
        expect(dialog.locator("button:has-text('Copy')")).to_be_visible()
        expect(dialog.locator("button:has-text('Open History')")).to_have_count(0)
        assert errors == []
        browser.close()
    changed = subprocess.run(
        ["git", "-C", str(folder), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    assert sorted(line[3:].split("/")[0] for line in changed) == ["checks", "journal"]
