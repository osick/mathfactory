"""The first page (ADR 0027) in a real browser. The computer's report and the
window's part are stand-ins: what is missing here depends on the computer. The
window itself is tested in test_desktop.py, the lines in desktop/test/."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

BROWSER = os.getenv("MF_FIREFOX") or os.getenv("MF_CHROMIUM")
ROOT = Path(__file__).parents[1]
pytestmark = pytest.mark.skipif(
    not BROWSER, reason="Set MF_FIREFOX for the interactive UI test"
)
WINDOW = """
window.asked = [];
let refused = true;
window.mathfactoryDesktop = {
  terminal: async () => null,
  sandboxPlan: async () => window.ready ? null : {
    packages: ["bubblewrap"], exception: true, button: BUTTON,
    lines: "set -e\\napt-get install -y bubblewrap" },
  setUpSandbox: async () => {
    window.asked.push("set up");
    if (refused) { refused = false; return { done: false, said: "Nothing was changed." }; }
    window.ready = true;
    return { done: true, said: "" };
  },
};
"""


def check(group, name, state, hint=""):
    return {
        "group": group,
        "name": name,
        "state": state,
        "detail": "",
        "hint": hint,
    }


@pytest.fixture
def link(tmp_path):
    mh = tmp_path / "mh"
    mh.write_text('#!/bin/sh\necho "mathharness 1.2.3"\n')
    mh.chmod(0o755)
    server = subprocess.Popen(
        [sys.executable, "-m", "mathfactory", "open", "--no-browser", "--mh", str(mh)],
        env={
            **os.environ,
            "MF_DATA": str(tmp_path / "data"),
            "PYTHONPATH": str(ROOT / "src"),
        },
        cwd=tmp_path,
        stdout=subprocess.PIPE,
        text=True,
    )
    yield next(line.strip() for line in server.stdout if line.startswith("http"))
    server.terminate()
    server.wait(15)


@pytest.fixture
def opened(link):
    """A page on the program, with these checks as the doctor's report."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        kind = pw.firefox if os.getenv("MF_FIREFOX") else pw.chromium
        browser = kind.launch(executable_path=BROWSER)
        errors = []

        def go(checks, window=None):
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.on("pageerror", lambda e: errors.append(str(e)))
            if window:
                page.add_init_script(window)
            page.route(
                "**/api/doctor*",
                lambda route: route.fulfill(
                    content_type="application/json",
                    body=json.dumps({"checks": checks(route), "summary": []}),
                ),
            )
            page.goto(link)
            return page

        yield go
        assert errors == []
        browser.close()


def test_the_sandbox_is_set_up_after_its_lines_were_shown(opened):
    from playwright.sync_api import expect

    def checks(route):
        # Looked for again after something changed.
        up = "fresh=true" in route.request.url
        return [
            check("Required", "Git", "ok"),
            check("Optional", "Sandbox for the Partner", "ok" if up else "warning"),
        ]

    page = opened(checks, WINDOW.replace("BUTTON", "true"))
    panel = page.locator(".setup")
    expect(panel).to_contain_text("Ready to work")
    expect(panel).to_contain_text("asks before each program")
    panel.get_by_role("button", name="Set up the sandbox…").click()
    asked = page.locator("dialog[open]")
    expect(asked).to_contain_text("bubblewrap from your system's own packages")
    expect(asked).to_contain_text("Ubuntu's rules")
    asked.get_by_text("The exact lines").click()
    expect(asked.locator("pre")).to_be_visible()
    expect(asked.locator("pre")).to_contain_text("apt-get install -y bubblewrap")
    # Going on without it runs nothing.
    asked.get_by_role("button", name="Go on without it").click()
    expect(asked).to_have_count(0)
    assert page.evaluate("window.asked") == []
    panel.get_by_role("button", name="Set up the sandbox…").click()
    # A password not given: said, and it can be tried again.
    asked.get_by_role("button", name="Set it up").click()
    expect(asked.get_by_role("alert")).to_have_text("Nothing was changed.")
    asked.get_by_role("button", name="Set it up").click()
    expect(asked).to_have_count(0)
    expect(panel).to_contain_text("Everything is there.")
    assert page.evaluate("window.asked") == ["set up", "set up"]


def test_what_is_needed_is_said_and_a_browser_shows_how(opened):
    from playwright.sync_api import expect

    page = opened(
        lambda route: [
            check("Required", "Git", "missing", "Install Git"),
            check("Optional", "Sandbox for the Partner", "warning", "socat"),
            check("Lean", "elan", "missing"),
        ]
    )
    panel = page.locator(".setup")
    expect(panel).to_contain_text("Something is missing")
    expect(panel.locator(".setup-needed")).to_have_text("Gitneeded")
    expect(panel.get_by_role("link", name="How to set it up")).to_be_visible()
    expect(panel.get_by_role("button", name="Set up the sandbox…")).to_have_count(0)
    # Read once: it does not come back, and Settings has the same list.
    panel.get_by_role("button", name="Go on").click()
    expect(panel).to_have_count(0)
    page.click("#settings")
    expect(page.locator(".doctor .setup-rows")).to_contain_text("Lean")
    page.reload()
    expect(page.locator(".recent, .doctor .setup-rows").first).to_be_visible()
    page.click("#dashboard")
    expect(page.locator(".recent")).to_be_visible()
    page.wait_for_timeout(500)
    expect(panel).to_have_count(0)


def test_nothing_missing_shows_nothing(opened):
    from playwright.sync_api import expect

    page = opened(lambda route: [check("Required", "Git", "ok")])
    expect(page.locator(".recent")).to_be_visible()
    page.wait_for_timeout(500)
    expect(page.locator(".setup")).to_have_count(0)


def test_a_git_too_old_for_keep_is_named_as_optional(opened):
    from playwright.sync_api import expect

    hint = "Keep cannot join your changes. Install Git 2.38 or later."
    page = opened(
        lambda route: [
            check("Required", "Git", "ok"),
            check("Optional", "Git 2.38, for Keep", "warning", hint),
        ]
    )
    rows = page.locator(".setup .setup-rows")
    expect(rows).to_contain_text("A newer Git")
    expect(rows.locator("dt", has_text="A newer Git")).to_contain_text("optional")
    expect(rows).to_contain_text(hint)
    expect(page.locator(".setup h2")).to_have_text("Ready to work")


def test_a_git_new_enough_for_keep_is_not_named(opened):
    from playwright.sync_api import expect

    page = opened(
        lambda route: [
            check("Required", "Git", "ok"),
            check("Optional", "Git 2.38, for Keep", "ok"),
        ]
    )
    expect(page.locator(".recent")).to_be_visible()
    page.wait_for_timeout(500)
    expect(page.locator(".setup")).to_have_count(0)
