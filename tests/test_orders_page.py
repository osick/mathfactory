"""The Partner that works, as the person sees it: a model chosen in Settings,
work allowed in the project, an order, a question, the proposal, Keep and
Discard. The real pi and MathHarness in the running program; the model is a
script on this computer (tests/bench.py).
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

import bench

BROWSER = os.getenv("MF_FIREFOX") or os.getenv("MF_CHROMIUM")
# With the sandbox where there is one: the tests of the other way run anywhere.
WITH = [not bench.no_fence()]
ROOT = Path(__file__).parents[1]
MAIN = """---
kind: theorem
title: The sum of the first odd numbers
---
For every positive integer $n$ we have $1 + 3 + \\dots + (2n-1) = n^2$.
"""
TEN = """---
kind: computation
title: The first ten odd numbers
check: python3 -c 'assert sum(range(1, 20, 2)) == 100'
bounds: n = 10
---
For $n = 10$ the sum is $100$.
"""


def git(path, *args):
    done = subprocess.run(
        ["git", "-C", str(path), *args], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


@pytest.fixture
def fence(request):
    """Whether the program has the sandbox; off unless a test asks for it."""
    return getattr(request, "param", False)


@pytest.fixture
def running(tmp_path, fence):
    """`mathfactory open --partner` on the practice project."""
    scripted = bench.ScriptedModel(
        {
            # First: a packet has the other words in it as well.
            "review packet": [
                ["bash", {"command": "python3 -c 'print(sum(range(1, 20, 2)))'"}],
                bench.REPORT,
            ],
            "small cases": [
                [
                    "write",
                    {"path": "code/odd.py", "content": "print(sum(range(1, 20, 2)))\n"},
                ],
                ["bash", {"command": "python3 code/odd.py"}],
                ["write", {"path": "blueprint/step.md", "content": bench.STEP}],
                "For $n = 10$ the sum is $100$. I wrote the step as a lemma.",
            ],
            "machine check": [
                ["write", {"path": "blueprint/ten.md", "content": TEN}],
                ["bash", {"command": "mh verify ten --everything"}],
                "The computation passed for $n = 10$.",
            ],
            "sign": [
                ["bash", {"command": "mh sign main --yes"}],
                ["write", {"path": "notes/try.md", "content": "Not signed.\n"}],
                "I could not sign: that is yours.",
            ],
            "why is": [
                "Because $n^2 - (n-1)^2 = 2n - 1$: each odd number is one step."
            ],
        }
    )
    env = bench.home(tmp_path / "home", scripted.port, fence=fence)
    env["PATH"] = f"{Path(bench.PI).parent}:{env['PATH']}"
    project = bench.practice(tmp_path, env)
    (project / "blueprint/main.md").write_text(MAIN)
    for command in (("add", "-A"), ("commit", "-qm", "The goal")):
        subprocess.run(["git", "-C", str(project), *command], env=env, check=True)
    env |= {
        "MF_DATA": str(tmp_path / "data"),
        "MF_MH": str(bench.MH),
        "PYTHONPATH": str(ROOT / "src"),
    }
    server = subprocess.Popen(
        [sys.executable, "-m", "mathfactory", "open", "--no-browser", "--partner"]
        + [str(project)],
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    link = next(line.strip() for line in server.stdout if line.startswith("http"))
    yield link, project
    server.terminate()
    server.wait(15)
    scripted.close()


@pytest.mark.skipif(not BROWSER, reason="Set MF_FIREFOX for the interactive UI test")
@pytest.mark.skipif(bool(bench.WHY_NOT), reason=bench.WHY_NOT or "installed")
def test_an_order_from_settings_to_keep(running):
    from playwright.sync_api import expect, sync_playwright

    link, project = running
    first = git(project, "rev-parse", "HEAD")
    pictures = os.getenv("MF_PICTURES")

    with sync_playwright() as pw:
        kind = pw.firefox if os.getenv("MF_FIREFOX") else pw.chromium
        browser = kind.launch(executable_path=BROWSER)
        page = browser.new_page(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=2 if pictures else 1,
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console",
            lambda m: (
                errors.append(f"{m.text} {m.location['url']}")
                if m.type == "error"
                # Chromium asks for a picture of the address; there is none.
                and not m.location["url"].endswith("/favicon.ico")
                else None
            ),
        )

        def take(name):
            if pictures:
                page.screenshot(path=f"{pictures}/{name}.png")

        page.goto(link)
        # Without a choice the Partner says so, and leads to Settings.
        page.get_by_role("button", name="Partner", exact=True).last.click()
        page.click("#mode-work")
        expect(page.locator("#work-first")).to_contain_text("No model is chosen")
        page.locator("#work-first").get_by_role("button", name="Open Settings").click()
        model = page.get_by_role("group", name="Model", exact=True).locator("select")
        expect(model).to_have_value("")
        page.get_by_role("button", name="Show the models").click()
        expect(page.locator("#library")).to_contain_text("No model was asked anything")
        # Nothing is chosen by itself.
        expect(model).to_have_value("")
        model.select_option('["scripted","scripted-1"]')
        take("settings-pi")
        page.get_by_role("button", name="Save", exact=True).click()
        expect(page.locator(".settings-status")).to_contain_text("Saved")

        page.evaluate("location.hash = '#/odd/workbench/results/main'")
        page.get_by_role("button", name="Partner", exact=True).last.click()
        if not page.locator("#chat").is_visible():
            page.get_by_role("button", name="Partner", exact=True).last.click()
        page.click("#mode-work")
        expect(page.locator("#work-first")).to_contain_text("There is no sandbox")
        expect(page.locator("#question")).to_be_hidden()
        take("partner-allow")
        page.get_by_role("button", name="Allow it in this project").click()
        expect(page.locator("#delivery-text")).to_contain_text("scripted/scripted-1")

        page.fill("#question", "Test the small cases and write down the step.")
        page.click("#send")
        card = page.get_by_label("A question from the Partner")
        expect(card).to_contain_text("python3 code/odd.py", timeout=30000)
        take("partner-question")
        card.get_by_role("button", name="Yes, once").click()
        proposal = page.get_by_label("What would change in your project")
        expect(proposal).to_contain_text("From one square to the next", timeout=30000)
        expect(proposal).to_contain_text("MathHarness: claimed")
        proposal.locator("summary").first.click()
        expect(proposal.locator(".put-in").first).to_be_visible()
        take("partner-proposal")
        assert git(project, "rev-parse", "HEAD") == first
        assert git(project, "status", "--porcelain") == ""

        proposal.get_by_role("button", name="Keep").click()
        expect(page.locator("#messages")).to_contain_text("Kept as commit")
        assert git(project, "rev-parse", "HEAD^") == first
        assert (project / "blueprint/step.md").read_text() == bench.STEP
        # The page read the project again: the lemma is a statement now.
        page.wait_for_function("nodes.has('step')")
        expect(page.locator("#messages")).to_contain_text("Kept as commit")
        take("partner-kept")

        page.fill("#question", "Please sign the goal for me.")
        page.click("#send")
        expect(proposal).to_contain_text("notes/try.md", timeout=30000)
        page.locator("#messages summary", has_text="What it did").last.click()
        expect(page.locator("#messages .order-steps .refused")).to_contain_text(
            "mh sign main"
        )
        kept = git(project, "rev-parse", "HEAD")
        page.once("dialog", lambda d: d.accept())
        proposal.get_by_role("button", name="Discard").click()
        expect(page.locator("#messages")).to_contain_text("Discarded.")
        assert git(project, "rev-parse", "HEAD") == kept
        assert not (project / "notes/try.md").exists()

        page.click("#work-off")
        expect(page.locator("#work-first")).to_be_visible()
        # On a phone's width nothing of it is cut off.
        page.set_viewport_size({"width": 390, "height": 820})
        assert page.evaluate(
            "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
        )
        browser.close()
        assert errors == []


@pytest.mark.skipif(not BROWSER, reason="Set MF_FIREFOX for the interactive UI test")
@pytest.mark.skipif(bool(bench.WHY_NOT), reason=bench.WHY_NOT or "installed")
@pytest.mark.parametrize("fence", WITH, indirect=True)
def test_sign_in_a_question_and_a_review(running, tmp_path, fence):
    """One pi for everything (ADR 0025): a key is saved, a question answered
    from the text shown, and a statement reviewed. No provider is asked."""
    from playwright.sync_api import expect, sync_playwright

    link, project = running
    pictures = os.getenv("MF_PICTURES")
    secret = "not-a-real-key-52ab"
    # Only a statement with a proof can be reviewed.
    (project / "blueprint/step.md").write_text(bench.STEP)
    (project / "blueprint/main.md").write_text(bench.MAIN)

    with sync_playwright() as pw:
        kind = pw.firefox if os.getenv("MF_FIREFOX") else pw.chromium
        browser = kind.launch(executable_path=BROWSER)
        page = browser.new_page(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=2 if pictures else 1,
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def take(name):
            if pictures:
                page.screenshot(path=f"{pictures}/{name}.png")

        page.goto(link)
        expect(page.locator(".bench-step")).to_have_count(7)
        page.click("#settings")
        # pi's own sign-in, as a form.
        signing = page.get_by_role("group", name="Sign-ins")
        signing.get_by_role("button", name="Sign in to a provider").click()
        providers = signing.get_by_label("Provider")
        expect(providers).to_have_value("", timeout=30000)
        providers.select_option("anthropic")
        # No sign-in with a Claude plan is offered (ADR 0025).
        expect(signing.get_by_role("button")).to_have_text(["With an API key"])
        providers.select_option("deepseek")
        signing.get_by_role("button", name="With an API key").click()
        key = signing.locator("input[type=password]")
        expect(key).to_be_visible(timeout=30000)
        take("settings-signin")
        key.fill(secret)
        signing.get_by_role("button", name="Continue").click()
        expect(signing).to_contain_text("Signed in to deepseek", timeout=30000)
        assert secret not in page.content()
        # The models of the new sign-in are there, and still none is chosen.
        model = page.get_by_role("group", name="Model", exact=True)
        expect(model.locator("optgroup[label=deepseek]")).to_have_count(1)
        expect(model.locator("select")).to_have_value("")
        model.locator("select").select_option('["scripted","scripted-1"]')
        page.get_by_role("button", name="Save", exact=True).click()
        expect(page.locator(".settings-status")).to_contain_text("Saved")
        take("settings-model")

        page.evaluate("location.hash = '#/odd/workbench/results/main'")
        page.get_by_role("button", name="Partner", exact=True).last.click()
        page.fill("#question", "Why is it a square?")
        page.click("#parts")
        page.click("#exact summary")
        shown = page.locator("#exact-body")
        expect(shown).to_contain_text("Why is it a square?")
        expect(shown).to_contain_text("pi adds the name of the model")
        expect(page.locator("#delivery")).to_contain_text("scripted/scripted-1")
        take("partner-exact")
        page.click("#send")
        expect(page.locator("#messages .katex").first).to_be_visible(timeout=30000)
        expect(page.locator("#messages")).to_contain_text("scripted/scripted-1")
        take("partner-answer")
        page.click("#toggle")

        page.click(".bench-actions .bench-act:has-text('Ask an agent')")
        dialog = page.locator(".action-dialog")
        choice = dialog.locator("select")
        expect(choice.locator("optgroup[label=scripted]")).to_have_count(
            1, timeout=30000
        )
        # The model of the Partner is not taken over without asking.
        expect(choice).to_have_value("")
        choice.select_option('["scripted","scripted-1"]')
        dialog.get_by_role("button", name="Continue").click()
        expect(dialog.locator(".action-said")).to_contain_text(
            "in a sandbox" if fence else "cannot compute"
        )
        dialog.locator(".action-pay input").check()
        take("review-asked")
        dialog.get_by_role("button", name="Run").click()
        expect(dialog.locator(".action-state")).to_contain_text("Done", timeout=60000)
        expect(dialog.locator(".action-output")).to_contain_text("Cost, as pi reports")
        take("review-done")
        assert errors == []
        browser.close()
    (record,) = (project / "checks/main").iterdir()
    assert "pi (headless, blind)" in record.read_text()
    assert (project / "journal/runs.jsonl").is_file()


@pytest.mark.skipif(not BROWSER, reason="Set MF_FIREFOX for the interactive UI test")
@pytest.mark.skipif(bool(bench.no_fence()), reason=bench.no_fence() or "there")
@pytest.mark.parametrize("fence", [True], indirect=True)
def test_an_order_in_the_sandbox(running):
    """Its programs run unasked, and a machine check of its own is said and not
    kept (ADR 0026)."""
    from playwright.sync_api import expect, sync_playwright

    link, project = running
    pictures = os.getenv("MF_PICTURES")
    with sync_playwright() as pw:
        kind = pw.firefox if os.getenv("MF_FIREFOX") else pw.chromium
        browser = kind.launch(executable_path=BROWSER)
        page = browser.new_page(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=2 if pictures else 1,
        )

        def take(name):
            if pictures:
                page.screenshot(path=f"{pictures}/{name}.png")

        page.goto(link)
        expect(page.locator(".bench-step")).to_have_count(7)
        page.click("#settings")
        model = page.get_by_role("group", name="Model", exact=True)
        model.get_by_role("button", name="Show the models").click()
        expect(model.locator(".settings-result")).to_contain_text(
            "pi offers", timeout=30000
        )
        model.locator("select").select_option('["scripted","scripted-1"]')
        page.get_by_role("button", name="Save", exact=True).click()
        expect(page.locator(".settings-status")).to_contain_text("Saved")
        page.evaluate("location.hash = '#/odd/workbench/results/main'")
        page.get_by_role("button", name="Partner", exact=True).last.click()
        page.click("#mode-work")
        expect(page.locator("#work-first")).to_contain_text(
            "run in a sandbox", timeout=30000
        )
        take("sandbox-allow")
        page.get_by_role("button", name="Allow it in this project").click()
        page.fill("#question", "Write a machine check for ten, and run it.")
        page.click("#send")
        proposal = page.get_by_label("What would change in your project")
        expect(proposal).to_contain_text("The first ten odd numbers", timeout=30000)
        expect(proposal).to_contain_text("It ran one machine check in the copy")
        expect(page.get_by_label("A question from the Partner")).to_have_count(0)
        page.locator("#messages summary", has_text="What it did").last.click()
        take("sandbox-proposal")
        proposal.get_by_role("button", name="Keep").click()
        expect(page.locator("#messages")).to_contain_text("Kept as commit")
        browser.close()
    assert (project / "blueprint/ten.md").read_text() == TEN
    assert not (project / "checks").exists()
