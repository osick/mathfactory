"""The Workbench (ADR 0020): stage states and "Next here", read from records only.

Every project here is synthetic and labelled as such, except the pinned
examples, which run only with MF_MH set.
"""

import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from mathfactory.api import create_app
from mathfactory.graph import Sources, collect
from mathfactory.harness import HarnessAdapter
from mathfactory.workbench import rules, view
from test_graph import check, node, project

PROBLEM = "# Synthetic problem\n\n## What would count as an answer\n\nA proof.\n"


def snapshot(*nodes, goals=("T",), route=None, journal=(), next=(), **more):
    data = project(*nodes, goals=goals)
    data.update(
        problem=more.pop("problem", PROBLEM),
        route=list(route if route is not None else [n["id"] for n in nodes]),
        journal=list(journal),
        next=list(next),
        progress={"solid": 0, "total": 0},
        **more,
    )
    return data


def chain(**more):
    """A Lean definition, a Lean-verified lemma and a reviewed theorem without Lean."""
    return snapshot(
        node("D", "definition", lean=["Synthetic.D"], checks=[check("lean", name="D")]),
        node("L", "verified", ["D"], lean=["Synthetic.L"]),
        node("T", "reviewed", ["L"], kind="theorem"),
        **more,
    )


def bench(data, **more):
    return view(Sources(project="demo", snapshot=data, **more))


def stages(result):
    return {s.id: s for s in result.stages}


def question(name, at, *, blocking=False, answer="", open_=True):
    return {
        "id": name,
        "kind": "question",
        "title": "Synthetic question " + name,
        "at": at,
        "open": open_,
        "blocking": blocking,
        "body": "",
        "why": "",
        "reopen_if": "",
        "answer": answer,
        "nodes": [],
    }


def test_seven_stages_in_order_with_their_rules():
    result = bench(chain())
    assert [s.id for s in result.stages] == list(rules.STAGES)
    assert result.rules["version"] == rules.VERSION == "mf/workbench-rules/4"
    assert result.graph_rules == "mf/graph-rules/2"
    for stage in result.stages:
        assert stage.rule == rules.STAGES[stage.id][1]
        if stage.next is not None:
            assert stage.next.rule in rules.NEXT and stage.next.source


def test_states_follow_the_records():
    s = stages(bench(chain()))
    assert (s["problem"].state, s["problem"].count) == ("done", "accepted")
    assert s["goal"].state == "done"
    assert s["goal"].count == "1 goal · plan of 3 statements"
    assert [i.ref for i in s["goal"].items] == ["T", "L", "D"]
    # T is reviewed and everything it uses is proved: the goal is proved.
    assert (s["results"].state, s["results"].count) == ("done", "2 of 2 proved")
    assert s["results"].line == ""
    # L and D have Lean; T does not.
    assert s["certificates"].state == "now"
    assert s["certificates"].next.rule == "N3"
    assert s["certificates"].next.ref == "T"
    assert s["certificates"].next.text.startswith("Formalize in Lean")
    # Nothing a person reviewed or published: never claimed from a live project.
    for key in ("reviews", "publication"):
        assert (s[key].state, s[key].count, s[key].items) == (
            "later",
            "nothing yet",
            [],
        )
        assert s[key].line == ""
    assert s["experiment"].state == "later"


def test_a_statement_path_shows_proved_and_what_it_rests_on():
    data = snapshot(
        node("X", "open", kind="conjecture", solid=False),
        node("T", "reviewed", ["X"], kind="theorem", solid=False),
    )
    s = stages(bench(data))
    item = next(i for i in s["results"].items if i.ref == "T")
    proved = next(p for p in item.path if p.facet == "proved")
    assert (proved.own, proved.value) == ("established", "missing")
    assert proved.reason == "Its own proof stands; it rests on Synthetic X."
    assert [p.label for p in item.path] == [label for _, label in rules.PATH]
    assert item.group == "rests on something open"
    assert s["results"].state == "later"
    assert s["results"].line == "1 statement on the plan is not proved yet."
    assert s["reviews"].line == "Starts when a result stands."


def test_n1_is_mathharness_in_its_own_words():
    data = snapshot(
        node("X", "open", kind="conjecture", solid=False),
        node("T", "reviewed", ["X"], kind="theorem", solid=False),
        next=[{"action": "prove", "node": "X", "why": "Synthetic reason."}],
    )
    following = stages(bench(data))["results"].next
    assert following.model_dump() == {
        "rule": "N1",
        "ref": "X",
        "text": "Prove: Synthetic X",
        "reason": "Synthetic reason.",
        "source": "mh next",
    }


def test_n2_a_changed_statement_comes_before_mathharness():
    data = chain(next=[{"action": "prove", "node": "T", "why": "Synthetic."}])
    lemma = data["nodes"][1]
    lemma["checks"] = [check("lean", current=False, name="L")]
    following = stages(bench(data))["results"].next
    assert (following.rule, following.ref) == ("N2", "L")
    assert following.text == "Check again: Synthetic L"
    assert following.source == "research graph, facet certified"


def test_off_the_plan_never_gives_a_next_step():
    data = chain(route=["T", "L", "D"])
    data["nodes"].append(
        node(
            "Y", "verified", lean=["Synthetic.Y"], checks=[check("lean", current=False)]
        )
    )
    s = stages(bench(data))
    assert s["results"].next is None
    assert s["certificates"].next.ref == "T"
    off = next(i for i in s["certificates"].items if i.ref == "Y")
    assert (off.on_plan, off.distance, off.group) == (False, None, "check again")
    # Statements on the plan come first, nearest the goal first.
    assert [i.ref for i in s["certificates"].items] == ["T", "L", "D", "Y"]


def test_n3_a_lean_definition_needs_a_comparison_with_the_words():
    data = snapshot(
        node("D", "definition", lean=["Synthetic.D"], checks=[check("lean", name="D")]),
        node("T", "verified", ["D"], kind="theorem", lean=["Synthetic.T"]),
    )
    s = stages(bench(data))["certificates"]
    assert {i.ref: i.group for i in s.items} == {
        "T": "checked by Lean",
        "D": "Lean, not compared with the words",
    }
    assert s.state == "now"
    assert (s.next.rule, s.next.ref) == ("N3", "D")
    assert s.next.text == "Compare the Lean with the words: Synthetic D"
    assert s.next.source == "research graph, facet aligned"


def test_n4_open_questions_blocking_first_then_oldest():
    data = chain(
        journal=[
            question("late", "2026-01-03T00:00:00Z"),
            question("early", "2026-01-01T00:00:00Z"),
            question("blocks", "2026-01-05T00:00:00Z", blocking=True),
            question("answered", "2025-01-01T00:00:00Z", answer="Yes."),
            question("closed", "2025-01-01T00:00:00Z", open_=False),
            {**question("note", "2025-01-01T00:00:00Z"), "kind": "note"},
        ]
    )
    s = stages(bench(data))["experiment"]
    assert [i.ref for i in s.items] == ["blocks", "early", "late"]
    assert (s.next.rule, s.next.ref) == ("N4", "blocks")
    assert s.next.source == "journal/blocks.md"
    assert s.state == "now" and s.count == "3 open questions"


def test_computations_are_experiments_not_results():
    data = chain()
    data["nodes"].append(
        node("C", "verified", kind="computation", bounds="n <= 10", check="run")
    )
    s = stages(bench(data))
    assert [i.ref for i in s["experiment"].items] == ["C"]
    assert s["experiment"].items[0].note == "n <= 10"
    assert "C" not in [i.ref for i in s["results"].items]


def test_n5_says_what_is_missing():
    data = chain(problem_frozen=False)
    s = stages(bench(data))
    assert (s["problem"].state, s["problem"].next.rule) == ("now", "N5")
    assert s["problem"].next.text == "Accept the problem as written"

    # The template of a new project: headings and hints, no question yet.
    template = "# Title\n\n## The question\n\n<!-- In your own\nwords. -->\n"
    for blank, words in ((template, False), (template + "Is it?\n", True)):
        s = stages(bench(chain(problem_frozen=False, problem=blank)))["problem"]
        assert s.next.text.startswith("Accept" if words else "Write"), blank
        assert s.state == ("now" if words else "later")

    empty = snapshot(goals=(), route=[], problem="")
    empty["goal_reached"] = False
    s = stages(bench(empty))
    assert s["problem"].state == "later"
    assert s["problem"].next.text == "Write the problem in PROBLEM.md"
    assert (s["goal"].state, s["goal"].next.text) == ("later", "Name a goal in mh.toml")
    # `mh init` names the goal before anybody stated it.
    named = stages(bench(empty | {"goals": ["main"]}))["goal"]
    assert (named.state, named.count) == ("later", "not stated yet")
    assert named.next.text == "State the goal in blueprint/main.md"
    for key in ("experiment", "results", "certificates", "reviews", "publication"):
        assert s[key].state == "later", key
        assert s[key].items == []

    lonely = snapshot(node("T", "open", kind="theorem", solid=False))
    goal = stages(bench(lonely))["goal"]
    assert goal.state == "now"
    assert goal.next.text == "Write the plan of Synthetic T"
    assert goal.next.source == "blueprint/T.md"


def test_a_snapshot_without_route_or_journal_still_works():
    data = project(node("T", "reviewed", kind="theorem"))
    result = bench(data)
    s = stages(result)
    assert s["experiment"].items == []
    assert s["problem"].state == "later"
    assert s["goal"].state == "now"


def test_experiment_lists_computations_and_open_questions_only():
    data = chain(journal=[question("q1", "2026-01-01T00:00:00Z")])
    data["nodes"].append(
        node("C", "verified", kind="computation", bounds="n <= 10", check="run")
    )
    result = bench(data)
    s = stages(result)["experiment"]
    assert [(i.kind, i.group) for i in s.items] == [
        ("computation", "computation"),
        ("question", "question"),
    ]
    assert s.count == "1 computation · 1 open question"
    kinds = {i.kind for stage in result.stages for i in stage.items}
    assert not kinds & {"attempt", "review request"}
    # A graph that held an activity of the laboratory shows none of it.
    with pytest.raises(TypeError):
        bench(data, attempts=[])
    import mathfactory.workbench as module

    assert not {"attempt_item", "request_item"} & set(vars(module))


def test_api_serves_the_workbench_read_only(tmp_path, client_for):
    (tmp_path / "mh.toml").write_text('name="demo"\n')
    adapter = HarnessAdapter()
    with patch.object(adapter, "snapshot", return_value=chain()):
        client = client_for(create_app({"demo": tmp_path}, adapter))
        body = client.get("/api/projects/demo/workbench").json()
        expected = json.loads(bench(chain()).model_dump_json())
        assert body == {**expected, "project": "demo"}
        assert body["schema_version"] == "mf/workbench/1"
        assert client.get("/api/projects/other/workbench").status_code == 404
        for method in (client.post, client.put, client.patch, client.delete):
            assert method("/api/projects/demo/workbench").status_code == 405


EXAMPLES = {"erdos": "MF_ERDOS", "five": "MF_FIVE"}


@pytest.mark.skipif("MF_MH" not in os.environ, reason="MathHarness example not set")
@pytest.mark.parametrize("name", EXAMPLES)
def test_the_pinned_examples(name):
    path = Path(os.environ[EXAMPLES[name]])
    data = HarnessAdapter(os.environ["MF_MH"]).snapshot(path)
    s = stages(view(collect.live(name, data)))
    assert [s[k].state for k in rules.STAGES] == [
        "done",
        "done",
        "now",
        "now",
        "now",
        "later",
        "later",
    ]
    # MathHarness's own first suggestion, word for word.
    assert s["results"].next.rule == "N1"
    assert s["results"].next.reason == data["next"][0]["why"]
    assert s["certificates"].next.rule == "N3"
    assert s["experiment"].next.rule == "N4"
    # Nothing the Workbench writes itself names a score or a confidence. The
    # reasons are the sources' own words and are left out here.
    own = [
        [st.rule, st.count, st.line, st.next.text if st.next else ""]
        for st in s.values()
    ]
    text = json.dumps(own).lower()
    for word in ("confidence", "score", "likely", "probab"):
        assert word not in text
