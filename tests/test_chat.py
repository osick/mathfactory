"""Private chat lifecycle, authorization and restricted protocol boundary."""

import copy
import json
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import bench
from mathfactory import local as library
from mathfactory import workbench
from mathfactory.harness import HarnessAdapter
from mathfactory.partner import pi
from mathfactory.partner.chat import Turn
from mathfactory.partner.repository import Repository
from mathfactory.partner.web import create_chat_app


@pytest.fixture
def person(tmp_path, monkeypatch):
    """Two projects of a person, each its own Git repository. A stand-in: the
    snapshot is a stored excerpt instead of a run of MathHarness."""
    sample = json.loads(
        (Path(__file__).parent / "fixtures/erdos-excerpt.json").read_text()
    )
    sample["nodes"][0].update(id="main", title="Test", proof="Original proof", uses=[])
    monkeypatch.setattr(
        HarnessAdapter,
        "snapshot",
        lambda self, path: {**copy.deepcopy(sample), "name": path.name},
    )
    for name in ("first-project", "second-project"):
        path = tmp_path / name
        path.mkdir()
        (path / "mh.toml").write_text(f'name = "{name}"\n')
        for args in (
            ["init", "-q"],
            ["add", "-A"],
            # Every commit made by a test is made under a noreply identity.
            [
                "-c",
                "user.name=someone",
                "-c",
                "user.email=1+someone@users.noreply.github.com",
                "commit",
                "-q",
                "-m",
                "first",
            ],
        ):
            subprocess.run(
                ["git", "-C", str(path), *args], check=True, capture_output=True
            )

    def open_project(key="one", controller=None):
        path = tmp_path / {"one": "first-project", "two": "second-project"}[key]
        return Repository(
            path,
            library.remember(tmp_path / "data", path),
            key,
            tmp_path / "mh",
            controller=controller,
        )

    def app(chat, *others, token="private", host="testserver"):
        scopes = {scope.project: scope for scope in (chat, *others)}
        return create_chat_app(chat, token, host, scopes=scopes)

    return SimpleNamespace(root=tmp_path, open=open_project, app=app)


def turn(key="a"):
    return Turn(id=key * 32, thread="f" * 32, question="Which factor?", ref="main")


def test_chat_authorization_and_history(person, client_for, monkeypatch):
    def generate(prompt, emit, cancelled):
        emit("first ")
        emit("reply")
        return "complete"

    bench.answers(monkeypatch, generate)
    chat = person.open()
    c = client_for(person.app(chat))
    data = turn().model_dump()
    assert c.get("/chat/turns").status_code == 401
    assert c.post("/chat/turns", json=data).status_code == 401
    c.headers.update({"Authorization": "Bearer private"})
    assert (
        c.post("/chat/turns", json=data, headers={"origin": "http://other"}).status_code
        == 403
    )
    assert c.get("/chat/turns", headers={"host": "untrusted"}).status_code == 403
    assert c.post("/chat/turns", json={**data, "command": "run"}).status_code == 422
    assert c.post("/chat/turns", json={**data, "ref": "unknown"}).status_code == 409
    assert "Original proof" in c.post("/chat/preview", json=data).json()["prompt"]
    assert c.get("/chat/turns").json() == []
    assert bench.ask(c, data).status_code == 202
    chat.worker.join()
    assert bench.ask(c, data).status_code == 409
    assert c.post("/chat/" + data["id"] + "/save").status_code == 200
    chat.close()
    chat = person.open()
    assert chat.turns()[0]["saved"] and chat.turns()[0]["answer"] == "first reply"
    nxt = turn("b")
    assert "first reply" in chat.preview(nxt)[0]
    nxt.thread = "c" * 32
    assert "first reply" not in chat.preview(nxt)[0]
    chat.close()


def test_stop_and_restart(person, monkeypatch):
    ready = threading.Event()

    def generate(prompt, emit, cancelled):
        emit("partial")
        ready.set()
        for _ in range(100):
            if cancelled():
                return "cancelled"
            time.sleep(0.01)
        return "complete"

    bench.answers(monkeypatch, generate)
    chat = person.open()
    bench.send(chat, turn())
    assert ready.wait(2)
    with pytest.raises(ValueError):
        bench.send(chat, turn("b"))
    with pytest.raises(ValueError):
        chat.cancel("b" * 32)
    chat.cancel(turn().id)
    chat.worker.join()
    row = chat.turns()[0]
    assert row["answer"] == "partial" and row["state"] == "cancelled"
    assert "partial" not in chat.preview(turn("b"))[0]
    with pytest.raises(ValueError):
        chat.save(turn().id)
    with chat.db:
        chat.db.execute("UPDATE turns SET state='running'")
    chat.close()
    reopened = person.open()
    assert reopened.turns()[0]["state"] == "interrupted"
    reopened.close()


def test_closing_stops_a_running_reply(person, monkeypatch):
    ready = threading.Event()

    def generate(prompt, emit, cancelled):
        emit("so far")
        ready.set()
        for _ in range(500):
            if cancelled():
                return "cancelled"
            time.sleep(0.01)
        return "complete"

    bench.answers(monkeypatch, generate)
    chat = person.open()
    bench.send(chat, turn())
    assert ready.wait(2)
    chat.close()
    reopened = person.open()
    (row,) = reopened.turns()
    assert (row["state"], row["answer"]) == ("cancelled", "so far")
    reopened.close()


def test_an_empty_or_overlong_answer_is_said_so(person, monkeypatch):
    from mathfactory.partner import chat as conversation

    chat = person.open()
    bench.answers(monkeypatch, lambda prompt, emit, stop: "complete")
    bench.send(chat, turn())
    chat.worker.join()
    (row,) = chat.turns()
    assert (row["state"], row["reason"]) == ("failed", "The model gave no answer.")
    monkeypatch.setattr(conversation, "LONGEST", 5)
    bench.answers(
        monkeypatch, lambda prompt, emit, stop: emit("123456789") or "complete"
    )
    bench.send(chat, turn("b"))
    chat.worker.join()
    row = chat.turns()[1]
    assert (row["state"], row["answer"]) == ("truncated", "12345")
    chat.save(row["id"])
    chat.close()


def test_browser_chat(person, client_for, monkeypatch):
    import os

    if not os.getenv("MF_MH") and not os.getenv("MF_FIREFOX"):
        pytest.skip("Set MF_FIREFOX for the interactive UI test")
    from playwright.sync_api import expect, sync_playwright

    def reply(prompt, emit, cancelled):
        emit("**Untrusted** <script>bad()</script> $x^2$")
        return "complete"

    bench.answers(monkeypatch, reply)
    chat = person.open()
    second = person.open("two", controller=chat)
    host = "127.0.0.1:8766"
    client = client_for(person.app(chat, second, token="test", host=host))
    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.getenv("MF_FIREFOX"))
        page = browser.new_page()

        def serve(route):
            r = route.request
            assert r.url.startswith("http://" + host + "/")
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
        # The switch for the conversation stands at the top of the side menu,
        # above the areas, where it is seen.
        switch = page.locator("#toggle").bounding_box()
        assert switch["y"] < page.locator("#areas").bounding_box()["y"]
        assert switch["x"] < 176 and page.viewport_size["width"] > 1000
        # The menu of the product (ADR 0020, W4).
        expect(page.locator("#areas button:visible")).to_have_text(
            [
                "Workbench",
                "Graph",
                "Files",
                "History",
                "Projects",
                "Settings",
                "Help",
            ]
        )
        page.set_default_timeout(5000)
        # A project opens in the Workbench (ADR 0020), and the Partner talks
        # about an item there without leaving it.
        expect(page.locator("#workbench")).to_have_attribute("aria-pressed", "true")
        expect(page.locator(".bench-step")).to_have_count(7)
        page.click('[data-stage="results"]')
        page.locator(".bench-detail").get_by_text("Ask the Partner about this").click()
        expect(page.locator("#question")).to_be_visible()
        expect(page.locator("#context")).to_contain_text("About: ")
        # The calm Partner: three ways to begin, one line on what is sent.
        expect(page.locator("#suggestions button")).to_have_count(3)
        expect(page.locator("#delivery")).to_contain_text("your question")
        expect(page.locator("#role")).to_be_hidden()
        # The statement keeps its width: the list folds away beside the Partner.
        expect(page.locator(".bench-list")).to_be_hidden()
        page.get_by_text("‹ Show the list").click()
        expect(page.locator(".bench-list")).to_be_visible()
        expect(page.locator(".bench-detail")).to_be_hidden()
        page.locator(".bench-row.sel").click()
        expect(page.locator(".bench-detail")).to_be_visible()
        # Selected text of the statement can be asked about; a formula stays one.
        page.locator(".bench-detail > .prose").select_text()
        page.locator(".bench-detail > .prose").dispatch_event("mouseup")
        page.click("#pick")
        expect(page.locator("#context blockquote")).to_be_visible()
        page.click('[aria-label="Without the selected text"]')
        expect(page.locator("#context blockquote")).to_have_count(0)
        expect(page.locator("#workbench")).to_have_attribute("aria-pressed", "true")
        # The Partner application serves the same read-only graph cockpit.
        page.click("#graph")
        page.wait_for_function(
            "() => window.graphUI.cy && window.graphUI.cy.nodes().length > 0"
        )
        expect(page.locator(".cg-rung")).to_have_count(4)
        page.locator("#work").dispatch_event("click")
        page.fill("#work-query", "main")
        page.click('#work-items [data-kind="suggestion"]')
        page.fill("#work-note", "Check the hypothesis")
        page.click(".work-open")
        page.click("#work-return")
        expect(page.locator("#work-query")).to_have_value("main")
        expect(page.locator("#work-note")).to_have_value("Check the hypothesis")
        controls = page.locator("#work-controls")
        controls.get_by_text("Save note").click()
        expect(page.locator("#work-message")).to_contain_text("Note saved")
        controls.get_by_text("Resolve").click()
        controls.get_by_text("Reopen").click()
        expect(page.locator("#work-note")).to_have_value("Check the hypothesis")
        page.click(".work-open")
        page.locator("#reader").get_by_text("Your notes", exact=True).click()
        page.get_by_text("Keep a note").click()
        expect(page.locator("#work-body")).to_contain_text("Personal follow-up")
        page.click(".work-open")
        page.click("#partnerTab")
        page.fill("#question", "Draft in progress")
        for area in ("dashboard", "history"):
            page.evaluate("id => document.getElementById(id).click()", area)
            expect(page.locator("#library h1")).to_be_visible()
            page.click("#toggle")
            expect(page.locator("#question")).to_be_visible()
            expect(page.locator("#question")).to_have_value("Draft in progress")
        page.locator("#workspace").dispatch_event("click")
        page.click("#overview")
        expect(page.locator("#graph")).to_have_attribute("aria-pressed", "true")
        page.locator("#workspace").dispatch_event("click")
        for label in ["Evidence", "Journal", "Project"]:
            page.locator("#tabs").get_by_text(label, exact=True).click()
            expect(page.locator("#panel")).to_be_visible()
        page.click("#partnerTab")
        expect(page.locator("#question")).to_have_value("Draft in progress")
        page.select_option("#projects", "two")
        expect(page.locator("#path")).to_contain_text("second-project")
        expect(page.locator("#question")).to_have_value("")
        page.select_option("#projects", "one")
        expect(page.locator("#path")).to_contain_text("first-project")
        expect(page.locator("#question")).to_have_value("Draft in progress")
        # The launch capability must leave the address. Only a view route may remain.
        fragment = page.url.partition("#")[2]
        assert fragment.startswith("/") and "test" not in fragment
        page.locator("#workspace").dispatch_event("click")
        page.click("#partnerTab")
        page.fill("#question", "@Skeptic why?")
        page.click("#parts")
        expect(page.locator("#delivery")).to_contain_text(
            "Goes to scripted/scripted-1 and may cost"
        )
        preview = page.locator("#compose #prompt-review")
        exact = page.locator("#exact-body")
        page.click("#exact summary")
        expect(exact).to_contain_text("Original proof")
        expect(page.locator("dialog[open]")).to_have_count(0)
        # A changed question voids the exact text shown; nothing was sent.
        page.fill("#question", "@Skeptic why? (edited)")
        expect(exact).to_be_empty()
        assert chat.turns() == []
        page.click("#exact summary")
        expect(exact).to_contain_text("Original proof")
        page.keyboard.press("Escape")
        expect(preview).to_be_hidden()
        page.click("#send")
        expect(page.locator("#messages")).to_contain_text("not checked")
        assert chat.turns()[0]["role"] == "Skeptic"
        expect(page.locator("#messages .katex")).to_have_count(1)
        expect(page.locator("#messages script")).to_have_count(0)
        expect(page.locator("#suggestions button")).to_have_count(0)
        page.get_by_text("Keep as a note", exact=True).click()
        expect(page.locator("#messages")).to_contain_text("Kept as a note")
        page.click("#threads")
        expect(page.locator("#chat .past")).to_have_count(1)
        expect(page.locator("#chat .past")).to_contain_text("kept")
        expect(page.locator("#compose")).to_be_hidden()
        page.click("#chat .past")
        expect(page.locator("#compose")).to_be_visible()
        page.reload()
        expect(page.locator("#messages")).to_contain_text("not checked")
        # The conversation is listed under Experiment and opens beside it.
        page.click("#workbench")
        page.click('[data-stage="experiment"]')
        conversation = page.locator('.bench-row[data-ref^="thread:"]')
        expect(conversation).to_have_count(1)
        expect(conversation).to_contain_text("why?")
        conversation.click()
        page.locator(".bench-detail").get_by_text("Open the conversation").click()
        expect(page.locator("#messages")).to_contain_text("not checked")
        expect(page.locator("#workbench")).to_have_attribute("aria-pressed", "true")
        page.locator("#workspace").dispatch_event("click")
        page.click("#partnerTab")
        page.set_viewport_size({"width": 390, "height": 800})
        page.click("#toggle")
        page.click("#new")
        page.click('[aria-label="Ask without this statement"]')
        expect(page.locator("#context")).to_be_empty()
        expect(page.locator("#question")).to_have_attribute(
            "placeholder", "Ask about the project"
        )
        page.locator("#work").dispatch_event("click")
        page.locator("#work-items .item").first.click()
        expect(page.locator("#work-body")).to_be_visible()
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        page.click("#work-back")
        expect(page.locator("#work-query")).to_be_visible()

        def again(prompt, emit, cancelled):
            emit("Another test reply")
            return "complete"

        bench.answers(monkeypatch, again)
        page.click("#toggle")
        page.fill("#question", "Direct send test")
        page.click("#send")
        expect(page.locator("#messages")).to_contain_text("Another test reply")
        expect(preview).to_be_hidden()
        assert [r["model"] for r in chat.turns()] == ["scripted/scripted-1"] * 2
        browser.close()
    second.close()
    chat.close()


def test_workspace_requires_auth_and_separates_projects(
    person, client_for, monkeypatch
):
    chat = person.open("two")
    other = person.open("one", controller=chat)
    client = client_for(person.app(chat, other))
    routes = [
        "/api/projects",
        "/api/projects/one/snapshot",
        "/api/projects/two/graph",
        "/api/projects/two/workbench",
        "/api/projects/two/files",
        "/api/projects/two/work",
    ]
    for path in routes:
        assert client.get(path).status_code == 401
    client.headers.update({"Authorization": "Bearer private"})
    assert client.get(routes[0]).json() == [{"id": "two"}, {"id": "one"}]
    assert client.get(routes[1]).json()["name"] == "first-project"
    assert client.get("/api/projects/two/graph").json()["project"] == "two"
    assert client.post("/api/projects/two/graph").status_code == 405
    view = client.get("/api/projects/two/workbench").json()
    assert view["project"] == "two"
    assert [s["id"] for s in view["stages"]] == list(workbench.rules.STAGES)
    assert client.post("/api/projects/two/workbench").status_code == 405
    assert client.get("/api/projects/unknown/snapshot").status_code == 404
    assert client.get("/chat/turns?project=unknown").status_code == 404
    # A project offers its files, read-only, behind the same token.
    listing = client.get("/api/projects/two/files").json()
    assert "mh.toml" in [f["path"] for f in listing["files"]]
    assert client.get("/api/projects/two/file?path=mh.toml").json()["text"]
    assert client.get("/api/projects/unknown/files").status_code == 404
    assert client.post("/api/projects/two/files").status_code == 405
    started = threading.Event()
    release = threading.Event()

    def reply(prompt, emit, cancelled):
        emit("Only in the first")
        started.set()
        release.wait(5)
        return "complete"

    bench.answers(monkeypatch, reply)
    data = turn().model_dump()
    try:
        assert bench.ask(client, data, "one").status_code == 202
        assert started.wait(2)
        assert not client.get("/chat/turns?project=two").json()
        assert (
            client.post("/chat/" + data["id"] + "/cancel?project=two").status_code
            == 409
        )
        assert bench.ask(client, turn("b").model_dump(), "two").status_code == 409
        release.set()
        chat.worker.join(5)
        assert not chat.worker.is_alive()
        assert (
            client.post("/chat/" + data["id"] + "/save?project=two").status_code == 409
        )
        assert (
            "Only in the first"
            not in client.post("/chat/preview?project=two", json=data).json()["prompt"]
        )
        assert (
            "Only in the first"
            in client.post("/chat/preview?project=one", json=data).json()["prompt"]
        )
    finally:
        release.set()
        other.close()
        chat.close()


def test_personal_work_is_private_scoped_and_versioned(person, client_for):
    chat = person.open()
    other = person.open("two", controller=chat)
    c = client_for(person.app(chat, other))
    url = "/api/projects/one/work"
    assert c.get(url).status_code == c.post(url, json={}).status_code == 401
    c.headers.update({"Authorization": "Bearer private"})
    pin = c.get(url).json()["trackable"]["main"]
    msg = {
        "item": pin["item"],
        "expected": pin["expected"],
        "action": "track",
        "note": "Local note",
    }
    assert c.post(url, json=msg, headers={"origin": "http://other"}).status_code == 403
    assert c.post(url, json=dict(msg, verified=True)).status_code == 422
    assert c.post(url, json=dict(msg, action="approve")).status_code == 422
    assert c.post(url.replace("one", "two"), json=msg).status_code == 409

    def tracked(response):
        assert response.status_code == 200
        return next(i for i in response.json()["items"] if i["kind"] == "personal")

    row = tracked(c.post(url, json=msg))
    assert c.post(url, json=msg).status_code == 409
    msg.update(expected=row["expected"], action="resolve")
    assert tracked(c.post(url, json=msg))["phase"] == "resolved"
    assert c.post(url, json=dict(msg, action="save")).status_code == 409
    other.close()
    chat.close()
    chat = person.open()
    other = person.open("two", controller=chat)
    c = client_for(person.app(chat, other))
    c.headers.update({"Authorization": "Bearer private"})
    row = tracked(c.get(url))
    assert [i["action"] for i in row["events"]] == ["track", "resolve"]
    assert row["note"] == "Local note"
    assert "Local note" not in c.get(url.replace("one", "two")).text
    msg.update(expected=row["expected"], action="reopen")
    assert tracked(c.post(url, json=msg))["phase"] == "pending"
    other.close()
    chat.close()


def test_old_seals_reappear_on_changed_evidence():
    from mathfactory.work import project_work

    checks = [{"kind": "lean", "current": False, "body": "old"}]
    snapshot = {
        "nodes": [{"id": "main", "title": "Test", "checks": checks}],
        "next": [],
    }

    def rows(events=()):
        return project_work("example", snapshot, events=events)["items"]

    (item,) = rows()
    assert item["kind"] == "seal"
    history = [
        {
            "item": item["id"],
            "seq": 1,
            "action": "set_aside",
            "note": "abc",
            "version": item["version"],
        }
    ]
    assert rows(history)[0]["phase"] == "resolved"
    checks[0]["body"] = "other"
    (changed,) = rows(history)
    assert changed["phase"] == "pending" and changed["note"] == ""
    assert changed["events"] == history
    checks.append({"kind": "lean", "current": True})
    assert rows(history) == []


def test_only_the_text_that_was_shown_is_sent(person, client_for, monkeypatch):
    asked = []

    def reply(prompt, emit, cancelled):
        asked.append(prompt)
        emit("a reply")
        return "complete"

    chat = person.open()
    second = person.open("two", controller=chat)
    c = client_for(person.app(chat, second))
    assert c.get("/chat/model").status_code == 401
    c.headers.update({"Authorization": "Bearer private"})
    data = turn().model_dump()
    # No model is chosen: the text can be read, and nothing can be sent.
    monkeypatch.setattr(pi, "configured", None)
    assert c.get("/chat/model").json() == {"model": "", "missing": pi.CHOOSE}
    shown = c.post("/chat/preview", json=data).json()
    assert "Which factor?" in shown["prompt"] and shown["consent"] is None
    assert shown["system"] == pi.ANSWERING
    refused = c.post("/chat/turns", json=dict(data, consent="0" * 64))
    assert refused.status_code == 409 and "No model" in refused.json()["detail"]
    bench.answers(monkeypatch, reply)
    assert c.get("/chat/model").json() == {
        "model": "scripted/scripted-1",
        "missing": "",
    }
    assert c.post("/chat/turns", json=data).status_code == 409
    data["consent"] = c.post("/chat/preview", json=data).json()["consent"]
    # The yes holds for this question, this project and this model.
    assert c.post("/chat/turns", json=dict(data, question="changed")).status_code == 409
    assert c.post("/chat/turns?project=two", json=data).status_code == 409
    other = pi.Choice(bench.STAND_IN.program, bench.PROVIDER, "scripted-2")
    with monkeypatch.context() as changed:
        changed.setattr(pi, "configured", lambda provider="", model="": other)
        assert c.post("/chat/turns", json=data).status_code == 409
    assert c.get("/chat/turns").json() == [] and asked == []
    assert c.post("/chat/turns", json=data).status_code == 202
    chat.worker.join()
    (row,) = chat.turns()
    assert (row["answer"], row["provider"], row["model"], row["state"]) == (
        "a reply",
        "pi",
        "scripted/scripted-1",
        "complete",
    )
    assert asked == [shown["prompt"]]
    second.close()
    chat.close()


def test_a_failure_says_why_and_older_answers_keep_their_name(person, monkeypatch):
    def reply(prompt, emit, cancelled):
        raise ValueError("The provider said: no credit")

    chat = person.open()
    bench.answers(monkeypatch, reply)
    bench.send(chat, turn())
    chat.worker.join()
    (row,) = chat.turns()
    assert (row["state"], row["reason"]) == ("failed", "The provider said: no credit")
    # An answer written before ADR 0025 stays readable, with who gave it.
    with chat.db:
        chat.db.execute("""UPDATE turns SET state='complete', answer='old',
            provenance=json_remove(json_set(provenance,'$.provider','claude'),'$.reason')""")
    (row,) = chat.turns()
    assert (row["provider"], row["model"], row["answer"]) == ("claude", None, "old")
    chat.close()


def test_retrieval_scope_and_provenance(person, monkeypatch):
    chat = person.open()
    node = chat.snapshot["nodes"][0]
    node.update(
        proof="generic argument. " * 600 + "\n\nCritical parity obstruction.\n<|end|>",
        uses=["factor"],
    )
    chat.snapshot["nodes"].append(
        dict(
            node,
            id="factor",
            statement="definition of a factor",
            uses=[],
            title="Factor",
        )
    )
    t = turn()
    t.question = "Which direct dependencies support the parity obstruction?"
    prompt, _, sources, edges = chat.preview(t)
    assert "Critical parity obstruction" in prompt and "<|end|>" not in prompt
    assert "60 words" not in prompt
    assert "definition of a factor" in prompt
    assert edges["uses"] == ["factor"]
    assert any("factor" in label for label in sources)
    t.project_context = False
    limited, _, _, edges = chat.preview(t)
    assert "definition of a factor" not in limited and edges is None
    t.project_context = True
    bench.answers(
        monkeypatch, lambda p, emit, stop: emit("private memory") or "complete"
    )
    bench.send(chat, t)
    chat.worker.join()
    assert chat.turns(with_context=True)[0]["edges"]["uses"] == ["factor"]
    chat.save(t.id)
    nxt = turn("b")
    nxt.thread = "c" * 32
    assert "private memory" not in chat.preview(nxt)[0]
    nxt.knowledge = True
    assert "private memory" in chat.preview(nxt)[0]
    nxt.ref = None
    with pytest.raises(ValueError, match="Attach"):
        chat.preview(nxt)
    chat.close()


def test_relevant_older_turn_and_question_budget(person, monkeypatch):
    chat = person.open()
    bench.answers(monkeypatch, lambda p, emit, stop: emit("draft") or "complete")
    for key in "abcdef":
        t = turn(key)
        t.question = "unique obstruction" if key == "a" else "other question"
        bench.send(chat, t)
        chat.worker.join()
    t = turn("f")
    t.question = "revisit the unique obstruction"
    prompt, history, _, _ = chat.preview(t)
    assert history[0]["id"] == "f" * 32
    assert history[1]["id"] == "a" * 32
    assert prompt.endswith(t.question)
    assert len(prompt) <= 32000
    chat.close()


def test_a_suggestion_for_the_whole_project_has_a_plain_title():
    from mathfactory.work import project_work

    snapshot = {
        "nodes": [],
        "next": [{"action": "plan", "node": "", "why": "no goal yet"}],
    }
    (item,) = project_work("fresh", snapshot)["items"]
    assert item["title"] == "Plan"
    snapshot["nodes"] = [{"id": "a", "title": "Lemma A", "checks": []}]
    snapshot["next"][0]["node"] = "a"
    titles = [i["title"] for i in project_work("fresh", snapshot)["items"]]
    assert "Plan · Lemma A" in titles
