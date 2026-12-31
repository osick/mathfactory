"""Recording a review or a publication (ADR 0020, step W5b): previewed, written
as one file into `.mathfactory/records/`, and counted only once its author
commits it with a listed key. Every repository here is synthetic."""

import json
import os
import shutil
import subprocess
import sys

import pytest

from mathfactory import local, records, shared, workbench
from mathfactory.api import create_app
from mathfactory.basics import digest
from mathfactory.graph import collect
from mathfactory.harness import HarnessAdapter
from test_shared import Project, git, snapshot

pytestmark = pytest.mark.skipif(
    not shutil.which("ssh-keygen"), reason="SSH signing needs ssh-keygen"
)
REVIEW = {
    "form": "review",
    "result": "correct",
    "statement": "T",
    "scope": "The proof of T",
    "source": "Letter of 1 December",
    "by": "alice",
    "role": "author",
    "independent": "yes",
}
POSTING = {
    "form": "posting",
    "result": "posted",
    "statement": "T",
    "scope": "A synthetic preprint, v1",
    "source": "https://example.org/1",
    "by": "alice",
    "role": "author",
}
DECISION = {**POSTING, "form": "decision", "result": "accepted"}


@pytest.fixture
def repo(tmp_path):
    return Project(tmp_path)


def full(**more):
    """The synthetic project as the Workbench reads it."""
    data = snapshot(**more)
    for node in data["nodes"]:
        node.update(sections={}, used_by=[], weak=[], source="", on_route=True)
    return {
        **data,
        "problem": "Synthetic",
        "route": ["L", "T"],
        "journal": [],
        "next": [],
        "progress": {"solid": 0, "total": 0},
        "spent": {"usd": 0, "runs": 0, "hours": 0},
        "runs": [],
        "counts": {},
    }


def asked(**fields):
    return records.Request(**fields)


def written(repo, snap=None, **fields):
    snap = snap or full()
    seen = records.draft(asked(**fields), snap, repo.path)
    ask = records.Write(**fields, confirm=True, at=seen.at, id=seen.id)
    return records.write(ask, snap, repo.path)


def stage(repo, name, snap=None):
    view = workbench.view(collect.live("demo", snap or full(), folder=repo.path))
    return next(s for s in view.stages if s.id == name)


def status(path):
    out = git(path, "status", "--porcelain", "--untracked-files=all").decode()
    return [line[3:] for line in out.splitlines()]


@pytest.mark.parametrize(
    ("form", "result", "dimension", "outcome"),
    [
        (form, result, dimension, outcome)
        for form, (dimension, results) in records.FORMS.items()
        for result, outcome in results.items()
    ],
)
def test_every_answer_becomes_its_record(repo, form, result, dimension, outcome):
    base = REVIEW if form == "review" else POSTING
    seen = records.draft(
        asked(**{**base, "form": form, "result": result}), full(), repo.path
    )
    record = json.loads(seen.text)
    assert (record["dimension"], record["outcome"]) == (dimension, outcome)
    assert (dimension, outcome) in records.WORDS
    assert seen.said == records.WORDS[dimension, outcome] + ", for “Synthetic T”."


def test_what_is_written_is_what_was_shown(repo):
    head = git(repo.path, "rev-list", "--count", "HEAD")
    seen = records.draft(asked(**REVIEW), full(), repo.path)
    assert status(repo.path) == [], "a preview writes nothing"
    found = records.write(
        records.Write(**REVIEW, confirm=True, at=seen.at, id=seen.id),
        full(),
        repo.path,
    )
    body = (repo.path / found.file).read_bytes()
    assert body == seen.text.encode() and digest(body) == seen.id
    # One new file, nothing else, and nothing committed.
    assert status(repo.path) == [found.file]
    assert found.file.startswith(shared.RECORDS + "/")
    assert git(repo.path, "rev-list", "--count", "HEAD") == head
    with pytest.raises(records.RecordError, match="written already"):
        records.write(
            records.Write(**REVIEW, confirm=True, at=seen.at, id=seen.id),
            full(),
            repo.path,
        )


def test_a_project_changed_since_the_preview_is_shown_again(repo):
    seen = records.draft(asked(**REVIEW), full(), repo.path)
    ask = records.Write(**REVIEW, confirm=True, at=seen.at, id=seen.id)
    with pytest.raises(records.RecordError, match="changed since the preview"):
        records.write(ask, full(lemma="Another lemma"), repo.path)
    assert status(repo.path) == []


def test_a_review_is_listed_at_once_and_counts_once_signed(repo):
    found = written(repo, **REVIEW)
    s = stage(repo, "reviews")
    assert (s.state, s.count) == ("now", "1 not counting yet")
    (item,) = s.items
    assert item.group == "record waiting" and "not committed yet" in item.note
    assert item.title == "Review: found correct · Synthetic T"
    assert item.record.id == found.id and item.record.committed is False
    repo.commit("alice")
    s = stage(repo, "reviews")
    assert (s.state, s.count) == ("done", "1 reviewed")
    assert [i.group for i in s.items] == ["recorded", "record"]
    assert "it counts" in s.items[1].note
    # The statement changes: the record stays, for an earlier text.
    s = stage(repo, "reviews", full(lemma="Another lemma"))
    assert s.state == "now" and s.items[-1].group == "record past"
    assert "earlier text" in s.items[-1].note


def test_an_unsigned_commit_never_counts(repo):
    written(repo, **REVIEW)
    repo.commit()
    s = stage(repo, "reviews")
    assert s.state == "now" and s.items[0].group == "record waiting"
    assert "not with a signature listed for alice" in s.items[0].note
    assert s.items[0].record.committed is True


def test_a_review_that_is_not_independent_does_not_finish_the_stage(repo):
    written(repo, **{**REVIEW, "independent": "no"})
    repo.commit("alice")
    assert stage(repo, "reviews").state == "now"


def test_a_review_that_found_it_wrong_sends_back_to_the_result(repo):
    written(repo, **{**REVIEW, "result": "wrong"})
    repo.commit("alice")
    assert stage(repo, "reviews").state == "now"
    assert stage(repo, "results").next.text == "Check again: Synthetic T"


@pytest.mark.parametrize("fields", [POSTING, DECISION], ids=["posted", "accepted"])
def test_a_posting_or_an_acceptance_finishes_publication(repo, fields):
    written(repo, **fields)
    assert stage(repo, "publication").state == "now"
    repo.commit("alice")
    s = stage(repo, "publication")
    assert (s.state, s.count) == ("done", "1 published")


def test_a_refusal_is_listed_and_says_nothing_about_the_mathematics(repo):
    first = written(repo, **{**DECISION, "result": "submitted", "source": ""})
    repo.commit("alice")
    s = stage(repo, "publication")
    assert (s.state, s.count) == ("now", "submitted to a journal")
    before = stage(repo, "results")
    written(repo, **{**DECISION, "result": "declined", "updates": first.id})
    repo.commit("alice")
    s = stage(repo, "publication")
    assert (s.state, s.count) == ("now", "declined by a journal")
    assert [i.group for i in s.items] == ["record", "record past"]
    assert stage(repo, "results").next == before.next


def test_an_update_replaces_and_a_withdrawal_takes_back(repo):
    first = written(repo, **REVIEW)
    repo.commit("alice")
    with pytest.raises(records.RecordError, match="Only alice"):
        records.draft(
            asked(**{**REVIEW, "by": "bob", "updates": first.id}), full(), repo.path
        )
    with pytest.raises(records.RecordError, match="keeps the kind"):
        records.draft(asked(**{**POSTING, "updates": first.id}), full(), repo.path)
    written(
        repo,
        **{**REVIEW, "result": "withdrawn", "source": "", "updates": first.id},
    )
    repo.commit("alice")
    s = stage(repo, "reviews")
    assert s.state == "now" and not any(i.group == "recorded" for i in s.items)
    with pytest.raises(records.RecordError, match="updated already"):
        records.draft(asked(**{**REVIEW, "updates": first.id}), full(), repo.path)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"statement": "nowhere"}, "Choose a statement"),
        ({"result": "posted"}, "Choose what happened"),
        ({"result": "withdrawn"}, "Only a record that is there"),
        ({"scope": " "}, "Write what it is about"),
        ({"scope": "two\nlines"}, "is one line"),
        ({"source": ""}, "where this can be checked"),
        ({"source": "mail from a.person@example.org"}, "no e-mail address"),
        ({"by": "alice@example.org"}, "never an e-mail address"),
        ({"by": ""}, "Write your handle"),
        ({"by": "has space"}, "Write your handle"),
        ({"role": ""}, "your role"),
        ({"reviewer": "A. Reviewer"}, "only if they agreed"),
        ({"updates": "0" * 64}, "not in this project"),
    ],
)
def test_refusals(repo, change, message):
    with pytest.raises(records.RecordError, match=message):
        records.draft(asked(**{**REVIEW, **change}), full(), repo.path)
    assert status(repo.path) == []


def test_only_a_review_has_a_reviewer(repo):
    with pytest.raises(records.RecordError, match="Only a review"):
        records.draft(asked(**{**POSTING, "independent": "yes"}), full(), repo.path)


def test_a_reviewer_is_named_with_their_consent(repo):
    seen = records.draft(
        asked(**{**REVIEW, "reviewer": "A. Reviewer", "consent": "group"}),
        full(),
        repo.path,
    )
    record = json.loads(seen.text)
    assert (record["reviewer"], record["consent"]) == ("A. Reviewer", "group")
    # Consent without a name is about nobody.
    seen = records.draft(asked(**{**REVIEW, "consent": "group"}), full(), repo.path)
    assert json.loads(seen.text)["consent"] is None


def test_no_link_leads_a_write_elsewhere(repo, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (repo.path / shared.RECORDS).symlink_to(outside)
    with pytest.raises(records.RecordError, match="not a plain folder"):
        records.draft(asked(**REVIEW), full(), repo.path)
    assert list(outside.iterdir()) == []


def test_a_record_needs_its_own_repository(tmp_path):
    with pytest.raises(records.RecordError, match="own Git repository"):
        records.draft(asked(**REVIEW), full(), tmp_path)


def test_the_handle_never_comes_from_the_address(repo):
    git(repo.path, "config", "user.email", "private@example.org")
    git(repo.path, "config", "user.name", "Someone Else")
    assert records.signers(repo.path) == ["alice"]
    # Not a handle, and one person is listed: that one.
    assert records.handle(repo.path) == "alice"
    repo.signers("alice", "bob")
    repo.commit("alice")
    assert records.handle(repo.path) == ""
    git(repo.path, "config", "user.name", "bob")
    assert records.handle(repo.path) == "bob"
    git(repo.path, "config", "user.name", "private@example.org")
    assert records.handle(repo.path) == ""


def test_the_commands_shown_make_the_record_count(tmp_path):
    """Run as shown, in a project that never signed anything before."""
    repo = Project(tmp_path)
    shutil.rmtree(repo.path / ".git")
    shutil.rmtree(repo.path / shared.FOLDER)
    git(repo.path, "init", "-q")
    git(repo.path, "config", "user.name", "alice")
    git(
        repo.path,
        "config",
        "user.email",
        "1+someone@users.noreply.github.com",
    )
    git(repo.path, "config", "user.signingkey", str(repo.keys["alice"]))
    git(repo.path, "config", "gpg.format", "ssh")
    repo.commit()
    found = written(repo, **REVIEW)
    todo = records.counting(repo.path, found.file, "alice", "Record a review of T")
    assert "does not say yet whose signature counts" in todo["said"]
    for command in todo["commands"]:
        subprocess.run(
            ["bash", "-c", command], cwd=repo.path, check=True, capture_output=True
        )
    assert status(repo.path) == []
    assert stage(repo, "reviews").state == "done"
    # The next record needs no new signer.
    todo = records.counting(repo.path, "x", "alice", "m")
    assert len(todo["commands"]) == 2 and "allowed_signers" not in str(todo)
    assert "bob is not listed" in records.counting(repo.path, "x", "bob", "m")["said"]


def test_the_commands_set_up_signing_where_it_is_missing(repo, monkeypatch):
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
        monkeypatch.setenv(name, os.devnull)
    (repo.path / ".gitignore").write_text(".mathfactory/\n")
    todo = records.counting(repo.path, shared.RECORDS + "/a.json", "alice", "m")
    assert todo["commands"][0] == "git config gpg.format ssh"
    assert todo["commands"][1].startswith("git config user.signingkey ~/.ssh/")
    assert "in .gitignore" in todo["said"]


@pytest.fixture
def served(repo, tmp_path, client_for, monkeypatch):
    """The product over the synthetic project, with a slow stand-in for mh."""
    monkeypatch.setattr(HarnessAdapter, "snapshot", lambda self, path: full())
    script = tmp_path / "mh"
    script.write_text(f"#!{sys.executable}\nimport time\ntime.sleep(30)\n")
    script.chmod(0o755)
    library = local.Library(tmp_path / "data")
    key = library.add(repo.path)
    app = create_app(
        dict(library.paths),
        HarnessAdapter(str(script)),
        token="secret",
        host="testserver",
        library=library,
    )
    return client_for(app), f"/api/projects/{key}"


def test_the_routes_preview_write_and_wait_for_a_command(served, repo):
    client, base = served
    assert client.get(base + "/records").status_code == 401
    client.headers.update({"Authorization": "Bearer secret"})
    assert client.get(base + "/records").json() == {
        "records": [],
        "errors": [],
        "by": "alice",
    }
    seen = client.post(base + "/records/preview", json=REVIEW).json()
    assert status(repo.path) == []
    ask = {**REVIEW, "confirm": True, "at": seen["at"], "id": seen["id"]}
    bad = client.post(base + "/records/preview", json={**REVIEW, "scope": ""})
    assert bad.status_code == 409 and "Write what" in bad.json()["detail"]
    assert client.post(base + "/records", json=REVIEW).status_code == 422
    # One writer at a time: not while a MathHarness command runs.
    run = {"action": "packet", "statement": "T", "confirm": True}
    assert client.post(base + "/actions", json=run).status_code == 202
    busy = client.post(base + "/records", json=ask)
    assert busy.status_code == 409 and "is running" in busy.json()["detail"]
    client.post(base + "/actions/stop")
    for _ in range(200):
        if client.get(base + "/actions").json()["current"]["state"] != "running":
            break
    done = client.post(base + "/records", json=ask)
    assert done.status_code == 201 and done.json()["text"] == seen["text"]
    assert status(repo.path) == [seen["file"]]
    (entry,) = client.get(base + "/records").json()["records"]
    assert entry["words"] == "Review: found correct"
    assert entry["standing"] == "waiting"
    assert entry["counting"]["commands"][-1].startswith(
        "git commit -S -m 'Record a review of T' -- "
    )
    repo.commit("alice")
    (entry,) = client.get(base + "/records").json()["records"]
    assert entry["standing"] == "counts" and entry["counting"] is None


def test_no_records_route_without_the_private_link(tmp_path, repo, client_for):
    client = client_for(create_app({"demo": repo.path}, HarnessAdapter("mh")))
    assert client.get("/api/projects/demo/records").status_code == 404
    assert client.post("/api/projects/demo/records", json=REVIEW).status_code in (
        404,
        405,
    )


@pytest.mark.skipif(not os.environ.get("MF_FIREFOX"), reason="needs MF_FIREFOX")
def test_recording_a_review_in_the_workbench(served, repo):
    """In the page: record, see it wait, commit it signed, see it count."""
    from playwright.sync_api import expect, sync_playwright

    client, _ = served
    host = "http://testserver"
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
        page.goto(host + "/#secret")
        expect(page.locator(".bench-stage")).to_be_visible()
        page.click(".bench-rail [data-stage=reviews]")
        expect(page.locator(".bench-stage-head .bench-act")).to_have_text(
            ["Record a review", "Review packet"]
        )
        page.click(".bench-stage-head .bench-act:has-text('Record a review')")
        dialog = page.locator(".action-dialog")
        # The goal and the listed signer are offered; the verdict is not.
        about = dialog.locator(".action-field:has(> span:text-is('Statement')) select")
        expect(about).to_have_value("T")
        expect(dialog.get_by_label("Your handle")).to_have_value("alice")
        expect(dialog.locator("input:checked")).to_have_count(0)
        go = dialog.locator("button:has-text('Continue')")
        go.click()
        expect(dialog.locator(".action-error")).to_contain_text("The reviewer")
        dialog.get_by_role("radio", name="Found it correct").check()
        dialog.get_by_label("What was reviewed").fill("The proof of T")
        go.click()
        expect(dialog.locator(".action-error")).to_contain_text("Where the report is")
        dialog.get_by_label("Where the report is").fill("Letter of 1 December")
        dialog.get_by_label("Is the reviewer independent").select_option("yes")
        go.click()
        expect(dialog.locator(".bench-rel")).to_contain_text("Letter of 1 December")
        dialog.locator("summary:has-text('The exact file')").click()
        expect(dialog.locator(".action-file")).to_contain_text(shared.RECORDS)
        text = dialog.locator(".action-output").text_content()
        assert json.loads(text)["scope"] == "The proof of T"
        assert status(repo.path) == []
        dialog.locator("button:has-text('Write the record')").click()
        expect(dialog.locator(".action-state")).to_contain_text("Written")
        expect(dialog.locator(".action-output")).to_contain_text("git commit -S")
        dialog.locator(".action-buttons button:has-text('Close')").click()
        # It opens on the new record, which does not count yet.
        detail = page.locator(".bench-detail")
        expect(detail.locator("h3")).to_contain_text("Review: found correct")
        expect(detail).to_contain_text("not committed yet")
        (name,) = status(repo.path)
        assert (repo.path / name).read_text() == text
        detail.locator("button:has-text('Make it count')").click()
        expect(dialog.locator(".action-output")).to_contain_text("git commit -S")
        dialog.locator(".action-buttons button:has-text('Close')").click()
        # History has it before any commit.
        page.click("#history")
        page.click(".work-part[data-kind=record]")
        expect(page.locator(".history-entry")).to_have_count(1)
        expect(page.locator(".history-entry")).to_contain_text("Review: found correct")
        repo.commit("alice")
        page.click("#workbench")
        page.click("#refresh")
        expect(page.locator(".bench-badge")).to_have_text("done")
        expect(page.locator(".bench-row").first).to_contain_text("Synthetic T")
        page.click(".bench-row:has-text('Review: found correct')")
        expect(detail.locator("button:has-text('Make it count')")).to_have_count(0)
        # An update keeps the statement and the author, and fills the rest in.
        detail.locator("button:has-text('Update this record')").click()
        expect(dialog.get_by_role("radio", name="Found it correct")).to_be_checked()
        expect(about).to_have_count(0)
        dialog.get_by_role("radio", name="Withdraw this record").check()
        go.click()
        expect(dialog.locator(".action-said")).to_contain_text("withdrawn")
        dialog.locator("button:has-text('Cancel')").click()
        page.click(".bench-rail [data-stage=publication]")
        expect(page.locator(".bench-stage-head .bench-act")).to_have_text(
            [
                "Record a publication",
                "Record a journal decision",
                "Write the paper skeleton",
            ]
        )
        # The stages cannot be read again after a command: closing its dialog
        # meanwhile never draws the old ones over the error.
        page.click(".bench-stage-head .bench-act:has-text('Record a publication')")
        page.evaluate(
            """() => {
              const read = window.fetch;
              window.fetch = async (path, options) => {
                if (!String(path).endsWith("/workbench")) return read(path, options);
                await new Promise((go) => (window.release = go));
                return new Response("{}", { status: 502 });
              };
              document.getElementById("refresh").click();
            }"""
        )
        expect(page.locator(".bench-hint")).to_have_text("Reading the stages…")
        dialog.locator("button:has-text('Cancel')").click()
        expect(page.locator(".bench-view")).to_have_count(0)
        page.evaluate("window.release()")
        expect(page.locator(".bench-hint")).to_contain_text(
            "The Workbench is unavailable"
        )
        assert errors == []
        browser.close()
