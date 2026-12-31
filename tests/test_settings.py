"""Settings, the installation check and About (ADR 0019, ADR 0025)."""

import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

import bench
from mathfactory import doctor, local, settings
from mathfactory.api import create_app
from mathfactory.harness import HarnessAdapter
from mathfactory.partner import pi
from test_recent import project

ANSWERS = """
text = order()
open(os.environ["TOLD"], "a").write(text + "\\n")
say(type="message_end", message={"role": "assistant", "stopReason": "stop",
    "content": [{"type": "text", "text": "ready"}]})
say(type="agent_settled", aborted=False)
"""


def program(folder: Path, name: str) -> Path:
    """A program that only has a version."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text('#!/bin/sh\necho "' + name + ' 9.9"\n')
    path.chmod(0o755)
    return path


def node(folder: Path, number="v22.19.0") -> Path:
    path = program(folder, "node")
    path.write_text(f"#!/bin/sh\necho {number}\n")
    return path


CHOSEN = {"provider": bench.PROVIDER, "model": bench.MODEL}


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    """No pi of the person, no extension of theirs, and no choice left over."""
    for name in (pi.WINDOW, pi.WINDOW_NODE):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path / "agent"))
    monkeypatch.setenv("TOLD", str(tmp_path / "told"))
    monkeypatch.setattr(pi, "configured", None)


def test_settings_start_empty_and_are_kept_for_the_user_only(tmp_path):
    data = tmp_path / "data"
    assert settings.load(data) == settings.Settings()
    chosen = settings.Settings.model_validate({"pi": CHOSEN, "editor": "zed"})
    settings.save(data, chosen)
    assert settings.load(data) == chosen
    assert stat.S_IMODE(os.stat(settings.path(data)).st_mode) == 0o600
    # A file that cannot be read is reported, never replaced by the defaults.
    settings.path(data).write_text("{not json")
    with pytest.raises(ValueError, match="cannot be read"):
        settings.load(data)
    settings.path(data).write_text('{"secret": "key"}')
    with pytest.raises(ValueError, match="cannot be read"):
        settings.load(data)


def test_settings_from_before_are_read_without_the_old_providers(tmp_path):
    """Codex and Claude Code are not started any more. Their choices go; the
    rest stays, and no model is made up from them (ADR 0025)."""
    data = tmp_path / "data"
    data.mkdir()
    old = {
        "version": 1,
        "providers": {
            "codex": {"enabled": True, "command": None, "model": "gpt-5"},
            "claude": {"enabled": False, "command": "/x/claude", "model": None},
        },
        "pi": {"command": None, "provider": None, "model": None, "minutes": 20},
        "editor": "zed",
    }
    settings.path(data).write_text(json.dumps(old))
    found = settings.load(data)
    assert (found.editor, found.pi.minutes, found.pi.model) == ("zed", 20, None)
    settings.save(data, found)
    assert "providers" not in settings.path(data).read_text()


def test_the_pi_that_runs(tmp_path, monkeypatch):
    own = program(tmp_path / "own", "pi")
    found = program(tmp_path / "path", "pi")
    windows = program(tmp_path / "window", "pi")
    monkeypatch.setenv("PATH", str(found.parent))
    nothing = settings.Settings()
    assert settings.executable(nothing) == found
    # The window's own goes before another version somewhere on the computer.
    monkeypatch.setenv(pi.WINDOW, str(windows))
    assert settings.executable(nothing) == windows
    named = settings.Settings(pi=settings.Pi(command=str(own)))
    assert settings.executable(named) == own


def test_the_claude_extension_is_a_switch(tmp_path, monkeypatch):
    data = tmp_path / "data"
    program(tmp_path / "bin", "pi")
    monkeypatch.setenv("PATH", f"{tmp_path}/bin:/usr/bin:/bin")
    configured = settings.resolver(data)

    def save(claude):
        chosen = settings.Settings(pi=settings.Pi(**CHOSEN, claude=claude))
        settings.save(data, chosen)

    # Not installed: switched on, there is still nothing to load.
    save(True)
    assert settings.bridge() is None and configured().extension is None
    folder = tmp_path / "agent/npm/node_modules/pi-claude-bridge"
    folder.mkdir(parents=True)
    (folder / "package.json").write_text("{}")
    assert configured().extension == folder
    # Installed is not switched on.
    save(False)
    assert settings.bridge() == folder and configured().extension is None
    assert settings.overview(data)["pi"]["bridge"] == str(folder)


@pytest.fixture
def installed(tmp_path, monkeypatch, client_for):
    """The private link of `mathfactory open`, with a project and a fake mh."""
    mh = tmp_path / "mh"
    mh.write_text('#!/bin/sh\necho "mathharness 1.2.3"\n')
    mh.chmod(0o755)
    library = local.Library(tmp_path / "data")
    library.add(project(tmp_path, "one"))
    monkeypatch.setattr(pi, "configured", settings.resolver(library.data))
    monkeypatch.setenv("PATH", str(tmp_path / "path") + os.pathsep + "/usr/bin:/bin")
    app = create_app(
        dict(library.paths),
        HarnessAdapter(str(mh)),
        token="secret",
        host="testserver",
        library=library,
    )
    c = client_for(app)
    return c, library, tmp_path


def test_settings_need_the_private_link(installed):
    c, _, _ = installed
    for method, path in (
        ("get", "/api/settings"),
        ("post", "/api/settings"),
        ("get", "/api/doctor"),
        ("get", "/api/setup"),
        ("post", "/api/setup"),
        ("get", "/api/about"),
        ("post", "/api/settings/pi/check"),
        ("post", "/api/settings/pi/models"),
        ("post", "/api/settings/pi/test"),
        ("get", "/api/settings/pi/providers"),
        ("get", "/api/settings/pi/signin"),
        ("post", "/api/settings/pi/signin"),
        ("post", "/api/settings/pi/signin/answer"),
        ("post", "/api/settings/pi/signin/cancel"),
    ):
        assert getattr(c, method)(path).status_code == 401


def test_settings_are_read_and_saved_through_the_page(installed):
    c, library, tmp_path = installed
    c.headers.update({"Authorization": "Bearer secret"})
    found = program(tmp_path / "path", "pi")
    shown = c.get("/api/settings").json()
    assert shown["settings"] == settings.Settings().model_dump()
    assert shown["pi"] == {"found": str(found), "window": False, "bridge": ""}
    assert shown["data"] == str(library.data)
    saved = c.post("/api/settings", json={"pi": CHOSEN}).json()
    assert saved["settings"]["pi"]["model"] == bench.MODEL
    assert settings.load(library.data).pi.provider == bench.PROVIDER
    # Another program is refused, and so is anything the file does not know.
    elsewhere = program(tmp_path / "other", "python3")
    refused = c.post("/api/settings", json={"pi": {"command": str(elsewhere)}})
    assert refused.status_code == 409 and "named pi" in refused.json()["detail"]
    assert c.post("/api/settings", json={"api_key": "x"}).status_code == 422
    assert c.post("/api/settings", json={"editor": "vim -c !sh"}).status_code == 422
    # A broken file is reported, not overwritten by reading it.
    settings.path(library.data).write_text("{")
    assert c.get("/api/settings").status_code == 409
    assert settings.path(library.data).read_text() == "{"


def test_a_test_message_is_sent_only_on_request(installed, monkeypatch):
    c, _, tmp_path = installed
    c.headers.update({"Authorization": "Bearer secret"})
    stand_in = bench.stand_in_pi(tmp_path, ANSWERS)
    monkeypatch.setenv("PATH", f"{stand_in.parent}:/usr/bin:/bin")
    told = tmp_path / "told"
    test = "/api/settings/pi/test"
    # Only with consent, and only to a model the person chose.
    assert c.post(test, json={}).status_code == 422
    assert c.post(test, json={"send": "yes"}).status_code == 422
    off = c.post(test, json={"send": True})
    assert off.status_code == 409 and "No model" in off.json()["detail"]
    c.post("/api/settings", json={"pi": CHOSEN})
    assert not told.exists()
    assert c.post(test, json={"send": True}).json() == {"reply": "ready"}
    assert len(told.read_text().splitlines()) == 1
    # One that fails says so, with the end of what it printed.
    bench.stand_in_pi(
        tmp_path, "order()\nsys.stderr.write('Invalid key\\n')\nsys.exit(1)\n"
    )
    failed = c.post(test, json={"send": True})
    assert failed.status_code == 409 and "Invalid key" in failed.json()["detail"]


def test_signing_in_through_the_page(installed, monkeypatch):
    """The routes, with a stand-in for pi. The real one is in test_signin.py."""
    c, _, tmp_path = installed
    c.headers.update({"Authorization": "Bearer secret"})
    where = "/api/settings/pi/signin"
    assert c.get(where).json()["state"] == "none"
    body = """
order()
say(type="extension_ui_request", id="k", method="input",
    title=json.dumps({"type": "secret", "message": "The key"}))
given = hear()
say(type="extension_ui_request", id="n", method="notify",
    message=json.dumps({"type": "end", "done": True}))
hear()
"""
    stand_in = bench.stand_in_pi(tmp_path, body)
    monkeypatch.setenv("PATH", f"{stand_in.parent}:/usr/bin:/bin")
    wrong = {"provider": "deepseek", "kind": "oauth2"}
    assert c.post(where, json=wrong).status_code in (409, 422)
    begun = c.post(where, json={"provider": "deepseek", "kind": "api_key"})
    assert begun.status_code == 202 and begun.json()["state"] == "running"

    def until(ready):
        for _ in range(400):
            view = c.get(where).json()
            if ready(view):
                return view
            time.sleep(0.02)
        raise AssertionError(view)

    asked = until(lambda v: v["question"])["question"]
    assert (asked["type"], asked["message"]) == ("secret", "The key")
    late = c.post(where + "/answer", json={"question": "old", "value": "x"})
    assert late.status_code == 409
    entered = {"question": asked["id"], "value": "not-a-real-key"}
    assert "not-a-real-key" not in c.post(where + "/answer", json=entered).text
    done = until(lambda v: v["state"] != "running")
    assert done["state"] == "done" and "not-a-real-key" not in json.dumps(done)


def test_the_installation_and_about(installed, monkeypatch):
    c, _, tmp_path = installed
    c.headers.update({"Authorization": "Bearer secret"})
    seen = []

    def examine(folder, mh):
        seen.append((folder, mh))
        return [doctor.Check("Required", "Python", doctor.OK, "3.12")]

    monkeypatch.setattr(doctor, "examine", examine)
    report = c.get("/api/doctor", params={"project": "one"}).json()
    assert report["checks"][0]["name"] == "Python"
    assert report["summary"] == ["Everything required is there."]
    assert seen == [((tmp_path / "one").resolve(), tmp_path / "mh")]
    assert c.get("/api/doctor").status_code == 200 and seen[-1][0] is None
    assert c.get("/api/doctor", params={"project": "two"}).status_code == 404
    about = c.get("/api/about").json()
    assert about["mathharness"] == "mathharness 1.2.3"
    assert about["mathfactory"] and about["python"] and about["platform"]


def test_without_an_installed_library_there_are_no_settings(tmp_path, client_for):
    app = create_app({"one": project(tmp_path, "one")}, HarnessAdapter("mh"))
    c = client_for(app)
    assert c.get("/api/settings").status_code == 404
    assert c.get("/api/about").status_code == 404


@pytest.mark.skipif(
    not all(os.getenv(k) for k in ("MF_FIREFOX", "MF_MH", "MF_ERDOS")),
    reason="Set MF_FIREFOX, MF_MH and MF_ERDOS for the browser test",
)
def test_settings_and_help_in_the_browser(tmp_path):
    """The real command, a real browser, a stand-in for pi: a model is chosen,
    pi is checked and answers a test message; Help names the versions."""
    from playwright.sync_api import expect, sync_playwright

    stand_in = bench.stand_in_pi(tmp_path, ANSWERS)
    node(tmp_path)
    environment = {
        **os.environ,
        "MF_DATA": str(tmp_path / "data"),
        "PATH": str(stand_in.parent) + os.pathsep + os.environ["PATH"],
        "PYTHONPATH": str(Path(__file__).parents[1] / "src"),
    }
    command = [sys.executable, "-m", "mathfactory", "open", os.environ["MF_ERDOS"]]
    command += ["--mh", os.environ["MF_MH"], "--no-browser"]
    server = subprocess.Popen(
        command, stdout=subprocess.PIPE, text=True, env=environment
    )
    try:
        assert server.stdout is not None
        link = next(line.strip() for line in server.stdout if line.startswith("http"))
        with sync_playwright() as pw:
            browser = pw.firefox.launch(executable_path=os.environ["MF_FIREFOX"])
            page = browser.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            asked: list[str] = []

            def answer(dialog):
                asked.append(dialog.message)
                dialog.accept()

            page.on("dialog", answer)
            page.goto(link)
            expect(page.locator("#reader h1")).not_to_be_empty()
            page.click("#settings")
            # Started without the Partner: the page says how to turn it on.
            expect(page.locator(".settings-note").first).to_contain_text("--partner")
            part = page.get_by_role("group", name="Model", exact=True)
            result = part.locator(".settings-result")
            part.get_by_role("button", name="Show the models").click()
            expect(result).to_contain_text("pi offers 1 model")
            expect(part.locator("select")).to_have_value("")
            part.get_by_role("button", name="Send a test message").click()
            expect(result).to_contain_text("Choose a model and save first")
            part.locator("select").select_option('["scripted","scripted-1"]')
            page.click(".settings-save .primary")
            expect(page.locator(".settings-status")).to_contain_text("Saved")
            assert asked == [] and not (tmp_path / "told").exists()
            part.get_by_role("button", name="Send a test message").click()
            expect(result).to_contain_text("Answered: ready")
            assert "scripted/scripted-1" in asked[0] and "may cost money" in asked[0]
            page.get_by_text("More", exact=True).click()
            page.get_by_role("button", name="Check", exact=True).click()
            expect(page.locator(".settings-part").first).to_contain_text(
                "pi 0.0-stand-in, Node v22.19.0"
            )
            # Not installed: the switch says how, and cannot be used.
            plan = page.get_by_role("group", name="Claude plan")
            expect(plan.locator("input")).to_be_disabled()
            expect(plan).to_contain_text("pi install npm:pi-claude-bridge")
            expect(page.locator(".doctor-summary")).to_be_visible(timeout=60000)
            # The address keeps the area.
            page.reload()
            expect(page.locator(".settings-provider")).to_have_count(3)
            page.click("#help")
            expect(page.locator(".help-about")).to_contain_text("Math Factory")
            expect(page.locator(".help-areas")).to_contain_text("Graph")
            assert errors == []
            browser.close()
        saved = settings.load(tmp_path / "data")
        assert (saved.pi.provider, saved.pi.model) == tuple(CHOSEN.values())
    finally:
        server.terminate()
        server.wait(timeout=10)


@pytest.mark.skipif(not os.getenv("MF_FIREFOX"), reason="Opt-in Firefox test")
def test_a_server_without_settings_says_so(tmp_path, client_for, monkeypatch):
    """`mathfactory dev` serves the same page as `mathfactory open` and has
    no settings: the page says that in one line, and nothing fails."""
    from playwright.sync_api import expect, sync_playwright

    data = json.loads(
        (Path(__file__).parent / "fixtures/erdos-excerpt.json").read_text()
    )
    monkeypatch.setattr(HarnessAdapter, "snapshot", lambda self, path: dict(data))
    folder = project(tmp_path, "example")
    client = client_for(create_app({"example": folder}, HarnessAdapter("mh")))
    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.environ["MF_FIREFOX"])
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def serve(route):
            res = client.request(route.request.method, route.request.url)
            route.fulfill(
                status=res.status_code,
                body=res.content,
                content_type=res.headers.get("content-type", "text/plain"),
            )

        page.route("http://testserver/**", serve)
        page.goto("http://testserver/")
        expect(page.locator(".bench-step")).to_have_count(7)
        expect(page.locator("#settings")).to_be_visible()
        page.click("#settings")
        note = page.locator("#library .settings-note")
        expect(note).to_have_count(1)
        expect(note).to_contain_text("This server has no settings")
        expect(note).to_contain_text("mathfactory open")
        expect(page.locator("#library .recent-error")).to_have_count(0)
        page.click("#help")
        expect(page.locator(".help-areas")).to_contain_text("Graph")
        expect(page.locator("#library .recent-error")).to_have_count(0)
        expect(page.locator("#library")).not_to_contain_text("launcher")
        # The page knows this server by the answer's status, not by the words
        # of its own message.
        status = "(e) => [e.status, e.message]"
        assert page.evaluate(f"get('/api/settings').catch({status})") == [
            404,
            "Request failed (404)",
        ]
        assert page.evaluate(f"post('/api/nowhere', {{}}).catch({status})") == [
            404,
            "Not Found",
        ]
        assert page.evaluate("noRoute({status: 404, message: 'any words'})")
        assert not page.evaluate("noRoute({message: 'Request failed (404)'})")
        # Another failure of the same address is shown as what it is.
        page.route(
            "http://testserver/api/settings",
            lambda route: route.fulfill(
                status=500, body="{}", content_type="application/json"
            ),
        )
        page.click("#settings")
        expect(page.locator("#library .recent-error")).to_have_text(
            "Request failed (500)"
        )
        expect(page.locator("#library .settings-note")).to_have_count(0)
        assert errors == []
        browser.close()


# --- pi, with which the Partner works (ADR 0022) ----------------------------


def test_no_model_is_chosen_for_the_person(tmp_path):
    chosen = settings.Settings().pi
    assert (chosen.command, chosen.provider, chosen.model) == (None, None, None)
    assert chosen.minutes == 10
    assert settings.resolver(tmp_path / "data")() is None


def test_pi_works_only_with_a_chosen_model(tmp_path, monkeypatch):
    data = tmp_path / "data"
    found = program(tmp_path / "bin", "pi")
    monkeypatch.setenv("PATH", f"{found.parent}:/usr/bin:/bin")
    configured = settings.resolver(data)

    def save(**more):
        settings.save(data, settings.Settings.model_validate({"pi": more}))

    save(provider="one")
    assert configured() is None
    save(provider="one", model="@cf/a/b-1:free", minutes=20)
    chosen = configured()
    assert (str(chosen.program), chosen.provider) == (str(found), "one")
    assert (chosen.model, chosen.minutes) == ("@cf/a/b-1:free", 20)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    assert configured() is None


@pytest.mark.parametrize(
    "wrong",
    [
        {"provider": "--x"},
        {"provider": "a", "model": "-c"},
        {"provider": "a", "model": "a b"},
        {"minutes": 0},
        {"minutes": 61},
    ],
)
def test_what_pi_is_given_is_plain(wrong):
    with pytest.raises(ValueError):
        settings.Pi(**wrong)


def test_the_command_of_pi_is_a_program_named_pi(tmp_path):
    other = program(tmp_path / "bin", "other")
    chosen = settings.Settings.model_validate({"pi": {"command": str(other)}})
    with pytest.raises(ValueError, match="named pi"):
        settings.save(tmp_path / "data", chosen)


def test_the_page_checks_pi_and_lists_what_it_offers(installed, monkeypatch):
    client, _, tmp_path = installed
    stand_in = bench.stand_in_pi(tmp_path, "order()")
    runs = node(tmp_path / "bin")
    monkeypatch.setenv("PATH", f"{runs.parent}:{stand_in.parent}:/usr/bin:/bin")
    client.headers["Authorization"] = "Bearer secret"
    assert client.get("/api/settings").json()["pi"]["found"] == str(stand_in)
    assert client.post("/api/settings/pi/check").json() == {
        "program": str(stand_in),
        "version": "pi 0.0-stand-in, Node v22.19.0",
    }
    # In pi's own order, and nothing is chosen.
    assert client.post("/api/settings/pi/models").json() == {
        "models": [{"provider": "scripted", "id": "scripted-1", "name": "Stand-in"}]
    }
    assert client.get("/api/settings").json()["settings"]["pi"]["model"] is None
    node(runs.parent, "v20.1.0")
    refused = client.post("/api/settings/pi/check")
    assert refused.status_code == 409 and "22.19" in refused.json()["detail"]
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    refused = client.post("/api/settings/pi/models")
    assert refused.status_code == 409 and "not found" in refused.json()["detail"]


def test_the_installation_check_names_pi(tmp_path, monkeypatch):
    stand_in = bench.stand_in_pi(tmp_path, "order()")
    runs = node(tmp_path / "bin")
    monkeypatch.setenv("PATH", f"{runs.parent}:{stand_in.parent}")

    def line():
        return next(c for c in doctor.examine(None, None) if c.name.startswith("pi,"))

    assert (line().state, line().hint) == (doctor.OK, "")
    node(runs.parent, "v20.1.0")
    assert line().state == doctor.WARNING and "22.19" in line().hint
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert line().state == doctor.ABSENT and "Partner" in line().hint


def test_the_first_page_is_shown_until_it_was_read(installed):
    c, library, _ = installed
    c.headers.update({"Authorization": "Bearer secret"})
    assert c.get("/api/setup").json() == {"seen": False}
    c.post("/api/setup")
    assert c.get("/api/setup").json() == {"seen": True}
    # The settings are still those the person made: none.
    assert not settings.path(library.data).exists()


def test_a_sandbox_just_set_up_is_found_at_once(installed, monkeypatch):
    c, _, _ = installed
    c.headers.update({"Authorization": "Bearer secret"})
    monkeypatch.setitem(pi._fences, "/pi", (time.monotonic(), pi.Fence(False, "no")))
    c.get("/api/doctor")
    assert "/pi" in pi._fences
    c.get("/api/doctor", params={"fresh": True})
    assert "/pi" not in pi._fences
