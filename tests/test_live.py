"""Opt-in integration with trusted examples, never discover arbitrary projects."""

import json
import os
import re
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path

import pytest

from mathfactory.api import create_app
from mathfactory.harness import HarnessAdapter, HarnessError


@pytest.fixture
def projects(tmp_path):
    if not os.getenv("MF_MH"):
        pytest.skip("Set MF_MH, MF_ERDOS and MF_FIVE to run live tests")
    return {
        name: shutil.copytree(
            os.environ[key], tmp_path / name, ignore=shutil.ignore_patterns(".git")
        )
        for name, key in [("erdos", "MF_ERDOS"), ("five", "MF_FIVE")]
    }


def fingerprints(projects):
    return {
        f: sha256(f.read_bytes()).digest()
        for p in projects.values()
        for f in p.rglob("*")
        if f.is_file()
    }


def test_live(projects, tmp_path, client_for):
    exe = os.environ["MF_MH"]
    before = fingerprints(projects)
    adapter = HarnessAdapter(exe)
    client = client_for(create_app(projects, adapter))
    for key, path in projects.items():
        expected = json.loads(
            subprocess.check_output(
                [exe, "-C", str(path), "status", "--all", "--json"], timeout=20
            )
        )
        actual = client.get(f"/api/projects/{key}/snapshot").json()
        work = client.get(f"/api/projects/{key}/work").json()
        assert set(work["trackable"]) == {n["id"] for n in actual["nodes"]}
        assert client.post(f"/api/projects/{key}/work", json={}).status_code == 405
        for data in (expected, actual):
            assert data.pop("generated_at")
        assert actual == expected
        assert client.get(f"/api/projects/{key}/next").json() == expected["next"]
    assert before == fingerprints(projects)
    with pytest.raises(HarnessError):
        HarnessAdapter(exe, timeout=0.00001).snapshot(projects["five"])
    (projects["five"] / "mh.toml").write_text("[broken")
    with pytest.raises(HarnessError, match="exit code"):
        adapter.snapshot(projects["five"])
    assert client.get("/api/projects/five/snapshot").status_code == 502
    assert client.get("/api/projects/erdos/snapshot").status_code == 200


def test_workspace(projects, tmp_path, client_for):
    from playwright.sync_api import expect, sync_playwright

    mh = Path(os.environ["MF_MH"])
    client = client_for(create_app(projects, HarnessAdapter(str(mh))))
    images = Path(os.getenv("MF_IMAGES", tmp_path))
    images.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.getenv("MF_FIREFOX"))
        page = browser.new_page(
            viewport={"width": 1440, "height": 960}, color_scheme="light"
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        snapshots = {}
        delayed = []

        def serve(route):
            url = route.request.url
            response = client.get(url)
            if url.endswith("/snapshot") and response.is_success:
                snapshots[url.split("/")[-2]] = response.json()
            route.fulfill(
                status=response.status_code,
                body=response.content,
                content_type=response.headers["content-type"],
            )

        page.route("http://testserver/**", serve)
        page.goto("http://testserver/")
        expect(page.locator(".bench-step")).to_have_count(7, timeout=6000)
        # The goal in Results.
        page.click('[data-stage="results"]')
        page.locator('.bench-row[data-ref="main"]').click()
        expect(page.locator(".bench-stage h2")).to_have_text("Results")
        # The full text is one click away; the menu keeps the Workbench lit.
        page.click("text=Read in full")
        expect(page.locator("#workbench")).to_have_attribute("aria-pressed", "true")
        page.locator("#workspace").dispatch_event("click")
        page.wait_for_selector("#reader h1", timeout=6000)
        data = snapshots["erdos"]
        goal = next(n for n in data["nodes"] if n["id"] == "main")
        expect(page.locator("h1")).to_have_text(goal["title"])
        expect(page.locator("#panel small").first).to_contain_text(goal["status_text"])
        expect(page.locator(".graph button")).to_have_count(len(goal["uses"]))
        assert page.locator(".katex").count()
        page.evaluate("document.fonts.ready")
        (images / "light.png").write_bytes(page.screenshot())
        # Exercise the same parser as project content without changing the live snapshot.
        sample = """**Result** and `$x$` with $x_1 + x_2$ and [[main]].

1. first
2. second

| i | j |
|---|---|
| 1 | 2 |

<script>bad()</script> ![blocked](https://example.invalid/x)
[blocked](javascript:alert(1))"""
        assert page.evaluate(
            """text => {
            const out = prose(text);
            return out.querySelector("strong").textContent === "Result"
              && out.querySelector("code").textContent === "$x$"
              && out.querySelectorAll("ol li").length === 2
              && out.querySelector("table") && out.querySelector(".katex")
              && out.querySelector("a").textContent === "main"
              && !out.querySelector("script,img,[href^='javascript:']");
        }""",
            sample,
        )
        page.click("#dashboard")
        expect(page.locator(".project-row strong")).to_have_count(2)
        page.click("#history")
        expect(page.locator("#library")).to_contain_text("History")
        page.locator("#workspace").dispatch_event("click")
        page.click("#filters button:last-child")
        # Show in Graph opens the Graph area with this statement selected.
        shown = page.locator("#path").inner_text().split()[-1]
        page.click("#overview")
        expect(page.locator("#graph")).to_have_attribute("aria-pressed", "true")
        expect(page).to_have_url(re.compile(r"/graph/"))
        (images / "graph.png").write_bytes(page.screenshot())
        page.go_back()
        expect(page).to_have_url(re.compile(r"/workspace/"))
        expect(page.locator("#path")).to_contain_text(shown)
        page.click("#filters button:first-child")
        page.locator(".graph button").first.click()
        expect(page.locator("#path")).to_contain_text(goal["uses"][0])
        page.locator("#back").click()
        expect(page.locator("h1")).to_have_text(goal["title"])
        page.locator("#theme").select_option("dark")
        page.fill("#query", "even")
        page.locator(".item").first.click()
        expect(page.locator(".seal").first).to_be_visible()
        expect(page.locator(".seal").first).to_have_text("Old seal")
        page.fill("#query", "")
        page.locator("#query").blur()
        (images / "dark.png").write_bytes(page.screenshot())
        page.set_viewport_size({"width": 390, "height": 844})
        page.select_option("#projects", "five")
        expect(page.locator("#path")).to_contain_text("five-over-n")
        # The other project opens in the Workbench, which fits a phone.
        expect(page.locator(".bench-step")).to_have_count(7)
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        (images / "mobile.png").write_bytes(page.screenshot())
        page.locator("#workspace").dispatch_event("click")
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        page.click("#overview")
        expect(page.locator("#graph")).to_have_attribute("aria-pressed", "true")
        page.locator("#workspace").dispatch_event("click")
        page.route("**/erdos/snapshot", lambda route: delayed.append(route))
        page.select_option("#projects", "erdos")
        expect(page.locator("#state")).to_contain_text("Reading")
        expect(page.locator("h1")).to_have_count(0)
        page.select_option("#projects", "five")
        expect(page.locator("#path")).to_contain_text("five-over-n")
        delayed.pop().fulfill(json=data)
        # The late answer for the other project changes nothing.
        expect(page.locator(".bench-step")).to_have_count(7)
        expect(page.locator("#projects")).to_have_value("five")
        page.locator("#workspace").dispatch_event("click")
        page.click("#mobile button:last-child")
        expect(page.locator("#path")).to_contain_text("five-over-n")
        page.click("#tabs button:nth-child(2)")
        expect(page.locator("#panel")).to_contain_text("Research journal")
        page.click("#mobile button:nth-child(2)")
        page.route("**/five/snapshot", lambda r: r.fulfill(json=dict(data, nodes=[])))
        page.click("#refresh")
        expect(page.locator("#reader")).to_contain_text("No statements")
        page.route("**/five/snapshot", lambda r: r.fulfill(status=502))
        page.click("#refresh")
        expect(page.locator("#state")).to_contain_text("502")
        expect(page.locator("#panel")).to_be_empty()
        assert not errors
        page.close()
        browser.close()


def test_location(projects, client_for):
    """The address names project, area and statement, so history and reload work."""
    from playwright.sync_api import expect, sync_playwright

    client = client_for(create_app(projects, HarnessAdapter(os.environ["MF_MH"])))
    home = "http://testserver/"
    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.getenv("MF_FIREFOX"))
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        snapshots = {}

        def serve(route):
            url = route.request.url
            response = client.get(url)
            if url.endswith("/snapshot") and response.is_success:
                snapshots[url.split("/")[-2]] = response.json()
            route.fulfill(
                status=response.status_code,
                body=response.content,
                content_type=response.headers["content-type"],
            )

        page.route(home + "**", serve)
        page.goto(home)
        title = page.locator("#reader h1")
        # A project opens in the Workbench, on its first stage in progress.
        bench = re.escape(home) + r"#/erdos/workbench/experiment%2F\S+$"
        expect(page).to_have_url(re.compile(bench))
        expect(page).to_have_title("Workbench · erdos-straus · Math Factory")
        # A stage and its item are a history entry; reload keeps them.
        page.click('[data-stage="certificates"]')
        certificates = home + "#/erdos/workbench/certificates%2Fone-mod-24"
        expect(page).to_have_url(certificates)
        page.locator(".bench-row", has_text="multiple of a solvable").click()
        expect(page).to_have_url(home + "#/erdos/workbench/certificates%2Fmultiples")
        page.go_back()
        expect(page).to_have_url(certificates)
        expect(page.locator(".bench-detail h3")).to_contain_text("1 modulo 24")
        page.reload()
        expect(page.locator(".bench-step.open")).to_contain_text("Certificates")
        expect(page.locator(".bench-row.sel")).to_contain_text("1 modulo 24")
        # An address naming only a stage opens its Next here, and is tidied.
        page.goto(home + "#/erdos/workbench/results")
        expect(page).to_have_url(home + "#/erdos/workbench/results%2Fmordell-classes")
        # Show in Graph keeps the item selected and filters by its stage
        # (ADR 0020, W3); Back returns to it.
        page.locator(".bench-detail").get_by_text("Show in Graph").click()
        expect(page).to_have_url(home + "#/erdos/graph/mordell-classes")
        chosen = page.locator(".cg-stages [aria-pressed=true]")
        expect(chosen).to_have_text("Results")
        legend = page.locator(".cg-stage-legend")
        expect(legend).to_contain_text("Results · 8 of 10 proved")
        expect(legend).to_contain_text("Open 2")
        expect(legend).to_contain_text("Proved 7")
        expect(page.locator("#cg-lens")).to_be_disabled()
        # The same in the list twin: a Stage column, by group.
        page.click(".cg-views button:has-text('List')")
        row = page.locator(".cg-list tr[data-id='claim:one-mod-24']")
        expect(row.locator(".cg-stage-cell")).to_have_text(
            "Proved, but rests on something open"
        )
        page.click(".cg-views button:has-text('Graph')")
        # Another stage, then Everything gives the lens back.
        page.click('.cg-stages [data-stage="certificates"]')
        expect(legend).to_contain_text("No Lean yet 5")
        page.click(".cg-stages button:has-text('Everything')")
        expect(legend).to_be_hidden()
        expect(page.locator("#cg-lens")).to_be_enabled()
        page.click('.cg-stages [data-stage="certificates"]')
        # A statement opens in the Workbench in the stage of the filter.
        page.get_by_role("button", name="Open in the Workbench").click()
        expect(page).to_have_url(
            home + "#/erdos/workbench/certificates%2Fmordell-classes"
        )
        page.go_back()
        expect(page).to_have_url(home + "#/erdos/graph/mordell-classes")
        page.go_back()
        expect(page.locator(".bench-row.sel")).to_contain_text("Mordell")
        # Projects: each project with its stage bar.
        page.click("#dashboard")
        bars = page.locator(".stage-bar")
        expect(bars).to_have_count(2)
        expect(bars.first.locator(".stage-bar-dot")).to_have_count(7)
        expect(bars.first).to_have_attribute(
            "aria-label", re.compile(r"^Workbench: Problem: done, Goal: done, ")
        )
        page.go_back()
        expect(page.locator(".bench-row.sel")).to_contain_text("Mordell")
        page.locator("#workspace").dispatch_event("click")
        expect(page).to_have_url(home + "#/erdos/workspace/main")
        nodes = {n["id"]: n for n in snapshots["erdos"]["nodes"]}
        expect(page).to_have_title(
            nodes["main"]["title"] + " · erdos-straus · Math Factory"
        )

        # Each statement and area is a history entry of its own.
        page.fill("#query", "multiples")
        page.locator("#list .item").first.click()
        expect(page).to_have_url(home + "#/erdos/workspace/multiples")
        page.locator("#work").dispatch_event("click")
        expect(page).to_have_url(home + "#/erdos/work")
        page.go_back()
        expect(page).to_have_url(home + "#/erdos/workspace/multiples")
        expect(title).to_have_text(nodes["multiples"]["title"])
        page.go_back()
        expect(page).to_have_url(home + "#/erdos/workspace/main")
        expect(title).to_have_text(nodes["main"]["title"])
        page.go_forward()
        expect(title).to_have_text(nodes["multiples"]["title"])

        # A project switch is an entry too, and going back restores the statement.
        page.select_option("#projects", "five")
        expect(page).to_have_url(re.compile(re.escape(home) + "#/five/workbench/"))
        page.go_back()
        expect(page.locator("#projects")).to_have_value("erdos")
        expect(title).to_have_text(nodes["multiples"]["title"])

        # A bookmark survives a reload.
        page.goto(home + "#/five/work")
        part = page.locator(".work-part[aria-pressed=true]")
        expect(part).to_have_text("Your notes")
        page.reload()
        expect(part).to_have_text("Your notes")
        expect(page.locator("#projects")).to_have_value("five")
        expect(page).to_have_url(home + "#/five/work")

        # Unknown projects and statements fall back, and the address is corrected.
        # In an open tab the project stays; a fresh tab opens the first one.
        # (Until 29 December 2026 this step changed the address and reloaded at
        # once, which raced with the page's own correction.)
        page.goto(home + "#/absent/workspace/missing")
        expect(page).to_have_url(home + "#/five/workspace/main")
        page.goto("about:blank")
        page.goto(home + "#/absent/workspace/missing")
        expect(page).to_have_url(re.compile(re.escape(home) + "#/erdos/workbench/"))
        page.goto(home + "#/five/workspace/missing")
        expect(page).to_have_url(home + "#/five/workspace/main")

        # Times are readable, with the exact recorded value kept.
        stamp = page.locator("footer time")
        expect(stamp).to_have_attribute("title", snapshots["five"]["generated_at"])
        assert stamp.get_attribute("datetime").endswith("Z")
        assert stamp.inner_text() != snapshots["five"]["generated_at"]

        # The skip button is the first control and moves focus to the content.
        assert page.evaluate("document.querySelector('button, a, input').id") == "skip"
        page.focus("#skip")
        page.keyboard.press("Enter")
        assert page.evaluate("document.activeElement.tagName") == "H1"
        assert not errors
        browser.close()


def test_cockpit(projects, client_for):
    """The graph cockpit shows the derived state, follows edges by keyboard and only reads."""
    from playwright.sync_api import expect, sync_playwright

    client = client_for(create_app(projects, HarnessAdapter(os.environ["MF_MH"])))
    home = "http://testserver/"
    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.getenv("MF_FIREFOX"))
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        errors, graphs, methods = [], {}, set()
        page.on("pageerror", lambda e: errors.append(str(e)))
        # A blocked resource would show here: the page keeps its strict policy.
        page.on(
            "console",
            lambda m: errors.append(m.text) if m.type == "error" else None,
        )

        def serve(route):
            url = route.request.url
            methods.add(route.request.method)
            response = client.get(url)
            if url.endswith("/graph") and response.is_success:
                graphs[url.split("/")[-2]] = response.json()
            route.fulfill(
                status=response.status_code,
                body=response.content,
                content_type=response.headers["content-type"],
            )

        page.route(home + "**", serve)
        page.goto(home)
        expect(page.locator(".bench-step")).to_have_count(7)
        page.locator("#workspace").dispatch_event("click")
        expect(page).to_have_url(home + "#/erdos/workspace/main")
        expect(page.locator("#reader h1")).not_to_be_empty()
        page.click("#graph")
        # The statement read in the workspace stays selected in the graph.
        expect(page).to_have_url(home + "#/erdos/graph/main")
        expect(page).to_have_title("Graph · erdos-straus · Math Factory")
        # The problem's value with the count of the route's statements, named.
        expect(page.locator(".cg-facets dd.meta").first).to_contain_text(
            " on the route"
        )
        graph = graphs["erdos"]
        assert graph["errors"] == []
        claims = {n["id"]: n for n in graph["nodes"] if n["type"] == "claim"}
        # The picture is what the page is for: the frame takes most of the
        # screen and the page itself does not scroll. A small graph has
        # nothing to fold, so it offers no folding.
        frame = page.locator(".cg-canvas").bounding_box()
        # The header may take a second row of facets in some fonts (their
        # counts say "on the route" since 17 December 2026), and the stage
        # filters are a row of their own (ADR 0020, W3, 19 December 2026).
        assert frame["height"] > 600 and frame["y"] < 280
        assert page.evaluate("document.getElementById('library').scrollHeight") <= 960
        expect(page.locator(".cockpit > h1")).to_have_text("Research graph")
        expect(page.locator(".cg-count")).to_have_text(f"{len(claims)} statements")
        expect(page.get_by_role("button", name="Unfold all")).to_be_hidden()
        # The menu stands at the side in groups and can be moved to the top.
        # Either way every area is one click away.
        bar = page.locator("header")
        assert bar.bounding_box()["width"] < 200 and bar.bounding_box()["height"] > 900
        expect(page.locator("#areas .group")).to_have_text(["Research"])
        # Workbench, Graph, Files, History; Projects, Settings and Help
        # (ADR 0020, W4), on every server.
        expect(page.locator("#areas button:visible")).to_have_count(7)
        expect(page.locator("#areas button:visible").first).to_have_text("Workbench")
        page.click("#menu")
        expect(page.locator("#menu")).to_have_attribute("aria-pressed", "true")
        assert bar.bounding_box()["height"] < 80 and bar.bounding_box()["width"] > 1400
        expect(page.locator("#areas .group").first).to_be_hidden()
        assert page.evaluate("localStorage.getItem('menu')") == "top"
        assert page.locator(".cg-canvas").bounding_box()["height"] > 560
        page.click("#menu")
        assert bar.bounding_box()["width"] < 200
        problem = next(n for n in graph["nodes"] if n["type"] == "problem")
        # The picture is a canvas. The test reads it through the renderer and
        # acts on it with the real mouse and keyboard.
        cy = "window.graphUI.cy"
        page.wait_for_function(f"() => {cy} && {cy}.nodes().length > 0")
        assert page.evaluate(f"{cy}.nodes().length") == len(claims)
        expect(page.locator(".cg-problem h2")).to_have_text(problem["title"])
        view = page.locator(".cg-view")

        def selected():
            return page.evaluate("window.graphUI.selected")

        def marked(name):
            return set(page.evaluate(f"{cy}.nodes('.{name}').map((n) => n.id())"))

        def shown(count):
            # Styles are applied with the next frame, so this waits for it.
            page.wait_for_function(
                "(n) => window.graphUI.cy.edges('.long')"
                ".filter((e) => e.visible()).length === n",
                arg=count,
            )

        def settle():
            page.wait_for_function(f"() => !{cy}.animated()")

        def tap(key):
            settle()
            at = page.evaluate(f"{cy}.$id('{key}').renderedPosition()")
            box = view.bounding_box()
            page.mouse.click(box["x"] + at["x"], box["y"] + at["y"])

        # The ladder shows every level on its own, never one merged label.
        rungs = page.locator(".cg-rung")
        expect(rungs).to_have_count(4)
        expect(rungs.nth(0)).to_contain_text("not reached · needs proved")
        expect(page.locator(".cg-rung.reached")).to_have_count(0)

        # No card overlaps another and every dependency points left to right.
        boxes = page.evaluate(
            f"Object.fromEntries({cy}.nodes().map((n) => [n.id(), n.boundingBox()]))"
        )
        ids = sorted(boxes)
        for i, a in enumerate(ids):
            for b in ids[i + 1 :]:
                p, q = boxes[a], boxes[b]
                apart = (
                    p["x2"] <= q["x1"]
                    or q["x2"] <= p["x1"]
                    or p["y2"] <= q["y1"]
                    or q["y2"] <= p["y1"]
                )
                assert apart, (a, b)
        for edge in graph["edges"]:
            if edge["type"] == "depends_on" and edge["counts"]:
                assert boxes[edge["target"]]["x1"] < boxes[edge["source"]]["x1"]

        # The statement of the address is shown close enough to read. Fit shows
        # the whole graph. The proved facet fills the cards.
        expect(view).to_have_attribute("data-distance", "near")
        seen = page.evaluate(f"{cy}.extent()")
        here = boxes["claim:main"]
        assert seen["x1"] <= here["x1"] and here["x2"] <= seen["x2"]
        assert seen["y1"] <= here["y1"] and here["y2"] <= seen["y2"]
        page.get_by_role("button", name="Fit").click()
        seen = page.evaluate(f"{cy}.extent()")
        assert all(
            seen["x1"] <= b["x1"]
            and b["x2"] <= seen["x2"]
            and seen["y1"] <= b["y1"]
            and b["y2"] <= seen["y2"]
            for b in boxes.values()
        )
        page.evaluate(f"void {cy}.zoom(0.8)")
        page.evaluate(f"void {cy}.center({cy}.$id('claim:even'))")
        expect(page.locator("#cg-lens")).to_have_value("proved")
        for key, claim in claims.items():
            facet = claim["facets"]["proved"]
            assert page.evaluate(f"{cy}.$id('{key}').data('value')") == (
                facet["closed"] or facet["value"]
            )

        # The inspector names each value in words, with its support or its blocker.
        assert selected() == "claim:main"
        inspector = page.locator(".cg-inspector")
        expect(inspector.locator("h3")).to_have_text(claims["claim:main"]["title"])
        expect(inspector.locator(".cg-facet")).to_have_count(10)
        proved = inspector.locator(".cg-facet").nth(1)
        expect(proved).to_contain_text("Proved")
        expect(proved).to_contain_text("missing")
        expect(proved).to_contain_text("MathHarness status: open.")
        expect(inspector).to_contain_text("This project has no records yet.")
        tap("claim:even")
        expect(page).to_have_url(home + "#/erdos/graph/even")
        # A screen reader hears what the picture shows.
        expect(page.locator(".cg-said")).to_contain_text(claims["claim:even"]["title"])
        expect(page.locator(".cg-said")).to_contain_text("Proved established")
        certified = inspector.locator(".cg-facet").nth(2)
        expect(certified).to_contain_text("established")
        expect(certified).to_contain_text("certified by · harness")
        # What it rests on stays bright, everything else is dimmed.
        assert marked("up") == {"claim:solvable"}
        assert marked("sel") == {"claim:even"}
        assert "claim:main" in marked("dim") and "claim:solvable" not in marked("dim")
        assert page.evaluate(f"{cy}.edges('.on').length") == 1

        # Arrow keys follow dependencies. J and K walk the list order.
        expect(view).to_be_focused()
        page.keyboard.press("ArrowLeft")
        assert selected() == "claim:solvable"
        page.keyboard.press("ArrowLeft")
        assert selected() == "claim:solvable"
        page.keyboard.press("ArrowRight")
        assert selected() in {
            e["source"]
            for e in graph["edges"]
            if e["type"] == "depends_on" and e["target"] == "claim:solvable"
        }
        page.keyboard.press("j")
        after = selected()
        page.keyboard.press("k")
        page.keyboard.press("j")
        assert selected() == after
        expect(view).to_be_focused()

        # A click beside the cards returns to the problem.
        settle()
        page.evaluate(f"void {cy}.fit({cy}.nodes(), 120)")
        box = view.bounding_box()
        page.mouse.click(box["x"] + 12, box["y"] + 12)
        assert selected() is None
        expect(inspector.locator(".eyebrow")).to_have_text("Problem")
        expect(page).to_have_url(home + "#/erdos/graph")
        assert not marked("dim")

        # The viewport is free: wheel zooms, dragging moves, buttons do the same.
        zoom = page.evaluate(f"{cy}.zoom()")
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.wheel(0, -400)
        page.wait_for_function(f"() => {cy}.zoom() > {zoom}")
        pan = page.evaluate(f"{cy}.pan()")
        page.mouse.move(box["x"] + 12, box["y"] + 12)
        page.mouse.down()
        page.mouse.move(box["x"] + 90, box["y"] + 70, steps=6)
        page.mouse.up()
        moved = page.evaluate(f"{cy}.pan()")
        assert moved["x"] > pan["x"] + 40 and moved["y"] > pan["y"] + 30
        assert selected() is None
        page.get_by_role("button", name="Fit").click()
        fitted = page.evaluate(f"{cy}.zoom()")
        page.get_by_role("button", name="Zoom in").click()
        assert page.evaluate(f"{cy}.zoom()") > fitted
        page.get_by_role("button", name="Zoom out").click()
        page.get_by_role("button", name="Zoom out").click()
        assert page.evaluate(f"{cy}.zoom()") < fitted

        # Three distances: cards in full, titles alone, fills alone.
        for level, distance in ((1, "near"), (0.4, "mid"), (0.1, "far")):
            page.evaluate(f"void {cy}.zoom({level})")
            expect(view).to_have_attribute("data-distance", distance)
        assert page.evaluate(f"{cy}.nodes('.far').length") == len(claims)
        # A statement chosen from far away is brought close enough to read.
        page.locator(".cg-inspector .cg-blocked button").first.click()
        page.wait_for_function(f"() => !{cy}.animated() && {cy}.zoom() > 0.7")
        expect(view).to_have_attribute("data-distance", "near")
        assert selected() in claims
        seen = page.evaluate(f"{cy}.extent()")
        here = page.evaluate(f"{cy}.$id('{selected()}').position()")
        assert (
            seen["x1"] < here["x"] < seen["x2"] and seen["y1"] < here["y"] < seen["y2"]
        )

        # A level lens marks what blocks it. The status lens leaves cards plain.
        rungs.nth(0).click()
        expect(page.locator("#cg-lens")).to_have_value("level:solved")
        blockers = {b["node"] for b in problem["facets"]["proved"]["frontier"]}
        assert blockers and blockers <= marked("block")
        page.select_option("#cg-lens", "status")
        assert page.evaluate(f"{cy}.nodes().every((n) => n.data('value') === '')")
        page.select_option("#cg-lens", "level:solved")

        # The list twin holds the same statements and the same words.
        page.locator(".cg-views button").nth(1).click()
        expect(view).to_be_hidden()
        expect(page.locator(".cg-over")).to_be_hidden()
        rows = page.locator(".cg-list tbody tr")
        expect(rows).to_have_count(len(claims))
        # Statement, status, the stage of the filter and the ten facets.
        expect(page.locator(".cg-list thead th")).to_have_count(13)
        row = page.locator('.cg-list tr[data-id="claim:search"]')
        # Cells: status, stage, then the facets (Stated second, Computed sixth).
        expect(row.locator("td").nth(6)).to_contain_text("established")
        expect(row.locator("td").nth(2)).to_contain_text("established")
        row.locator("button").click()
        expect(row).to_have_attribute("aria-selected", "true")
        expect(page).to_have_url(home + "#/erdos/graph/search")
        page.keyboard.press("j")
        expect(row).to_have_attribute("aria-selected", "false")
        expect(page.locator('.cg-list tr[aria-selected="true"]')).to_have_count(1)
        page.locator(".cg-views button").nth(0).click()
        expect(page.locator(".cg-list")).to_be_hidden()
        expect(view).to_be_visible()

        # Search marks matches and Enter walks through them.
        page.fill("#cg-search", "verified")
        assert len(marked("hit")) == sum(
            c["attrs"]["status"] == "verified" for c in claims.values()
        )
        page.keyboard.press("Enter")
        assert selected() in marked("hit")
        page.fill("#cg-search", "")
        assert not marked("hit")

        # Reload on a deep link, far links, back, and the way into the workspace.
        page.goto(home + "#/five/graph/main")
        page.reload()
        expect(page.locator(".cg-problem h2")).not_to_have_text(problem["title"])
        page.wait_for_function(f"() => {cy} && {cy}.nodes().length > 0")
        assert page.evaluate(f"{cy}.nodes().length") == sum(
            n["type"] == "claim" for n in graphs["five"]["nodes"]
        )
        assert selected() == "claim:main"
        expect(page.locator("#cg-lens")).to_have_value("level:solved")
        # The statement of the address is close enough to read in a wide graph.
        expect(view).to_have_attribute("data-distance", "near")
        # Long dependencies stay out of the picture until they are asked for.
        # The goal rests on everything, so all of them show while it is selected.
        long = page.evaluate(f"{cy}.edges('.long').length")
        assert long > 0
        shown(long)
        page.get_by_role("button", name="Fit").click()
        tap("claim:solvable")
        assert selected() == "claim:solvable"
        shown(0)
        far = page.get_by_role("button", name="Far links")
        far.click()
        expect(far).to_have_attribute("aria-pressed", "true")
        shown(long)
        far.click()
        page.goto(home + "#/five/graph/absent")
        page.reload()
        expect(page).to_have_url(home + "#/five/graph")
        expect(inspector.locator(".eyebrow")).to_have_text("Problem")
        page.wait_for_function(f"() => {cy} && {cy}.nodes().length > 0")
        tap("claim:solvable")
        assert selected() == "claim:solvable"
        inspector.get_by_role("button", name="Read in full").click()
        expect(page).to_have_url(home + "#/five/workspace/solvable")
        page.go_back()
        expect(page).to_have_url(home + "#/five/graph/solvable")
        page.wait_for_function(f"() => {cy} && {cy}.nodes('.sel').length === 1")
        assert selected() == "claim:solvable"

        # Dark and light use the colours of the page.
        fills = set()
        for choice in ("dark", "light"):
            page.select_option("#theme", choice)
            page.wait_for_function(
                f"() => {cy}.$id('claim:solvable').style('border-color') !== '{''.join(fills)}'"
            )
            fills.add(
                page.evaluate(f"{cy}.$id('claim:solvable').style('border-color')")
            )
        assert len(fills) == 2

        assert errors == []
        # The cockpit has no write path.
        assert methods == {"GET"}
        if os.getenv("MF_IMAGES"):
            page.screenshot(path=os.environ["MF_IMAGES"] + "/cockpit.png")
        browser.close()


def test_graph_click_after_the_menu_moved(projects, client_for):
    """A click right after the frame moved selects the statement under the pointer.

    Cytoscape measures its frame again only 100 ms after it changed. The test
    holds that timer back, so a click that depends on it always misses.
    """
    from playwright.sync_api import expect, sync_playwright

    client = client_for(create_app(projects, HarnessAdapter(os.environ["MF_MH"])))
    home = "http://testserver/"

    def serve(route):
        response = client.get(route.request.url)
        route.fulfill(
            status=response.status_code,
            body=response.content,
            content_type=response.headers["content-type"],
        )

    with sync_playwright() as pw:
        browser = pw.firefox.launch(executable_path=os.getenv("MF_FIREFOX"))
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script(
            """(() => {
              const later = window.setTimeout;
              window.setTimeout = (run, wait, ...rest) =>
                window.holdTimers && wait > 0 && wait <= 100
                  ? 0
                  : later(run, wait, ...rest);
            })()"""
        )
        page.route(home + "**", serve)
        page.goto(home + "#/erdos/graph/main")
        cy = "window.graphUI.cy"
        view = page.locator(".cg-view")
        page.wait_for_function(f"() => {cy} && {cy}.nodes().length > 0")
        beside = view.bounding_box()
        # With the menu at the top, let Cytoscape measure the frame there.
        page.click("#menu")
        page.wait_for_function(
            f"() => {cy}.width() === document.querySelector('.cg-view').clientWidth"
        )
        above = view.bounding_box()
        assert above["x"] < beside["x"] - 100
        page.evaluate("window.holdTimers = true")
        page.click("#menu")
        page.get_by_role("button", name="Fit").click()
        page.evaluate(f"void {cy}.zoom(0.8)")
        page.evaluate(f"void {cy}.center({cy}.$id('claim:even'))")
        at = page.evaluate(f"{cy}.$id('claim:even').renderedPosition()")
        box = view.bounding_box()
        assert box["x"] == beside["x"]
        page.mouse.click(box["x"] + at["x"], box["y"] + at["y"])
        expect(page).to_have_url(home + "#/erdos/graph/even")
        assert not errors
        browser.close()
