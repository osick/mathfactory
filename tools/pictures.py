"""Take the pictures of the user pages again, from the running program.

    MF_MH=/path/to/mh MF_ERDOS=/path/to/erdos-straus python tools/pictures.py

Needs Playwright with Chromium. The projects are the public Erdős–Straus
example and the small one of docs/guide/first-project.md, copied to a folder
that says nothing about this computer. Nobody's data, no private link and no
provider is involved. With --tour FILE.webm it records a short walk instead.
"""

from __future__ import annotations

import argparse
import os
import shutil
import site
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "docs/guide/images"
SIZE = {"width": 1280, "height": 800}
IDENTITY = {
    "GIT_AUTHOR_NAME": "someone",
    "GIT_AUTHOR_EMAIL": "1+someone@users.noreply.github.com",
    "GIT_COMMITTER_NAME": "someone",
    "GIT_COMMITTER_EMAIL": "1+someone@users.noreply.github.com",
}
STATEMENTS = {
    "step": """---
kind: lemma
title: From one square to the next
---

For every positive integer $n$ we have $n^2 + (2n+1) = (n+1)^2$.

## Proof

Expand the right-hand side: $(n+1)^2 = n^2 + 2n + 1$.
""",
    "main": """---
kind: theorem
title: The sum of the first n odd numbers is n squared
---

For every positive integer $n$ we have $1 + 3 + \\dots + (2n-1) = n^2$.

## Proof

By induction on $n$. For $n = 1$ both sides are $1$. If the claim holds for $n$, then
adding the next odd number $2n+1$ gives $n^2 + (2n+1)$, which is $(n+1)^2$ by [[step]].
""",
}
PROBLEM = """# Sums of odd numbers

## The question

What is $1 + 3 + 5 + \\dots + (2n-1)$ for a positive integer $n$?

## What would count as an answer

A closed formula in $n$ with a proof for every $n$.
"""


def prepare(home: Path, mh: str, example: Path) -> tuple[dict, list[Path]]:
    """A home folder of its own, with both projects in it."""
    env = {
        "HOME": str(home),
        # pi as the checkout has it (npm ci --prefix pi-math), never asked anything.
        "PATH": f"{ROOT / 'pi-math/node_modules/.bin'}:/usr/bin:/bin",
        "PI_CODING_AGENT_DIR": str(home / "agent"),
        "LANG": "C.UTF-8",
        "TZ": "UTC",
        "MF_DATA": str(home / "data"),
        "MF_MH": mh,
        "GIT_CONFIG_GLOBAL": str(home / ".gitconfig"),
        "PYTHONPATH": str(ROOT / "src"),
        # This Python's own libraries, wherever they are installed.
        "PYTHONUSERBASE": site.getuserbase(),
        **IDENTITY,
    }

    def run(folder: Path, *command: str) -> None:
        subprocess.run(command, cwd=folder, env=env, check=True, capture_output=True)

    (home / ".gitconfig").write_text(
        f"[user]\n\tname = someone\n\temail = {IDENTITY['GIT_AUTHOR_EMAIL']}\n"
    )
    erdos = home / "erdos-straus"
    shutil.copytree(
        example, erdos, ignore=shutil.ignore_patterns(".git", ".lake", "__pycache__")
    )
    run(erdos, "git", "init", "-q")
    odd = home / "odd-numbers"
    run(home, mh, "init", str(odd), "--title", "Sums of odd numbers")
    (odd / "PROBLEM.md").write_text(PROBLEM)
    for name, text in STATEMENTS.items():
        (odd / f"blueprint/{name}.md").write_text(text)
    run(odd, mh, "problem", "accept")
    for name in STATEMENTS:
        run(odd, mh, "sign", "--yes", "--", name)
    for folder in (erdos, odd):
        run(folder, "git", "add", "-A")
        run(folder, "git", "commit", "-q", "-m", "Start")
    return env, [erdos, odd]


def serve(env: dict, projects: list[Path]) -> tuple[subprocess.Popen, str]:
    server = subprocess.Popen(
        [sys.executable, "-m", "mathfactory", "open", "--no-browser", "--partner"]
        + [str(p) for p in projects],
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert server.stdout
    for line in server.stdout:
        if line.startswith("http"):
            return server, line.strip()
    raise SystemExit("Math Factory did not start.")


def settled(page) -> None:
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(700)


def go(page, route: str) -> None:
    page.evaluate("r => { location.hash = r; }", "#/" + route)
    settled(page)


def pictures(page, folder: Path, project: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)

    def take(name: str) -> None:
        # No focus ring and no pointer left over from getting here.
        page.evaluate("document.activeElement?.blur()")
        page.mouse.move(5, 5)
        page.screenshot(path=str(folder / f"{name}.png"))

    go(page, "erdos-straus/workbench/results/reduction")
    take("workbench")
    go(page, "erdos-straus/graph/reduction")
    page.wait_for_timeout(1200)
    take("graph")
    go(page, "erdos-straus/files/blueprint/one-mod-24.md")
    take("files")
    go(page, "erdos-straus/history")
    take("history")
    go(page, "odd-numbers/workbench/results/main")
    take("first-project")
    page.click("#settings")
    settled(page)
    take("settings")

    page.click("#dashboard")
    settled(page)
    page.get_by_role("button", name="New project…").click()
    page.get_by_label("Title").fill("Sums of odd numbers")
    # No folder of this computer in a picture.
    page.get_by_label("In", exact=True).fill("~/math")
    question, answer = (part.split("\n\n")[1] for part in PROBLEM.split("## ")[1:])
    page.get_by_label("The question").fill(question.strip())
    page.get_by_label("What would count").fill(answer.strip())
    take("new-project")
    page.locator("dialog .action-close").click()

    # Two changes since the last commit of the small project.
    (project / "code").mkdir(exist_ok=True)
    (project / "code/odd.py").write_text("print(sum(range(1, 20, 2)))\n")
    (project / "notes/pictures.md").write_text("Each step adds a corner of dots.\n")
    go(page, "odd-numbers/history")
    page.get_by_role("button", name="Commit…").click()
    page.locator("dialog summary").first.click()
    page.get_by_label("Your sentence").fill("Add the first ten cases")
    take("commit")


def tour(page) -> None:
    """About half a minute: the Workbench, a statement, the Graph, the History."""
    wait = page.wait_for_timeout
    go(page, "erdos-straus/workbench/problem")
    wait(2500)
    for stage in ("goal", "results", "certificates"):
        page.click(f"[data-stage={stage}]")
        wait(2500)
    go(page, "erdos-straus/workbench/results/one-mod-24")
    wait(3000)
    go(page, "erdos-straus/graph/one-mod-24")
    wait(4000)
    page.click("#files")
    wait(2500)
    page.click("#history")
    wait(3000)
    go(page, "erdos-straus/workbench/results")
    wait(2000)


def main() -> int:
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=IMAGES)
    parser.add_argument("--tour", type=Path, help="record a walk into this .webm")
    args = parser.parse_args()
    mh = os.environ.get("MF_MH") or shutil.which("mh")
    example = os.environ.get("MF_ERDOS")
    if not mh or not example:
        raise SystemExit("Set MF_MH and MF_ERDOS.")
    with tempfile.TemporaryDirectory(prefix="math-") as place:
        home = Path(place)
        env, projects = prepare(home, mh, Path(example))
        server, link = serve(env, projects)
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    args=["--no-sandbox"], executable_path=os.environ.get("MF_CHROMIUM")
                )
                film = {"record_video_dir": str(home), "record_video_size": SIZE}
                context = browser.new_context(
                    viewport=SIZE,
                    color_scheme="light",
                    locale="en-GB",
                    timezone_id="UTC",
                    device_scale_factor=1,
                    **(film if args.tour else {}),
                )
                page = context.new_page()
                page.goto(link)
                settled(page)
                if args.tour:
                    tour(page)
                else:
                    pictures(page, args.out, projects[1])
                context.close()
                if args.tour:
                    args.tour.parent.mkdir(parents=True, exist_ok=True)
                    page.video.save_as(str(args.tour))
                browser.close()
        finally:
            server.terminate()
            server.wait(10)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
