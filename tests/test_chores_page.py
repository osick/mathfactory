"""Without a terminal, as the person sees it (ADR 0024): a new project, a
commit, a LaTeX text read by MathHarness, the goal, notes copied for the
Partner. The real MathHarness and Git in the running program; no model.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

import bench
from test_commits import run
from test_projects import BLUEPRINT

BROWSER = os.getenv("MF_FIREFOX") or os.getenv("MF_CHROMIUM")
ROOT = Path(__file__).parents[1]


@pytest.fixture
def running(tmp_path):
    """`mathfactory open --partner` outside a project, with no name in Git."""
    home = tmp_path / "home"
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "MF_"))}
    env |= {
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "MF_DATA": str(tmp_path / "data"),
        "MF_MH": str(bench.MH),
        "PYTHONPATH": str(ROOT / "src"),
    }
    server = subprocess.Popen(
        [sys.executable, "-m", "mathfactory", "open", "--no-browser", "--partner"],
        cwd=home,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    link = next(line.strip() for line in server.stdout if line.startswith("http"))
    yield link, tmp_path
    server.terminate()
    server.wait(15)


@pytest.mark.skipif(not BROWSER, reason="Set MF_FIREFOX for the interactive UI test")
@pytest.mark.skipif(not bench.MH, reason="MathHarness is not installed (MF_MH)")
def test_from_a_new_project_to_a_commit(running):
    from playwright.sync_api import expect, sync_playwright

    link, tmp = running
    pictures = os.getenv("MF_PICTURES")
    (tmp / "paper.tex").write_text(BLUEPRINT)
    (tmp / "notes.md").write_text("The square grows by an odd number.\n")
    project = tmp / "math/sums-of-odd-numbers"

    with sync_playwright() as pw:
        kind = pw.firefox if os.getenv("MF_FIREFOX") else pw.chromium
        browser = kind.launch(executable_path=BROWSER)
        page = browser.new_page(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=2 if pictures else 1,
        )
        page.set_default_timeout(15000)
        expect.set_options(timeout=15000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def take(name):
            if pictures:
                page.screenshot(path=f"{pictures}/{name}.png")

        dialog = page.locator("dialog[open]")

        def press(name, inside=None):
            (inside or dialog).get_by_role("button", name=name, exact=True).click()

        # A new project. Git does not know the person, so the form asks.
        page.goto(link)
        press("New project…", page)
        dialog.get_by_label("Title").fill("Sums of odd numbers")
        expect(dialog.get_by_label("Folder")).to_have_value("sums-of-odd-numbers")
        dialog.get_by_label("In", exact=True).fill(str(tmp / "math"))
        dialog.get_by_label("The question").fill("What is $1 + 3 + \\dots + (2n-1)$?")
        dialog.get_by_label("What would count").fill("A formula with a proof.")
        press("Continue")
        expect(dialog.get_by_role("alert")).not_to_be_empty()
        dialog.get_by_label("Name").fill("A Stand-in")
        dialog.get_by_label("E-mail").fill("stand-in@example.org")
        take("new-project")
        press("Continue")
        expect(dialog).to_contain_text("mh init")
        expect(dialog).to_contain_text("in the name of A Stand-in")
        assert not project.exists()
        take("new-project-command")
        press("Make the project")
        expect(page.locator(".bench-step")).to_have_count(7)
        expect(page.locator("#projects")).to_have_value("sums-of-odd-numbers")
        assert run(project, "log", "--format=%s|%an") == "Start|A Stand-in\n"

        # A LaTeX text: MathHarness reads it, the person names the goal.
        page.click('[data-stage="goal"]')
        press("Bring in earlier work", page)
        dialog.get_by_label("File").fill(str(tmp / "paper.tex"))
        press("Continue")
        expect(dialog).to_contain_text("mh import-blueprint")
        assert run(project, "status", "--porcelain") == ""
        take("bring-in")
        press("Bring it in")
        expect(dialog).to_contain_text("Brought in")
        expect(dialog).to_contain_text("only claimed")
        dialog.get_by_role("combobox").select_option(label="Squares · squares")
        take("bring-in-goal")
        press("Make it the goal")
        expect(dialog).to_have_count(0)
        assert 'goal = ["squares"]' in (project / "mh.toml").read_text()

        # History names what is not committed. One file stays out.
        page.click("#history")
        waiting = page.get_by_label("Not committed yet")
        expect(waiting).to_contain_text("files")
        take("not-committed")
        press("Commit…", waiting)
        expect(dialog).to_contain_text(
            "In the name of A Stand-in <stand-in@example.org>, not signed."
        )
        dialog.locator("summary").first.click()
        expect(dialog.locator(".put-in").first).to_be_visible()
        press("Commit")
        expect(dialog.get_by_role("alert")).to_contain_text("sentence")
        dialog.get_by_label("Your sentence").fill("Bring in the paper")
        dialog.locator(".chore-file", has_text="paper.tex").get_by_role(
            "checkbox"
        ).uncheck()
        take("commit")
        press("Commit")
        expect(dialog).to_contain_text("Committed")
        dialog.locator(".action-close").click()
        expect(page.locator("#library")).to_contain_text("Bring in the paper")
        expect(waiting).to_contain_text("1 file")
        assert "paper.tex" in run(project, "status", "--porcelain", "-uall")

        # Notes are copied as a source and committed; the order for the
        # Partner is written into its box and not sent.
        page.click("#workbench")
        page.click('[data-stage="goal"]')
        press("Bring in earlier work", page)
        dialog.get_by_label("File").fill(str(tmp / "notes.md"))
        press("Continue")
        expect(dialog).to_contain_text("comes in as a source")
        press("Bring it in")
        press("Commit…")
        expect(dialog.get_by_label("Your sentence")).to_have_value("Add refs/notes.md")
        press("Commit")
        press("Write the order for the Partner")
        assert page.input_value("#question").startswith("Read refs/notes.md.")
        expect(page.locator("#mode-work")).to_have_attribute("aria-pressed", "true")
        take("order")
        assert (tmp / "notes.md").read_text() == (project / "refs/notes.md").read_text()

        # On a phone's width nothing of it is cut off.
        page.set_viewport_size({"width": 390, "height": 820})
        page.evaluate("choresUI.newProject()")
        expect(dialog.get_by_label("Title")).to_be_visible()
        assert page.evaluate(
            "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
        )
        browser.close()
        assert errors == []
