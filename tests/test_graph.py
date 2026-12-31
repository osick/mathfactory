"""Research graph: projection, authority of edges and derived state.

Every project in this file is synthetic and labelled as such, except the two
pinned examples, which run only with MF_MH set.
"""

import inspect
import json
import os
import random
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from mathfactory.api import create_app
from mathfactory.graph import Sources, build, collect, research_graph, rules
from mathfactory.graph.contracts import Edge
from mathfactory.harness import HarnessAdapter
from mathfactory.shared import Assessment

OK = ("established", "not_applicable")


def check(kind, verdict="pass", current=True, at="2026-01-01T00:00:00Z", name="x"):
    return {
        "kind": kind,
        "verdict": verdict,
        "current": current,
        "by": "synthetic",
        "at": at,
        "file": f"checks/{name}/{at}-{kind}.md",
    }


def node(name, status, uses=(), *, solid=None, kind="lemma", **more):
    good = status in ("reviewed", "verified", "definition", "cited")
    checks = more.pop("checks", None)
    if checks is None:
        checks = []
        if status in ("reviewed", "verified", "cited"):
            checks.append(check("review", name=name))
        if more.get("lean") and status == "verified":
            checks.append(check("lean", name=name))
    return {
        "id": name,
        "title": "Synthetic " + name,
        "kind": "definition" if status == "definition" else kind,
        "status": status,
        "status_text": status,
        "how": "Lean" if more.get("lean") and status == "verified" else "",
        "solid": good if solid is None else solid,
        "statement": "Synthetic statement " + name,
        "proof": "" if status in ("definition", "open") else "Synthetic proof",
        "uses": list(uses),
        "missing_uses": [],
        "notes": [],
        "lean": [],
        "check": "",
        "bounds": "",
        "error": "",
        "file": f"blueprint/{name}.md",
        "checks": checks,
        **more,
    }


def project(*nodes, goals=("T",), reached=None):
    by_id = {n["id"]: n for n in nodes}
    return {
        "title": "Synthetic problem",
        "name": "synthetic",
        "version": "test",
        "generated_at": "2026-01-01T00:00:00Z",
        "problem_frozen": True,
        "goal_reached": any(by_id[g]["solid"] for g in goals)
        if reached is None
        else reached,
        "goals": list(goals),
        "nodes": list(nodes),
    }


def chain():
    """A definition, a Lean-verified lemma on it and a reviewed theorem on the lemma."""
    return project(
        node("D", "definition"),
        node("L", "verified", ["D"], lean=["Synthetic.L"]),
        node("T", "reviewed", ["L"], kind="theorem"),
    )


def graph(snapshot, **more):
    return research_graph(Sources(project="demo", snapshot=snapshot, **more))


def by_id(result):
    return {n.id: n for n in result.nodes}


def state(result):
    """Everything derived: facets, levels and errors, without the edges."""
    return json.dumps(
        [
            [n.id, n.model_dump(include={"facets", "levels"})]
            for n in result.nodes
            if n.facets
        ]
        + [e.model_dump() for e in result.errors],
        sort_keys=True,
    )


def test_facets_follow_mathharness_and_nothing_else():
    result = graph(chain())
    nodes = by_id(result)
    assert result.errors == []
    values = {
        key[6:]: {name: item.value for name, item in nodes[key].facets.items()}
        for key in ("claim:D", "claim:L", "claim:T")
    }
    assert values["D"]["proved"] == "not_applicable"
    assert values["L"] == {
        "stated": "established",
        "proved": "established",
        "certified": "established",
        "aligned": "established",
        "computed": "not_applicable",
        # A project without shared records. Unknown is not missing.
        "attested": "unknown",
        "novelty": "unknown",
        "reviewed": "unknown",
        "disseminated": "unknown",
        "published": "unknown",
    }
    assert values["T"]["proved"] == "established"
    assert values["T"]["certified"] == "missing"
    # A problem is a ladder of levels, never one merged label.
    problem = nodes["problem:demo"]
    assert {k: v.holds for k, v in problem.levels.items()} == {
        "solved": True,
        "certified": False,
        "reviewed": False,
        "published": False,
    }
    assert problem.levels["certified"].missing == ["certified"]
    assert problem.facets["proved"].established == 2
    assert problem.facets["proved"].applicable == 2
    assert problem.facets["certified"].applicable == 2
    assert nodes["claim:T"].levels["solved"].holds


def test_every_value_shows_its_support_or_what_blocks_it():
    result = graph(chain())
    edges = {e.id: e for e in result.edges}
    for item in result.nodes:
        for name, facet in item.facets.items():
            value = facet.closed or facet.value
            if value not in OK:
                assert facet.frontier, (item.id, name)
                assert all(b.reason and b.value not in OK for b in facet.frontier)
            if (
                facet.value == "established"
                and name != "stated"
                and item.type == "claim"
            ):
                assert facet.path, (item.id, name)
            # A supporting path uses only edges that count.
            assert all(edges[key].counts for key in facet.path)
    theorem = by_id(result)["claim:T"]
    assert [b.node for b in theorem.facets["certified"].frontier] == ["claim:T"]
    assert "Lean" in theorem.facets["certified"].frontier[0].reason
    proved = theorem.facets["proved"]
    assert edges[proved.path[0]].type == "examined_by"
    assert edges[proved.path[0]].authority == "harness"


def test_a_changed_statement_makes_dependent_state_stale_and_keeps_evidence():
    before = graph(chain())
    snapshot = chain()
    lemma = snapshot["nodes"][1]
    # What MathHarness reports after the lemma's text changed: its records are
    # no longer current, it is claimed again and nothing above it is solid.
    lemma.update(status="claimed", status_text="claimed", solid=False, how="")
    for record in lemma["checks"]:
        record["current"] = False
    snapshot["nodes"][2]["solid"] = False
    snapshot["goal_reached"] = False
    after = graph(snapshot)
    assert after.errors == []
    nodes = by_id(after)
    assert nodes["claim:L"].facets["proved"].value == "stale"
    assert nodes["claim:L"].facets["certified"].value == "stale"
    theorem = nodes["claim:T"].facets["proved"]
    assert (theorem.value, theorem.closed) == ("established", "stale")
    assert [b.node for b in theorem.frontier] == ["claim:L"]
    assert nodes["problem:demo"].facets["proved"].value == "stale"
    assert not nodes["problem:demo"].levels["solved"].holds

    # Old evidence stays visible.
    def evidence(g):
        return {n.id for n in g.nodes if n.type == "evidence"}

    assert evidence(after) == evidence(before) and len(evidence(after)) == 3


def test_only_the_named_authority_mints_an_edge_that_counts():
    authorities = {"harness", "external", "owner"}
    for kind, (family, authority) in rules.EDGES.items():
        assert authority in authorities, kind
    result = graph(chain())
    for edge in result.edges:
        family, authority = rules.EDGES[edge.type]
        assert (edge.family, edge.authority) == (family, authority)
        assert edge.counts == (family in rules.COUNTING)
    assert set(rules.DIMENSIONS) == set(
        Assessment.model_fields["dimension"].annotation.__args__
    )
    for facets in rules.LEVELS.values():
        assert set(facets) <= set(rules.FACETS)
    # MathHarness owns these. No owner-entered record may establish them.
    for facet, _, establishes in rules.DIMENSIONS.values():
        if rules.FACETS[facet][1] == "harness":
            assert not establishes


def test_a_disagreement_with_mathharness_is_an_error_not_an_override():
    snapshot = chain()
    snapshot["nodes"][1].update(status="open", status_text="open", checks=[])
    # MathHarness is made to claim that the theorem and the open lemma stand.
    result = graph(snapshot)
    assert [(e.node, e.code) for e in result.errors] == [
        ("claim:L", "closure_mismatch"),
        ("claim:T", "closure_mismatch"),
        ("problem:demo", "goal_mismatch"),
    ]
    assert "MathHarness is authoritative" in result.errors[0].message
    # The graph does not adopt either side: it shows its own derivation and the error.
    assert by_id(result)["claim:T"].facets["proved"].closed == "missing"
    assert by_id(result)["claim:T"].attrs["solid"] is True

    unrecorded = chain()
    unrecorded["nodes"][2]["checks"] = []
    assert [e.code for e in graph(unrecorded).errors] == ["status_without_record"]
    unknown = chain()
    unknown["nodes"][2].update(status="blessed", solid=False)
    unknown["goal_reached"] = False
    result = graph(unknown)
    assert [e.code for e in result.errors] == ["unknown_status"]
    assert by_id(result)["claim:T"].facets["proved"].value == "unknown"


def test_mathharness_withholding_and_circular_arguments():
    # A review alone does not carry a statement that names a Lean proof.
    snapshot = project(
        node("D", "definition"),
        node(
            "T",
            "reviewed",
            ["D"],
            solid=False,
            lean=["Synthetic.T"],
            notes=["its Lean proof is not machine-checked yet"],
        ),
    )
    result = graph(snapshot)
    theorem = by_id(result)["claim:T"].facets
    assert result.errors == []
    assert theorem["proved"].value == "partial"
    assert theorem["proved"].reason == "its Lean proof is not machine-checked yet"
    assert theorem["certified"].value == "missing"

    cited = project(node("T", "cited", solid=False, checks=[]))
    result = graph(cited)
    assert result.errors == []
    assert by_id(result)["claim:T"].facets["proved"].value == "partial"

    circle = project(
        node("A", "reviewed", ["B"], solid=False),
        node("B", "reviewed", ["A"], solid=False),
        node("T", "reviewed", ["A"], solid=False),
    )
    result = graph(circle)
    assert result.errors == []
    for name in "ABT":
        proved = by_id(result)["claim:" + name].facets["proved"]
        assert (proved.value, proved.closed) == ("established", "failed")
        assert "circular" in proved.frontier[0].reason

    missing = project(node("T", "reviewed", solid=False, missing_uses=["gone"]))
    proved = by_id(graph(missing))["claim:T"].facets["proved"]
    assert proved.closed == "missing" and "gone" in proved.frontier[0].reason


def test_machine_checks_and_bounded_scope():
    failing = [check("review"), check("lean", "pass", at="2026-01-01T00:00:00Z")]
    failing.append(check("lean", "fail", at="2026-01-02T00:00:00Z"))
    snapshot = project(
        node("G", "gap", solid=False, lean=["Synthetic.G"], checks=failing),
        node(
            "C",
            "verified",
            kind="computation",
            check="python3 search.py 100",
            bounds="every n up to 100",
            checks=[check("review"), check("run")],
        ),
        node("P", "claimed", lean=["Synthetic.P"], checks=[check("lean")], solid=False),
        node("T", "reviewed", ["C"], kind="theorem"),
    )
    result = graph(snapshot)
    nodes = by_id(result)
    assert result.errors == []
    # The latest current record decides.
    assert nodes["claim:G"].facets["certified"].value == "failed"
    assert nodes["claim:G"].facets["proved"].value == "failed"
    computed = nodes["claim:C"].facets["computed"]
    assert (computed.value, computed.scope) == ("established", "every n up to 100")
    # A passing check that MathHarness does not confirm is not a certificate.
    assert nodes["claim:P"].facets["certified"].value == "partial"
    # A bounded computation below a theorem never certifies the theorem.
    assert nodes["claim:T"].facets["computed"].value == "not_applicable"
    assert nodes["claim:T"].facets["certified"].closed == "missing"
    odd = project(node("T", "reviewed", checks=[check("review"), check("oracle")]))
    assert [e.code for e in graph(odd).errors] == ["unknown_check"]


def test_the_rule_table_names_no_laboratory():
    """Workers, their replays and the registry left on 29 December 2026
    (ADR 0029). A graph is built from MathHarness and the shared records."""
    assert rules.VERSION == "mf/graph-rules/2"
    assert rules.summary()["version"] == "mf/graph-rules/2"
    assert not {"replayed_by", "attempted_by"} & set(rules.EDGES)
    assert "verifier" not in {authority for _, authority in rules.EDGES.values()}
    assert "verifier" not in Edge.model_fields["authority"].annotation.__args__
    assert rules.FACETS["computed"][3] == ("rerun_by",)
    # The table of dimensions is the one of a shared record, row for row.
    assert list(rules.DIMENSIONS) == [
        "author_attestation",
        "novelty",
        "expert_review",
        "dissemination",
        "journal",
    ]
    # What a graph is built from.
    assert list(Sources.__dataclass_fields__) == ["project", "snapshot", "shared"]
    with pytest.raises(TypeError):
        Sources(project="demo", snapshot=chain(), attempts=[])
    # No way in for a proposed edge either: nothing in the program made one.
    with pytest.raises(TypeError):
        Sources(project="demo", snapshot=chain(), candidates=[])
    assert list(inspect.signature(collect.live).parameters) == [
        "project",
        "snapshot",
        "folder",
    ]
    assert "candidate" not in Edge.model_fields["authority"].annotation.__args__
    # Nothing but statements, files and records: no activity in a person's graph.
    result = graph(chain())
    assert {n.type for n in result.nodes} == {
        "problem",
        "claim",
        "artifact",
        "evidence",
    }
    assert result.revision == {
        "kind": "live",
        "generated_at": "2026-01-01T00:00:00Z",
        "harness_version": "test",
        "shared": False,
    }


def test_the_graph_is_deterministic_and_fast_at_the_required_size():
    snapshot = chain()
    first = graph(snapshot).model_dump_json()
    shuffled = {**snapshot, "nodes": snapshot["nodes"][::-1]}
    assert graph(shuffled).model_dump_json() == first

    # A labelled synthetic project of 500 statements and about 2,000 edges.
    order = random.Random(1)
    nodes = [node("s0", "definition")]
    for index in range(1, 500):
        uses = {f"s{index - 1}"} | {
            f"s{order.randrange(index)}" for _ in range(min(index, 3))
        }
        nodes.append(node(f"s{index}", "reviewed", sorted(uses)))
    large = project(*nodes, goals=("s499",))
    started = time.perf_counter()
    result = graph(large)
    elapsed = time.perf_counter() - started
    assert result.errors == []
    assert len(result.nodes) >= 500 and len(result.edges) >= 2000
    assert by_id(result)["problem:demo"].levels["solved"].holds
    assert elapsed < 5, elapsed


def test_an_inconsistent_snapshot_is_an_error_in_the_graph(tmp_path, client_for):
    """MathHarness says solid where the proof rests on an open statement: the
    graph reports the difference and does not settle it in its own favour."""
    snapshot = chain()
    snapshot["nodes"][1].update(status="open", status_text="open", checks=[])
    result = graph(snapshot)
    assert ("closure_mismatch", "claim:L") in [(e.code, e.node) for e in result.errors]
    (tmp_path / "mh.toml").write_text('name="demo"\n')
    adapter = HarnessAdapter()
    with patch.object(adapter, "snapshot", return_value=snapshot):
        client = client_for(create_app({"demo": tmp_path}, adapter))
        served = client.get("/api/projects/demo/graph").json()
    assert served["errors"] == [e.model_dump() for e in result.errors]


def test_api_serves_the_graph_read_only(tmp_path, client_for):
    (tmp_path / "mh.toml").write_text('name="demo"\n')
    adapter = HarnessAdapter()
    with patch.object(adapter, "snapshot", return_value=chain()):
        client = client_for(create_app({"demo": tmp_path}, adapter))
        body = client.get("/api/projects/demo/graph").json()
        assert body == json.loads(graph(chain()).model_dump_json())
        assert client.get("/api/projects/other/graph").status_code == 404
        for method in (client.post, client.put, client.patch, client.delete):
            assert method("/api/projects/demo/graph").status_code == 405


EXAMPLES = {"erdos": "MF_ERDOS", "five": "MF_FIVE"}


@pytest.mark.skipif("MF_MH" not in os.environ, reason="MathHarness example not set")
@pytest.mark.parametrize("name", EXAMPLES)
def test_closure_equals_mathharness_on_the_pinned_examples(name):
    path = Path(os.environ[EXAMPLES[name]])
    snapshot = HarnessAdapter(os.environ["MF_MH"]).snapshot(path)
    result = research_graph(collect.live(name, snapshot))
    assert result.errors == []
    claims = [n for n in result.nodes if n.type == "claim"]
    assert len(claims) == len(snapshot["nodes"])
    for claim in claims:
        assert (claim.facets["proved"].closed in OK) == claim.attrs["solid"], claim.id
        # A live example has no registry capture: nothing external is claimed.
        for facet in ("attested", "novelty", "reviewed", "disseminated", "published"):
            assert claim.facets[facet].value == "unknown"
    problem = next(n for n in result.nodes if n.type == "problem")
    assert problem.levels["solved"].holds == snapshot["goal_reached"]
    assert not problem.levels["published"].holds
    assert (
        build(collect.live(name, snapshot)).model_dump_json()
        == build(collect.live(name, snapshot)).model_dump_json()
    )


def client_fixture():
    """The synthetic graph the browser unit tests read. Labelled synthetic."""
    snapshot = project(
        node("D", "definition", lean=["Synthetic.D"], checks=[check("lean", name="D")]),
        node("L", "verified", ["D"], lean=["Synthetic.L"]),
        node(
            "M", "claimed", ["D"], solid=False, checks=[check("review", current=False)]
        ),
        node("T", "reviewed", ["L", "M"], solid=False, kind="theorem"),
        node("X", "open", ["D"], solid=False, kind="conjecture"),
    )
    return graph(snapshot)


def test_the_browser_fixture_is_what_the_server_derives():
    path = Path(__file__).parent / "fixtures/graph-synthetic.json"
    assert json.loads(path.read_text()) == json.loads(
        client_fixture().model_dump_json()
    ), "Regenerate tests/fixtures/graph-synthetic.json from client_fixture()"


def test_the_synthetic_project_is_consistent_and_says_what_it_is():
    """The large example is derived like a real project and never passes for one."""
    import synthetic

    snapshot = synthetic.snapshot(400)
    assert snapshot == synthetic.snapshot(400), "The same seed gives the same project"
    assert 300 < len(snapshot["nodes"]) < 520
    assert "Not mathematics" in snapshot["title"]
    assert all(n["title"].startswith("Synthetic · ") for n in snapshot["nodes"])
    assert all("Not mathematics" in n["notes"][0] for n in snapshot["nodes"])
    # It has the fields of the snapshot contract.
    schema = json.loads(
        (Path(__file__).parents[1] / "contracts/snapshot-v1.schema.json").read_text()
    )
    assert set(schema["required"]) <= set(snapshot)
    # Solid is the closure MathHarness would report, so the graph finds no mismatch.
    result = graph(snapshot)
    assert result.errors == []
    claims = [n for n in result.nodes if n.type == "claim"]
    assert len(claims) == len(snapshot["nodes"])
    values = {n.facets["proved"].closed for n in claims}
    assert {"established", "missing"} <= values, "The lenses need both to show"
    assert snapshot["progress"]["total"] == len(snapshot["route"])
    with pytest.raises(ValueError, match="between 20 and 20000"):
        synthetic.snapshot(5)


@pytest.mark.skipif(not os.getenv("MF_FIREFOX"), reason="Opt-in Firefox test")
def test_the_lenses_are_those_that_can_show_something(tmp_path, client_for):
    """The lens "Discovery lineage" left: nothing gave it an arrow. A browser
    that remembers it opens the Graph under the first lens of a fresh one.
    The project is a labelled stand-in."""
    from playwright.sync_api import expect, sync_playwright

    import synthetic

    snapshot = synthetic.snapshot(20)
    (tmp_path / "mh.toml").write_text('name = "synthetic"\n')
    adapter = HarnessAdapter()
    address = "http://127.0.0.1:8768/"
    with (
        patch.object(adapter, "snapshot", return_value=snapshot),
        sync_playwright() as pw,
    ):
        client = client_for(create_app({"synthetic": tmp_path}, adapter))
        browser = pw.firefox.launch(executable_path=os.environ["MF_FIREFOX"])
        page = browser.new_page(viewport={"width": 1500, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def serve(route):
            r = route.request
            assert r.url.startswith(address)
            res = client.request(r.method, r.url, content=r.post_data_buffer)
            route.fulfill(
                status=res.status_code,
                body=res.content,
                content_type=res.headers["content-type"],
            )

        page.route("**/*", serve)
        page.add_init_script(
            "sessionStorage.setItem('mathfactory-graph',"
            " JSON.stringify({lens: 'lineage'}))"
        )
        page.goto(address + "#/synthetic/graph")
        cy = "window.graphUI.cy"
        page.wait_for_function(f"() => {cy} && {cy}.nodes().length > 0")
        lens = page.locator("#cg-lens")
        labels = lens.locator("option").all_text_contents()
        assert labels[0] == "MathHarness status" and labels[-1] == "Stale evidence"
        assert "Discovery lineage" not in labels
        expect(lens).to_have_value("proved")
        assert page.evaluate(f"{cy}.nodes().length") == len(snapshot["nodes"])
        assert page.evaluate(f"{cy}.edges('.extra').length") == 0
        legend = page.locator(".cg-legend")
        expect(legend).to_contain_text("Lines are proof dependencies")
        expect(legend).not_to_contain_text("lineage")
        assert not errors
        browser.close()


@pytest.mark.skipif(not os.getenv("MF_FIREFOX"), reason="Opt-in Firefox test")
def test_a_large_graph_folds_on_the_server(tmp_path, client_for):
    """Four hundred statements, served like any project: folded at first,
    walked by mouse, keys and search. The project is a labelled stand-in."""
    from playwright.sync_api import expect, sync_playwright

    import synthetic

    snapshot = synthetic.snapshot(400)
    (tmp_path / "mh.toml").write_text('name = "synthetic"\n')
    adapter = HarnessAdapter()
    address = "http://127.0.0.1:8768/"
    with (
        patch.object(adapter, "snapshot", return_value=snapshot),
        sync_playwright() as pw,
    ):
        client = client_for(create_app({"synthetic": tmp_path}, adapter))
        browser = pw.firefox.launch(executable_path=os.environ["MF_FIREFOX"])
        page = browser.new_page(viewport={"width": 1500, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def serve(route):
            r = route.request
            assert r.url.startswith(address)
            res = client.request(r.method, r.url, content=r.post_data_buffer)
            route.fulfill(
                status=res.status_code,
                body=res.content,
                content_type=res.headers["content-type"],
            )

        page.route("**/*", serve)
        page.goto(address + "#/synthetic/graph")
        cy = "window.graphUI.cy"
        page.wait_for_function(f"() => {cy} && {cy}.nodes().length > 0")
        # The project says what it is, in its own title.
        assert "Not mathematics" in snapshot["title"]
        total = len(snapshot["nodes"])
        count = page.locator(".cg-count")

        def shown():
            return page.evaluate(f"{cy}.nodes().length")

        def settle():
            page.wait_for_function(
                f"() => !{cy}.animated() && !{cy}.nodes().some((n) => n.animated())"
            )

        # Folded: a readable part around the goal, and the count says so.
        first = shown()
        assert 2 < first <= 70 < total
        expect(count).to_have_text(f"{first} of {total} statements shown")
        assert page.evaluate(f"{cy}.nodes('.goal').length") == 1
        # The picture takes the screen: no scrolling, and most of the height.
        frame = page.locator(".cg-canvas").bounding_box()
        assert frame["height"] > 600
        assert page.evaluate("document.getElementById('library').scrollHeight") <= 900

        # A double border marks a statement with more folded below. Enter unfolds it.
        folded = page.evaluate(f"{cy}.nodes('.folded').map((n) => n.id())")
        assert folded
        target = folded[0]
        # The reader's own Fit, not Cytoscape's behind the page: until the
        # reader moves the picture the page fits it again whenever Cytoscape
        # reports its frame, and a click measured before that misses the card.
        fit = page.get_by_role("button", name="Fit", exact=True)
        fit.click()
        settle()
        at = page.evaluate(f"{cy}.$id('{target}').renderedPosition()")
        box = page.locator(".cg-view").bounding_box()
        page.mouse.click(box["x"] + at["x"], box["y"] + at["y"])
        assert page.evaluate("window.graphUI.selected") == target
        unfold = page.locator(".cg-inspector .cg-fold")
        expect(unfold).to_contain_text("Unfold what it uses")
        expect(unfold).to_contain_text("folded")
        page.keyboard.press("Enter")
        settle()
        wider = shown()
        assert wider > first
        expect(count).to_have_text(f"{wider} of {total} statements shown")
        assert target not in page.evaluate(f"{cy}.nodes('.folded').map((n) => n.id())")
        expect(unfold).to_have_text("Fold what it uses")
        # The statement that was acted on stays in view.
        seen = page.evaluate(f"{cy}.extent()")
        here = page.evaluate(f"{cy}.$id('{target}').position()")
        assert (
            seen["x1"] < here["x"] < seen["x2"] and seen["y1"] < here["y"] < seen["y2"]
        )
        # Enter again folds it, and the picture is as it was.
        page.keyboard.press("Enter")
        settle()
        assert shown() == first
        # A double click does the same as Enter.
        page.evaluate(f"void {cy}.$id('{target}').emit('dbltap')")
        settle()
        assert shown() == wider

        # Walking left into a folded statement unfolds it on the way.
        inner = page.evaluate(f"{cy}.nodes('.folded').map((n) => n.id())")[0]
        fit.click()
        settle()
        at = page.evaluate(f"{cy}.$id('{inner}').renderedPosition()")
        page.mouse.click(box["x"] + at["x"], box["y"] + at["y"])
        assert page.evaluate("window.graphUI.selected") == inner
        before = shown()
        page.keyboard.press("ArrowLeft")
        settle()
        assert shown() > before
        assert page.evaluate("window.graphUI.selected") != inner

        # Search finds what is folded away and brings it into the picture.
        hidden = page.evaluate(
            f"(ids) => ids.filter((id) => {cy}.$id('claim:' + id).empty()"
            " && id.includes('-l'))[0]",
            [n["id"] for n in snapshot["nodes"] if n["on_route"]],
        )
        page.fill("#cg-search", hidden)
        page.keyboard.press("Enter")
        settle()
        assert page.evaluate("window.graphUI.selected") == "claim:" + hidden
        assert page.evaluate(f"{cy}.$id('claim:{hidden}').nonempty()")
        expect(page).to_have_url(address + "#/synthetic/graph/" + hidden)
        page.fill("#cg-search", "")

        # Fold returns to the goal. Unfold all shows every statement on the route.
        page.get_by_role("button", name="Fold", exact=True).click()
        assert shown() < first
        assert page.evaluate("window.graphUI.selected") is None
        page.get_by_role("button", name="Unfold all").click()
        on_route = shown()
        assert first < on_route <= total
        # What no goal rests on joins when asked for.
        off = page.get_by_role("button", name="Off route")
        if on_route < total:
            off.click()
            expect(off).to_have_attribute("aria-pressed", "true")
            assert shown() == total
            expect(count).to_have_text(f"{total} statements")
        # The whole graph is in view, as fills alone.
        expect(page.locator(".cg-view")).to_have_attribute("data-distance", "far")

        # The list twin holds every statement, folded or not.
        page.locator(".cg-views button", has_text="List").click()
        expect(page.locator(".cg-list tbody tr")).to_have_count(total)
        assert errors == []
        browser.close()
