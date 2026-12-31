"""A new project and earlier work brought into it (ADR 0024), with MathHarness
itself. A refusal leaves nothing behind and replaces no file."""

import hashlib
import os
import shutil
import tomllib

import pytest

import bench
from mathfactory import commits, local, projects
from mathfactory.api import create_app
from mathfactory.commits import Refused
from mathfactory.harness import HarnessAdapter
from test_commits import fake_mh, git_home, run  # noqa: F401 - git_home is a fixture

pytestmark = [
    pytest.mark.skipif(os.name != "posix", reason="the stand-in is a script"),
    pytest.mark.skipif(not bench.MH, reason="MathHarness is not installed (MF_MH)"),
    pytest.mark.usefixtures("git_home"),
]

BLUEPRINT = r"""
\begin{definition}[Odd sum]\label{def:s} $S_n = 1 + 3 + \dots + (2n-1)$. \end{definition}
\begin{lemma}[Step]\label{lem:step}\uses{def:s} $S_{n+1}=S_n+2n+1$. \end{lemma}
\begin{proof} Clear. \end{proof}
\begin{theorem}[Squares]\label{thm:squares} $S_n=n^2$. \end{theorem}
\begin{proof}\uses{lem:step} Induction.\end{proof}
"""


def asked(tmp_path, **more):
    fields = {"title": "Sums of odd numbers", "folder": "odd-numbers"}
    fields["parent"] = str(tmp_path / "math")
    return projects.Plan(**{**fields, **more})


@pytest.fixture
def odd(tmp_path):
    return projects.create(asked(tmp_path), bench.MH)


def test_a_new_project_with_its_question_and_first_commit(tmp_path):
    words = asked(
        tmp_path,
        question=r"What is $1 + 3 + \dots + (2n-1)$?" + "\nFor every $n$.",
        answer="A closed formula with a proof.",
    )
    shown = projects.preview(words)
    assert shown["path"] == str(tmp_path / "math/odd-numbers")
    assert shown["command"].startswith("mh init ")
    assert not (tmp_path / "math").exists()
    made = projects.create(words, bench.MH)
    problem = (made / "PROBLEM.md").read_text()
    assert problem.startswith("# Sums of odd numbers\n")
    assert "## The question\n\nWhat is $1 + 3 + \\dots + (2n-1)$?\nFor every" in problem
    assert "## What would count as an answer\n\nA closed formula" in problem
    # The other hints of the template stay.
    assert "<!-- What you do not want pursued. -->" in problem
    assert run(made, "log", "--format=%s|%an") == "Start|someone\n"
    assert run(made, "status", "--porcelain") == ""
    assert [p.name for p in made.parent.iterdir()] == ["odd-numbers"]
    # The question is there, and accepting it is still the person's.
    snapshot = HarnessAdapter(bench.MH).snapshot(made)
    assert (
        snapshot["problem_frozen"] is False and "closed formula" in snapshot["problem"]
    )


def test_where_a_new_project_is_refused(tmp_path):
    math = tmp_path / "math"
    (math / "there").mkdir(parents=True)
    (math / "file").write_text("x")
    repository = tmp_path / "repository"
    repository.mkdir()
    run(repository, "init", "-q")
    for more, said in (
        ({"title": "  "}, "a title"),
        ({"folder": "there"}, "exists already"),
        ({"folder": "a/b"}, "plain name"),
        ({"folder": ".."}, "plain name"),
        ({"folder": "-x"}, "plain name"),
        ({"folder": ""}, "plain name"),
        ({"parent": "math"}, "whole path"),
        ({"parent": str(math / "file")}, "not a folder"),
        ({"parent": str(repository / "deep/er")}, "is a Git repository"),
    ):
        for call in (projects.preview, lambda a: projects.create(a, bench.MH)):
            with pytest.raises(Refused, match=said):
                call(asked(tmp_path, **more))
    assert sorted(p.name for p in math.iterdir()) == ["file", "there"]
    assert not (repository / "deep").exists()


def test_a_failure_leaves_nothing_behind(tmp_path, git_home):  # noqa: F811
    math = tmp_path / "math"
    broken = fake_mh(tmp_path / "bin", 1, "echo no")
    with pytest.raises(Refused, match="could not make the project"):
        projects.create(asked(tmp_path), broken)
    # The first commit cannot be signed.
    with git_home.open("a") as config:
        config.write("[commit]\n\tgpgsign = true\n[gpg]\n\tprogram = /bin/false\n")
    with pytest.raises(Refused, match="could not sign"):
        projects.create(asked(tmp_path), bench.MH)
    assert list(math.iterdir()) == []


def test_a_question_without_its_heading_is_not_lost(tmp_path):
    page = tmp_path / "PROBLEM.md"
    page.write_text("# Another template\n")
    with pytest.raises(Refused, match="looks different"):
        projects._write_problem(tmp_path, "What is it?", "")
    assert page.read_text() == "# Another template\n"


def test_a_name_for_git_in_the_new_project(tmp_path, git_home):  # noqa: F811
    git_home.write_text("")
    assert projects.preview(asked(tmp_path))["name"] == ""
    with pytest.raises(Refused, match="does not know your name"):
        projects.create(asked(tmp_path), bench.MH)
    named = commits.Name(name="A", email="a@example.invalid")
    made = projects.create(asked(tmp_path, name=named), bench.MH)
    assert run(made, "log", "--format=%an <%ae>") == "A <a@example.invalid>\n"
    assert git_home.read_text() == ""


def look(folder, path):
    return projects.look(folder, projects.Source(path=str(path)), bench.MH)


def bring(folder, path, seen=None):
    seen = seen or hashlib.sha256(path.read_bytes()).hexdigest()
    return projects.bring(
        folder, projects.Bring(path=str(path), seen=seen, confirm=True), bench.MH
    )


def test_latex_with_statements_comes_in(tmp_path, odd):
    source = tmp_path / "paper.tex"
    source.write_text(BLUEPRINT)
    shown = look(odd, source)
    assert shown["reads"] and "thm:squares" in shown["said"]
    assert shown["copy"] == "refs/paper.tex" and not shown["there"]
    assert run(odd, "status", "--porcelain") == ""
    bring(odd, source)
    assert (odd / "refs/paper.tex").read_text() == BLUEPRINT == source.read_text()
    snapshot = HarnessAdapter(bench.MH).snapshot(odd)
    status = {n["id"]: n["status"] for n in snapshot["nodes"]}
    assert set(status) == {"s", "step", "squares"}
    assert status["squares"] == "claimed"
    # The goal is one line of mh.toml, and the rest of the file stays.
    before = (odd / "mh.toml").read_text()
    projects.name_goal(odd, "squares", snapshot)
    after = (odd / "mh.toml").read_text()
    assert tomllib.loads(after)["goal"] == ["squares"]
    changed = [
        pair
        for pair in zip(before.split("\n"), after.split("\n"), strict=True)
        if pair[0] != pair[1]
    ]
    assert len(changed) == 1
    snapshot = HarnessAdapter(bench.MH).snapshot(odd)
    with pytest.raises(Refused, match="has a goal already"):
        projects.name_goal(odd, "step", snapshot)
    with pytest.raises(Refused, match="no statement"):
        projects.name_goal(odd, "nowhere", snapshot)


def test_another_text_is_only_copied(tmp_path, odd):
    source = tmp_path / "own.tex"
    source.write_text("\\newtheorem{thm}{Theorem}\\begin{thm}\\label{a} x\\end{thm}")
    shown = look(odd, source)
    assert not shown["reads"] and shown["said"] and not shown["command"]
    notes = tmp_path / "notes.md"
    notes.write_text("# Notes\n")
    for file in (source, notes):
        bring(odd, file)
        assert (odd / "refs" / file.name).read_bytes() == file.read_bytes()
    assert [p.name for p in (odd / "blueprint").iterdir()] == [".gitkeep"]


def test_no_file_is_ever_replaced(tmp_path, odd):
    mine = odd / "refs/notes.md"
    mine.write_text("mine\n")
    (odd / "blueprint/step.md").write_text("---\nkind: lemma\ntitle: Mine\n---\nx\n")
    notes = tmp_path / "notes.md"
    notes.write_text("other\n")
    assert bring(odd, notes)["copy"] == "refs/notes-2.md"
    # The same text again is there already.
    assert look(odd, notes)["there"] is True
    assert bring(odd, notes)["copy"] == "refs/notes-2.md"
    source = tmp_path / "paper.tex"
    source.write_text(BLUEPRINT)
    bring(odd, source)
    assert mine.read_text() == "mine\n"
    assert "title: Mine" in (odd / "blueprint/step.md").read_text()


def test_what_cannot_be_brought_in(tmp_path, odd):
    notes = tmp_path / "notes.md"
    notes.write_text("one\n")
    seen = look(odd, notes)["seen"]
    notes.write_text("two\n")
    with pytest.raises(Refused, match="changed since it was shown"):
        bring(odd, notes, seen)
    for path in ("notes.md", str(tmp_path / "nowhere.md"), str(tmp_path)):
        with pytest.raises(Refused):
            look(odd, path)
    huge = tmp_path / "huge.pdf"
    with huge.open("wb") as out:
        out.truncate(projects.LARGE + 1)
    with pytest.raises(Refused, match="larger than"):
        look(odd, huge)
    # A refs/ that leads out of the project is not written to.
    outside = tmp_path / "outside"
    shutil.move(odd / "refs", outside)
    (odd / "refs").symlink_to(outside)
    with pytest.raises(Refused, match="leads out"):
        bring(odd, notes)
    assert [p.name for p in outside.iterdir()] == [".gitkeep"]


def test_from_nothing_to_a_project_with_statements(tmp_path, client_for):
    library = local.Library(tmp_path / "data")
    app = create_app(
        {},
        HarnessAdapter(bench.MH),
        token="made-up",
        host="testserver",
        library=library,
    )
    c = client_for(app)
    body = asked(tmp_path).model_dump(exclude={"name"})
    assert c.get("/api/new").status_code == 401
    c.headers.update({"Authorization": "Bearer made-up"})
    assert c.get("/api/new").json()["name"].startswith("someone <")
    assert c.post("/api/new/preview", json=body).status_code == 200
    assert c.post("/api/new", json=body).status_code == 422
    made = c.post("/api/new", json={**body, "confirm": True})
    assert made.status_code == 200, made.text
    base = "/api/projects/" + made.json()["id"]
    assert c.post("/api/new", json={**body, "confirm": True}).status_code == 409
    source = tmp_path / "paper.tex"
    source.write_text(BLUEPRINT)
    shown = c.post(base + "/bring/preview", json={"path": str(source)}).json()
    want = {"path": str(source), "seen": shown["seen"], "confirm": True}
    assert c.post(base + "/bring", json=want).status_code == 200
    goal = {"statement": "squares", "confirm": True}
    assert c.post(base + "/goal", json=goal).status_code == 200
    assert c.get(base + "/snapshot").json()["progress"]["total"] == 3
    # The place of the last project is offered for the next one.
    assert c.get("/api/new").json()["parent"] == str(tmp_path / "math")
