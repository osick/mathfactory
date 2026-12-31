"""The Files area: a project's own files, read-only (ADR 0018)."""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from mathfactory import files, local
from mathfactory.api import create_app
from mathfactory.harness import HarnessAdapter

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


@pytest.fixture
def repo(tmp_path):
    """A committed project, then changed: one file edited, one new, one
    ignored, a binary, a link out of the folder and one inside it."""
    path = tmp_path / "project"
    (path / "blueprint").mkdir(parents=True)
    (path / "lean").mkdir()
    (path / "mh.toml").write_text('name = "example"\n')
    (path / ".gitignore").write_text("secret.env\nbuild/\n")
    (path / "blueprint/a.md").write_text("---\nkind: lemma\n---\nOld $x$.\n")
    (path / "lean/A.lean").write_text("theorem a : True := trivial\n")
    (path / "figure.png").write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0")
    git(path, "init", "-q")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "first")
    (path / "blueprint/a.md").write_text("---\nkind: lemma\n---\nNew $x$.\n")
    (path / "notes").mkdir()
    (path / "notes/idea.md").write_text("An idea\n")
    (path / "secret.env").write_text("TOKEN=1\n")
    (path / "build").mkdir()
    (path / "build/out.txt").write_text("built\n")
    outside = tmp_path / "outside.md"
    outside.write_text("Not the project's\n")
    (path / "away.md").symlink_to(outside)
    (path / "again.md").symlink_to(path / "blueprint/a.md")
    return path


def paths(listing):
    return {f["path"]: f["state"] for f in listing["files"]}


def test_a_git_project_lists_what_git_tracks_and_new_files(repo):
    listing = files.listing(repo)
    assert listing["git"] is True and listing["truncated"] is False
    assert listing["root"] == str(repo.resolve())
    assert paths(listing) == {
        ".gitignore": "",
        "again.md": "U",
        "blueprint/a.md": "M",
        "figure.png": "",
        "lean/A.lean": "",
        "mh.toml": "",
        "notes/idea.md": "U",
    }


def test_staged_changes_count_as_changed(repo):
    git(repo, "add", "blueprint/a.md")
    assert paths(files.listing(repo))["blueprint/a.md"] == "M"


def test_reading_a_changed_file_brings_its_committed_text(repo):
    entry = files.read(repo, "blueprint/a.md")
    assert entry["state"] == "M" and entry["text"].endswith("New $x$.\n")
    assert entry["head"].endswith("Old $x$.\n")
    fresh = files.read(repo, "notes/idea.md")
    assert fresh["state"] == "U" and fresh["head"] is None
    same = files.read(repo, "lean/A.lean")
    assert same["state"] == "" and same["head"] is None
    # A link inside the folder is read as its target.
    assert files.read(repo, "again.md")["text"].endswith("New $x$.\n")


@pytest.mark.parametrize(
    "path",
    [
        "",
        "../outside.md",
        "away.md",  # a link out of the folder
        str(Path("/etc/hostname")),
        "secret.env",  # ignored by Git
        "build/out.txt",
        ".git/config",
        ".git/HEAD",
        "blueprint",
        "blueprint/../mh.toml",
        "a\0b",
        "x" * 5000,
    ],
)
def test_only_listed_files_of_the_project_are_read(repo, path):
    with pytest.raises(LookupError):
        files.read(repo, path)


def test_binary_and_large_files_are_named_not_shown(repo, monkeypatch):
    binary = files.read(repo, "figure.png")
    assert binary["text"] is None and binary["reason"] == "Not a text file"
    (repo / "notes/latin1.txt").write_bytes("caf\xe9\n".encode("latin-1"))
    assert files.read(repo, "notes/latin1.txt")["reason"] == "Not a text file"
    monkeypatch.setattr(files, "MAX_BYTES", 10)
    large = files.read(repo, "mh.toml")
    assert large["text"] is None and large["reason"].startswith("Larger than")
    assert large["size"] == len('name = "example"\n')


def test_a_folder_without_git_is_listed_without_hidden_and_build_folders(tmp_path):
    root = tmp_path / "plain"
    for name in [
        "mh.toml",
        "blueprint/a.md",
        ".hidden.md",
        ".lake/build/x.olean",
        "__pycache__/x.pyc",
        "node_modules/p/index.js",
        ".mathfactory/records/assessment/r.json",
    ]:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("x\n")
    listing = files.listing(root)
    assert listing["git"] is False
    assert paths(listing) == {
        ".mathfactory/records/assessment/r.json": "",
        "blueprint/a.md": "",
        "mh.toml": "",
    }
    assert files.read(root, "blueprint/a.md")["text"] == "x\n"
    with pytest.raises(LookupError):
        files.read(root, ".hidden.md")


def test_long_lists_are_cut_short(tmp_path, monkeypatch):
    root = tmp_path / "many"
    root.mkdir()
    for i in range(6):
        (root / f"f{i}.md").write_text("x")
    monkeypatch.setattr(files, "MAX_FILES", 3)
    listing = files.listing(root)
    assert listing["truncated"] is True and len(listing["files"]) == 3


def test_without_a_working_git_the_folder_is_walked(repo, monkeypatch):
    def broken(*args, **kwargs):
        raise OSError("no git")

    monkeypatch.setattr(files.reading.subprocess, "run", broken)
    listing = files.listing(repo)
    assert listing["git"] is False
    # Without Git nothing says the secret is ignored, but hidden-by-name rules
    # and links out of the folder still hold.
    assert "away.md" not in paths(listing)
    assert "blueprint/a.md" in paths(listing)


def test_the_routes_need_the_private_link_and_stay_in_the_project(repo, client_for):
    app = create_app(
        {"example": repo}, HarnessAdapter("mh"), token="secret", host="testserver"
    )
    c = client_for(app)
    assert c.get("/api/projects/example/files").status_code == 401
    assert c.get("/api/projects/example/file?path=mh.toml").status_code == 401
    c.headers.update({"Authorization": "Bearer secret"})
    assert "blueprint/a.md" in paths(c.get("/api/projects/example/files").json())
    entry = c.get("/api/projects/example/file", params={"path": "blueprint/a.md"})
    assert entry.json()["head"].endswith("Old $x$.\n")
    assert c.get("/api/projects/other/files").status_code == 404
    for bad in ["../outside.md", "secret.env", ".git/config", "away.md"]:
        r = c.get("/api/projects/example/file", params={"path": bad})
        assert r.status_code == 404, bad
    assert c.get("/api/projects/example/file").status_code == 422
    too_long = c.get("/api/projects/example/file", params={"path": "x" * 5000})
    assert too_long.status_code == 422
    # Read-only: no route writes.
    assert c.put("/api/projects/example/file?path=mh.toml").status_code == 405
    assert c.post("/api/projects/example/files").status_code == 405


def test_reading_files_in_the_browser(repo, tmp_path, client_for, monkeypatch):
    if not os.getenv("MF_FIREFOX"):
        pytest.skip("Set MF_FIREFOX for the interactive UI test")
    import copy
    import json

    from playwright.sync_api import expect, sync_playwright

    data = json.loads(
        (Path(__file__).parent / "fixtures/erdos-excerpt.json").read_text()
    )
    check = {
        "kind": "lean",
        "verdict": "pass",
        "by": "mh verify",
        "at": "2026-12-01T10:00:00Z",
        "current": False,
        "file": "checks/a/20261201T100000Z-lean.md",
        "body": "",
    }
    (repo / "checks/a").mkdir(parents=True)
    (repo / check["file"]).write_text("# Lean check\n\nPassed.\n")
    data["nodes"][0].update(
        id="a",
        title="Lemma A",
        file="blueprint/a.md",
        lean=["X.a"],
        uses=[],
        checks=[check],
    )
    monkeypatch.setattr(
        HarnessAdapter,
        "snapshot",
        lambda self, path: {**copy.deepcopy(data), "name": "example"},
    )
    host = "127.0.0.1:8769"
    # As `mathfactory open` serves it: the product.
    library = local.Library(tmp_path / "data")
    library.add(repo)
    key = next(iter(library.paths))
    client = client_for(
        create_app(
            dict(library.paths),
            HarnessAdapter("mh"),
            token="test",
            host=host,
            library=library,
        )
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
            res = client.request(r.method, r.url, headers=headers)
            route.fulfill(
                status=res.status_code,
                body=res.content,
                content_type=res.headers["content-type"],
            )

        page.route("**/*", serve)
        page.goto("http://" + host + "/#test")
        expect(page.locator("#reader h1")).not_to_be_empty()
        # The product's menu (ADR 0020, W4): four places and three more.
        expect(page.locator("#areas button:visible")).to_have_text(
            ["Workbench", "Graph", "Files", "History", "Projects", "Settings", "Help"]
        )
        # Your notes, reached from the Workbench: Suggested and Your notes.
        # The Workbench stays lit.
        page.locator("#work").dispatch_event("click")
        expect(page.locator(".work-part")).to_have_text(["Suggested", "Your notes"])
        page.click(".work-part:has-text('Suggested')")
        expect(page.locator(".work-part[aria-pressed=true]")).to_have_text("Suggested")
        expect(page.locator("#workbench")).to_have_attribute("aria-pressed", "true")
        expect(page).to_have_url("http://" + host + f"/#/{key}/next")
        # The address of a page that left opens its stage in the Workbench.
        for old, stage in (
            ("agents", "experiment"),
            ("artifacts", "results"),
            ("reviews", "reviews"),
        ):
            page.goto("http://" + host + f"/#/{key}/{old}")
            expect(page.locator(".bench-stage h2")).to_have_text(stage.capitalize())
            expect(page).to_have_url(
                re.compile(re.escape("http://" + host + f"/#/{key}/workbench/{stage}"))
            )
        page.click("#files")
        expect(page.locator(".fa-count")).to_contain_text("1 changed · 3 new")
        # The changed statement: read with its formula, then against Git.
        page.click(".fa-folder:has-text('blueprint')")
        page.click(".fa-file[data-path='blueprint/a.md']")
        expect(page.locator(".fa-read .katex")).to_have_count(1)
        expect(page.locator(".fa-card")).to_contain_text("Lemma A")
        expect(page).to_have_url("http://" + host + f"/#/{key}/files/blueprint%2Fa.md")
        # Its checks: the Checks view, filtered, and the record as a file.
        page.click(".fa-card button:has-text('Its checks')")
        expect(page.locator(".fa-check")).to_have_count(1)
        expect(page.locator(".fa-check")).to_contain_text("Old seal")
        expect(page).to_have_url("http://" + host + f"/#/{key}/files/%3Achecks")
        page.click(".fa-check")
        expect(page.locator(".fa-crumbs")).to_contain_text("20261201T100000Z-lean.md")
        page.go_back()
        expect(page.locator(".fa-check")).to_have_count(1)
        page.click(".fa-file[data-path='blueprint/a.md']")
        page.click(".fa-modes button:has-text('Changes')")
        expect(page.locator(".cm-deletedChunk")).to_contain_text("Old")
        # Lean as source, with its declarations linked back to the statement.
        page.fill(".fa-tree-head input", "A.lean")
        page.locator(".fa-file").first.click()
        expect(page.locator(".cm-content")).to_contain_text("theorem a")
        page.click(".fa-link:has-text('statement a')")
        expect(page.locator(".fa-crumbs")).to_contain_text("a.md")
        # Back returns to the Lean file; a reload keeps the file.
        page.go_back()
        expect(page.locator(".fa-crumbs")).to_contain_text("A.lean")
        page.reload()
        expect(page.locator(".fa-crumbs")).to_contain_text("A.lean")
        # A binary file is named, not shown; nothing offers to edit.
        page.fill(".fa-tree-head input", "figure")
        page.locator(".fa-file").first.click()
        expect(page.locator(".fa-doc")).to_contain_text("Not a text file")
        assert page.locator("[contenteditable=true]").count() == 0
        # No desktop window here: no "Open in editor", only the path.
        expect(page.locator(".fa-actions button")).to_have_text(["Copy path"])
        # History: one timeline of the commit and the check, newest first.
        page.click("#history")
        expect(page.locator(".history-entry.commit")).to_have_count(1)
        expect(page.locator(".history-entry.commit")).to_contain_text("first")
        expect(page.locator(".history-day").first).to_be_visible()
        page.click(".work-part[data-kind=check]")
        expect(page.locator(".history-entry")).to_have_count(1)
        expect(page.locator(".history-entry")).to_contain_text("Old seal")
        page.click(".history-entry summary")
        page.click(".history-entry button:has-text('Read the record')")
        expect(page.locator(".fa-crumbs")).to_contain_text("20261201T100000Z-lean.md")
        page.click("#history")
        # The filter is kept; a commit lists its files, which open in Files.
        expect(page.locator(".work-part[aria-pressed=true]")).to_contain_text("Checks")
        page.click(".work-part[data-kind=commit]")
        page.click(".history-entry summary")
        page.click(".history-files button:has-text('lean/A.lean')")
        expect(page.locator(".fa-crumbs")).to_contain_text("A.lean")
        page.click("#history")
        page.fill(".history-bar input", "nothing like this")
        expect(page.locator("#library")).to_contain_text("Nothing matches.")
        assert errors == []
        browser.close()


def test_every_server_serves_the_same_page(repo, tmp_path, client_for):
    """One product: the read-only server and `mathfactory open` serve one
    page. Only the line that says what the server is differs."""
    plain = client_for(create_app({"example": repo}, HarnessAdapter("mh")))
    library = local.Library(tmp_path / "data")
    opened = client_for(
        create_app(
            {}, HarnessAdapter("mh"), token="t", host="testserver", library=library
        )
    )
    one, two = plain.get("/").text, opened.get("/").text
    assert "Local · Read only" in one and "data-edition" not in one + two
    assert two == one.replace("Local · Read only", "Local")
    for gone in ('id="agents"', 'id="artifacts"', 'id="reviews"', "reviews.js"):
        assert gone not in one


def test_commits_of_the_project_folder_newest_first(tmp_path):
    """Only commits touching the project folder, paths relative to it, author
    names without addresses, and a limit that says so."""
    outer = tmp_path / "outer"
    project = outer / "maths"
    (project / "blueprint").mkdir(parents=True)
    (outer / "other.txt").write_text("x\n")
    git(outer, "init", "-q")
    git(outer, "add", "-A")
    git(outer, "commit", "-q", "-m", "outside only")
    for i in range(3):
        (project / "blueprint/a.md").write_text(f"Version {i}\n")
        git(outer, "add", "-A")
        git(outer, "commit", "-q", "-m", f"step {i}")
    # A hook in the repository never runs while reading.
    hook = outer / ".git/hooks/post-checkout"
    hook.write_text("#!/bin/sh\ntouch " + str(tmp_path / "ran") + "\n")
    hook.chmod(0o755)
    found = files.commits(project)
    assert found["git"] and not found["truncated"]
    assert [c["subject"] for c in found["commits"]] == ["step 2", "step 1", "step 0"]
    first = found["commits"][0]
    assert first["files"] == ["blueprint/a.md"]
    assert len(first["hash"]) == 40 and first["at"][:4].isdigit()
    assert "@" not in json.dumps(found)
    limited = files.commits(project, limit=2)
    assert limited["truncated"] and len(limited["commits"]) == 2
    assert not (tmp_path / "ran").exists()


def test_a_folder_without_git_has_no_commits(tmp_path):
    (tmp_path / "plain").mkdir()
    assert files.commits(tmp_path / "plain") == {
        "git": False,
        "commits": [],
        "truncated": False,
    }


def test_commits_are_served_only_behind_the_private_link(repo, client_for):
    client = client_for(
        create_app(
            {"example": repo}, HarnessAdapter("mh"), token="t", host="testserver"
        )
    )
    assert client.get("/api/projects/example/commits").status_code == 401
    client.headers.update({"Authorization": "Bearer t"})
    answer = client.get("/api/projects/example/commits").json()
    assert [c["subject"] for c in answer["commits"]] == ["first"]
    assert client.get("/api/projects/unknown/commits").status_code == 404


def test_a_project_without_statements_says_what_to_do(
    repo, tmp_path, client_for, monkeypatch
):
    """A new project: first steps instead of empty lists and a panel of
    zeros, no prompts in HTML comments, and no development command."""
    if not os.getenv("MF_FIREFOX"):
        pytest.skip("Set MF_FIREFOX")
    import copy

    from playwright.sync_api import expect, sync_playwright

    data = json.loads(
        (Path(__file__).parent / "fixtures/erdos-excerpt.json").read_text()
    )
    data.update(
        nodes=[],
        route=[],
        goals=[],
        journal=[],
        problem="The question\n\n<!-- In your own words. -->\n\nIs it true?",
        next=[{"action": "plan", "node": "", "why": "the blueprint has no goal"}],
    )
    monkeypatch.setattr(
        HarnessAdapter,
        "snapshot",
        lambda self, path: {**copy.deepcopy(data), "name": "fresh"},
    )
    (repo / "PROBLEM.md").write_text(data["problem"] + "\n")
    library = local.Library(tmp_path / "data")
    library.add(repo)
    client = client_for(
        create_app(
            dict(library.paths),
            HarnessAdapter("mh"),
            token="test",
            host="127.0.0.1:8772",
            library=library,
        )
    )
    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.getenv("MF_FIREFOX"))
        page = browser.new_page(viewport={"width": 1300, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def serve(route):
            r = route.request
            headers = {
                k: v
                for k, v in r.headers.items()
                if k in {"origin", "authorization", "content-type"}
            }
            res = client.request(r.method, r.url, headers=headers)
            route.fulfill(
                status=res.status_code,
                body=res.content,
                content_type=res.headers["content-type"],
            )

        page.route("**/*", serve)
        page.goto("http://127.0.0.1:8772/#test")
        steps = page.locator("#reader .first-steps")
        expect(steps).to_contain_text("No statements yet")
        expect(page.locator("#list")).to_contain_text("No statements yet.")
        expect(page.locator("body")).not_to_contain_text("<!--")
        page.click("#graph")
        expect(page.locator("#library .first-steps")).to_be_visible()
        expect(page.locator("#library")).not_to_contain_text("0 of 0")
        page.click("#library .first-steps button:has-text('Open PROBLEM.md')")
        expect(page.locator(".fa-crumbs")).to_contain_text("PROBLEM.md")
        expect(page.locator(".fa-doc")).to_contain_text("Is it true?")
        expect(page.locator(".fa-doc")).not_to_contain_text("In your own words")
        page.locator("#work").dispatch_event("click")
        expect(page.locator("#work-items")).to_contain_text("Plan")
        expect(page.locator("#work-items")).not_to_contain_text("Plan ·")
        expect(page.locator("#library")).to_contain_text("mathfactory open --partner")
        assert errors == []
        browser.close()
