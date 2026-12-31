"""Projects opened before, and opening one from the page (ADR 0015, step 1)."""

import copy
import json
import os
import subprocess
from pathlib import Path

import pytest

from mathfactory import __main__ as cli
from mathfactory import local
from mathfactory.api import create_app
from mathfactory.harness import HarnessAdapter

IDENTITY = [
    "-c",
    "user.name=someone",
    "-c",
    "user.email=1+someone@users.noreply.github.com",
]


def project(root: Path, name: str, git: bool = False) -> Path:
    path = root / name
    path.mkdir()
    (path / "mh.toml").write_text(f'name = "{name}"\n')
    if git:
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
            subprocess.run(
                ["git", *IDENTITY, "-C", str(path), *args],
                check=True,
                capture_output=True,
            )
    return path


@pytest.fixture
def sample(monkeypatch):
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


def test_the_library_names_and_remembers_projects(tmp_path):
    data = tmp_path / "data"
    one = project(tmp_path, "erdos")
    two = project(tmp_path, "two")
    (tmp_path / "elsewhere").mkdir()
    library = local.Library(data)
    assert library.add(one) == "erdos"
    # The same folder twice is one project.
    assert library.add(str(one) + "/") == "erdos"
    # Another folder of the same name gets a number.
    assert library.add(project(tmp_path / "elsewhere", "erdos")) == "erdos-2"
    with pytest.raises(ValueError, match="No such folder"):
        library.add(tmp_path / "missing")
    with pytest.raises(ValueError, match="no mh.toml"):
        library.add(tmp_path)
    # A later session offers what an earlier one opened.
    later = local.Library(data)
    later.add(two)
    entries = later.recent()
    assert [e["name"] for e in entries] == ["two", "erdos", "erdos"]
    assert [e["open"] for e in entries] == ["two", None, None]
    # A folder that is no longer a project is left out.
    (one / "mh.toml").unlink()
    assert [e["name"] for e in local.Library(data).recent()] == ["two", "erdos"]


def test_the_read_only_app_opens_a_folder_on_request(tmp_path, sample, client_for):
    one = project(tmp_path, "one")
    two = project(tmp_path, "two")
    library = local.Library(tmp_path / "data")
    library.add(one)
    local.Library(tmp_path / "data").add(two)
    app = create_app(
        dict(library.paths),
        HarnessAdapter("mh"),
        token="secret",
        host="testserver",
        library=library,
    )
    c = client_for(app)
    assert c.get("/api/recent").status_code == 401
    assert c.post("/api/open", json={"path": str(two)}).status_code == 401
    c.headers.update({"Authorization": "Bearer secret"})
    assert [e["open"] for e in c.get("/api/recent").json()] == [None, "one"]
    assert c.get("/api/projects/two/snapshot").status_code == 404
    refused = c.post("/api/open", json={"path": str(tmp_path)})
    assert refused.status_code == 409 and "no mh.toml" in refused.json()["detail"]
    assert c.post("/api/open", json={"path": str(two), "x": 1}).status_code == 422
    assert c.post("/api/open", json={"path": str(two)}).json() == {"id": "two"}
    assert c.get("/api/projects/two/snapshot").json()["name"] == "two"
    assert {p["id"] for p in c.get("/api/projects").json()} == {"one", "two"}


def test_without_an_installed_library_there_is_no_opening(tmp_path, client_for):
    app = create_app({"one": project(tmp_path, "one")}, HarnessAdapter("mh"))
    c = client_for(app)
    assert c.get("/api/recent").status_code == 404
    assert c.post("/api/open", json={"path": "/"}).status_code in (404, 405)


def test_the_partner_opens_a_git_project_on_request(
    tmp_path, sample, client_for, monkeypatch
):
    from mathfactory.partner.web import create_chat_app

    monkeypatch.setenv("MF_DATA", str(tmp_path / "data"))
    mh = tmp_path / "mh"
    mh.write_text("#!/bin/sh\n")
    mh.chmod(0o755)
    library = local.Library(tmp_path / "data")
    scopes: dict = {}
    args = type("Args", (), {})()
    previous = os.umask(0o022)
    try:
        session, opener = cli.partner_session(args, library, mh, scopes)
    finally:
        os.umask(previous)
    app = create_chat_app(
        session, "secret", "testserver", scopes={}, library=library, opener=opener
    )
    c = client_for(app)
    c.headers.update({"Authorization": "Bearer secret"})
    assert c.get("/api/projects").json() == []
    # No project named: there is no default one.
    assert c.get("/chat/turns").status_code == 404
    plain = project(tmp_path, "plain")
    refused = c.post("/api/open", json={"path": str(plain)})
    assert refused.status_code == 409 and "Git repository" in refused.json()["detail"]
    # Refused before it was recorded.
    assert c.get("/api/recent").json() == []
    repo = project(tmp_path, "erdos", git=True)
    # A folder is a project under its own name, whatever it is called.
    assert c.post("/api/open", json={"path": str(repo)}).json() == {"id": "erdos"}
    assert c.post("/api/open", json={"path": str(repo)}).json() == {"id": "erdos"}
    assert c.get("/api/projects").json() == [{"id": "erdos"}]
    assert c.get("/chat/turns?project=erdos").json() == []
    # Settings and About, also with the Partner, only with the private link.
    assert c.get("/api/settings").json()["data"] == str(library.data)
    assert c.get("/api/about").json()["mathharness"] is None
    del c.headers["Authorization"]
    assert c.get("/api/settings").status_code == 401
    session.close()
    for scope in scopes.values():
        scope.close()


@pytest.mark.parametrize("partner", [False, True])
def test_open_without_a_folder_outside_a_project(
    tmp_path, sample, monkeypatch, capsys, partner
):
    mh = tmp_path / "mh"
    mh.write_text("#!/bin/sh\n")
    mh.chmod(0o755)
    monkeypatch.setenv("MF_DATA", str(tmp_path / "data"))
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    seen = {}

    def serve(args, library, found, session, scopes, opener):
        seen.update(paths=dict(library.paths), session=session)
        return 0

    monkeypatch.setattr(cli, "serve_link", serve)
    flags = ["--browser", *(["--partner"] if partner else [])]
    previous = os.umask(0o022)
    try:
        assert cli.main(["open", "--mh", str(mh), *flags]) == 0
        assert seen["paths"] == {}
        assert (seen["session"] is not None) == partner
        # Inside a project, that project, as before.
        inside = project(tmp_path, "inside", git=True)
        monkeypatch.chdir(inside)
        assert cli.main(["open", "--mh", str(mh), *flags]) == 0
        assert seen["paths"] == {"inside": inside.resolve()}
    finally:
        os.umask(previous)


def test_choosing_a_project_in_the_browser(tmp_path, sample, client_for):
    if not os.getenv("MF_FIREFOX"):
        pytest.skip("Set MF_FIREFOX for the interactive UI test")
    from playwright.sync_api import expect, sync_playwright

    one = project(tmp_path, "one")
    local.Library(tmp_path / "data").add(one)
    library = local.Library(tmp_path / "data")
    host = "127.0.0.1:8768"
    client = client_for(
        create_app({}, HarnessAdapter("mh"), token="test", host=host, library=library)
    )
    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.getenv("MF_FIREFOX"))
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
        # Started without a project: the Projects area, with the recent list.
        expect(page.locator(".recent")).to_contain_text("Opened before")
        expect(page.locator(".shelf .meta").first).to_contain_text(
            "No project is open yet"
        )
        page.fill("#recent-path", str(tmp_path))
        page.click(".recent-open button")
        expect(page.locator(".recent-error")).to_contain_text("no mh.toml")
        page.locator(".recent .project-row", has_text="one").click()
        expect(page.locator("#reader h1")).to_have_text("Test")
        expect(page.locator("#projects")).to_have_value("one")
        page.click("#dashboard")
        expect(page.locator(".recent")).to_contain_text(
            "Every project opened before is open"
        )
        assert errors == []
        browser.close()
