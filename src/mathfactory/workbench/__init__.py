"""The Workbench (ADR 0020): where a project stands, in seven stages.

A read-only view on the MathHarness snapshot and the research graph derived from
it. It adds no authority: every state is read from a record, and every "Next
here" names its source. Nothing here ranks work, calls a model or writes.
"""

from collections import deque
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from ..graph import Sources, research_graph
from ..graph.contracts import Graph
from ..graph.contracts import Node as GraphNode
from ..harness import asked
from ..records import standing, words
from . import rules

State = Literal["later", "now", "done"]
OK = ("established", "not_applicable")
# Facet values that say something was recorded, as opposed to nothing yet.
RECORDED = ("established", "partial", "disputed", "failed", "stale")


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Step(Record):
    facet: str
    label: str
    # For proved: the value over everything the statement uses. `own` is the
    # statement's own value, so a page can show "proved, but rests on …".
    value: str
    own: str
    reason: str


class Entry(Record):
    """A shared record as the page shows it (ADR 0017)."""

    id: str
    dimension: str
    outcome: str
    statements: list[str]
    scope: str
    source: str | None
    by: str
    role: str
    at: str
    file: str
    standing: str
    committed: bool


class Item(Record):
    ref: str
    kind: str
    title: str
    group: str
    on_plan: bool
    # Steps along proof dependencies from the nearest goal; None off the plan.
    distance: int | None = None
    path: list[Step] | None = None
    note: str = ""
    record: Entry | None = None


class Next(Record):
    rule: str
    ref: str
    text: str
    reason: str
    source: str


class Stage(Record):
    id: str
    name: str
    state: State
    count: str
    line: str = ""
    rule: str
    next: Next | None = None
    items: list[Item] = []


class Workbench(Record):
    schema_version: Literal["mf/workbench/1"] = "mf/workbench/1"
    project: str
    title: str
    problem: str
    rules: dict[str, Any]
    graph_rules: str
    stages: list[Stage]


def view(sources: Sources) -> Workbench:
    """The Workbench of one project, from the same sources as its graph."""
    return derive(dict(sources.snapshot), research_graph(sources))


def derive(snapshot, graph: Graph) -> Workbench:
    return _Derivation(snapshot, graph).workbench()


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


class _Derivation:
    def __init__(self, snapshot, graph: Graph):
        self.snapshot = snapshot
        self.graph = graph
        self.nodes = {n["id"]: n for n in snapshot["nodes"]}
        self.claims = {
            n.id[len("claim:") :]: n for n in graph.nodes if n.type == "claim"
        }
        problems = [n for n in graph.nodes if n.type == "problem"]
        self.problem = problems[0] if problems else None
        self.goals = [g for g in snapshot.get("goals", []) if g in self.nodes]
        self.plan = [r for r in snapshot.get("route", []) if r in self.nodes]
        self.distance = self._distances()

    # ---- helpers ----------------------------------------------------------

    def _distances(self) -> dict[str, int]:
        """Steps along `uses` from the nearest goal: the goal itself is 0."""
        found = {goal: 0 for goal in self.goals}
        todo = deque(self.goals)
        while todo:
            current = todo.popleft()
            for used in self.nodes[current].get("uses", []):
                if used in self.nodes and used not in found:
                    found[used] = found[current] + 1
                    todo.append(used)
        return found

    def order(self, ref: str):
        """Nearest the goal first, then by name: the same order every time."""
        return (self.distance.get(ref, len(self.nodes) + 1), ref)

    def facet(self, ref: str, name: str):
        claim = self.claims.get(ref)
        return claim.facets.get(name) if claim else None

    def value(self, ref: str, name: str, closed=False) -> str:
        item = self.facet(ref, name)
        if item is None:
            return "unknown"
        return (item.closed or item.value) if closed else item.value

    def problem_facet(self, name: str):
        return self.problem.facets.get(name) if self.problem else None

    def title(self, ref: str) -> str:
        node = self.nodes.get(ref)
        return (node["title"] or ref) if node else ref

    def path(self, ref: str) -> list[Step]:
        steps = []
        for name, label in rules.PATH:
            item = self.facet(ref, name)
            if item is None:
                continue
            closed = name == "proved"
            value = (item.closed or item.value) if closed else item.value
            reason = item.reason
            if closed and value not in OK and item.value in OK and item.frontier:
                names = ", ".join(
                    self.title(b.node[len("claim:") :]) for b in item.frontier
                )
                reason = f"Its own proof stands; it rests on {names}."
            steps.append(
                Step(
                    facet=name, label=label, value=value, own=item.value, reason=reason
                )
            )
        return steps

    def item(self, ref: str, group: str, *, kind=None, path=True, note="") -> Item:
        node = self.nodes[ref]
        return Item(
            ref=ref,
            kind=kind or node["kind"],
            title=self.title(ref),
            group=group,
            on_plan=ref in self.plan,
            distance=self.distance.get(ref),
            path=self.path(ref) if path else None,
            note=note,
        )

    def sorted_refs(self, refs):
        return sorted(refs, key=lambda r: (r not in self.plan, self.order(r)))

    def stage(self, key: str, state: State, count: str, **more) -> Stage:
        name, rule = rules.STAGES[key]
        return Stage(id=key, name=name, state=state, count=count, rule=rule, **more)

    def counted(self, name: str, word: str) -> str:
        item = self.problem_facet(name)
        if item is None or item.applicable is None:
            return "nothing yet"
        return f"{item.established} of {item.applicable} {word}"

    # ---- the stages -------------------------------------------------------

    def problem_stage(self) -> Stage:
        text = asked(self.snapshot.get("problem") or "")
        if not text:
            state: State = "later"
            count = "no problem text"
        elif self.snapshot.get("problem_frozen"):
            state, count = "done", "accepted"
        else:
            state, count = "now", "not yet accepted"
        following = None
        if state != "done":
            following = Next(
                rule="N5",
                ref="problem",
                text="Write the problem in PROBLEM.md"
                if not text
                else "Accept the problem as written",
                reason="The problem is the question and what counts as an answer."
                if not text
                else "MathHarness keeps the problem open to change until the "
                "mathematician accepts it with mh problem accept.",
                source="PROBLEM.md, mh status",
            )
        items = [
            Item(
                ref="problem",
                kind="problem",
                title=self.snapshot.get("title", "") or "Problem",
                group="problem",
                on_plan=True,
            )
        ]
        return self.stage("problem", state, count, next=following, items=items)

    def goal_stage(self) -> Stage:
        following = None
        planned = [g for g in self.goals if self.nodes[g].get("uses")]
        named = self.snapshot.get("goals") or []
        if not self.goals and named:
            # mh.toml names a goal (`mh init` writes "main") nobody stated yet.
            state: State = "later"
            count = "not stated yet"
            file = f"blueprint/{named[0]}.md"
            following = Next(
                rule="N5",
                ref=file,
                text=f"State the goal in {file}",
                reason="The goal is the statement that answers the problem.",
                source="mh.toml",
            )
        elif not self.goals:
            state = "later"
            count = "no goal"
            following = Next(
                rule="N5",
                ref="mh.toml",
                text="Name a goal in mh.toml",
                reason="The goal is the statement that answers the problem.",
                source="mh.toml",
            )
        elif not planned:
            state = "now"
            count = plural(len(self.goals), "goal") + " · no plan yet"
            goal = self.goals[0]
            following = Next(
                rule="N5",
                ref=goal,
                text=f"Write the plan of {self.title(goal)}",
                reason="A plan names the statements the goal uses.",
                source=self.nodes[goal].get("file") or "blueprint",
            )
        else:
            state = "done"
            count = (
                plural(len(self.goals), "goal")
                + " · plan of "
                + plural(len(self.plan), "statement")
            )
        items = [self.item(g, "goal") for g in self.goals] + [
            self.item(r, "plan")
            for r in self.sorted_refs(r for r in self.plan if r not in self.goals)
        ]
        return self.stage("goal", state, count, next=following, items=items)

    def experiment_stage(self) -> Stage:
        computations = self.sorted_refs(
            ref for ref, n in self.nodes.items() if n["kind"] == "computation"
        )
        questions = [
            e
            for e in self.snapshot.get("journal", [])
            if e["kind"] == "question" and e.get("open", True) and not e.get("answer")
        ]
        # Blocking questions first, then the oldest; an entry without a time last.
        questions.sort(key=lambda e: (not e.get("blocking"), e.get("at") or "~"))
        items = [
            self.item(ref, "computation", note=self.nodes[ref].get("bounds", ""))
            for ref in computations
        ]
        items += [
            Item(
                ref=e["id"],
                kind="question",
                title=e["title"],
                group="question",
                on_plan=False,
                note=e.get("body", ""),
            )
            for e in questions
        ]
        parts = [
            plural(len(computations), "computation") if computations else "",
            plural(len(questions), "open question") if questions else "",
        ]
        count = " · ".join(p for p in parts if p) or "nothing yet"
        following = None
        if questions:
            first = questions[0]
            following = Next(
                rule="N4",
                ref=first["id"],
                text="Answer: " + first["title"],
                reason="An open question in the journal waits for the mathematician.",
                source="journal/" + first["id"] + ".md",
            )
        state: State = "now" if items else "later"
        return self.stage("experiment", state, count, next=following, items=items)

    def results_stage(self) -> Stage:
        statements = [
            ref
            for ref in self.nodes
            if self.value(ref, "proved") != "not_applicable"
            and self.nodes[ref]["kind"] != "computation"
        ]
        items = [
            self.item(ref, self.result_group(ref))
            for ref in self.sorted_refs(statements)
        ]
        goal = self.problem_facet("proved")
        if goal is not None and goal.value == "established" and self.goals:
            state: State = "done"
        elif any(
            self.value(r, "proved", closed=True) == "established"
            for r in statements
            if r in self.plan
        ):
            state = "now"
        else:
            state = "later"
        unproved = [
            r
            for r in statements
            if r in self.plan and self.value(r, "proved") not in OK
        ]
        line = ""
        if state != "done" and unproved:
            line = (
                plural(len(unproved), "statement")
                + " on the plan "
                + ("is" if len(unproved) == 1 else "are")
                + " not proved yet."
            )
        following = self.broken() or self.suggested()
        return self.stage(
            "results",
            state,
            self.counted("proved", "proved"),
            line=line,
            next=following,
            items=items,
        )

    def result_group(self, ref: str) -> str:
        own = self.value(ref, "proved")
        closed = self.value(ref, "proved", closed=True)
        if own in ("failed", "disputed", "stale") or closed == "failed":
            return "check again"
        if closed == "established":
            return "proved"
        if own == "established":
            return "rests on something open"
        if own == "partial":
            return "partly"
        return "open"

    def broken(self) -> Next | None:
        """N2: a failed or stale check on the plan, nearest the goal."""
        found = []
        for ref in self.plan:
            for name in rules.CHECKED:
                item = self.facet(ref, name)
                if item is not None and item.value in rules.BROKEN:
                    found.append((self.order(ref), ref, name, item))
                    break
        if not found:
            return None
        _, ref, name, item = min(found, key=lambda f: f[0])
        return Next(
            rule="N2",
            ref=ref,
            text="Check again: " + self.title(ref),
            reason=item.reason,
            source=f"research graph, facet {name}",
        )

    def suggested(self) -> Next | None:
        """N1: MathHarness's first suggestion, in its own words."""
        for action in self.snapshot.get("next", []):
            ref = action["node"]
            title = self.title(ref) if ref else ""
            return Next(
                rule="N1",
                ref=ref,
                text=action["action"].capitalize() + (": " + title if title else ""),
                reason=action["why"],
                source="mh next",
            )
        return None

    def certificates_stage(self) -> Stage:
        refs = [
            ref
            for ref in self.nodes
            if self.value(ref, "certified") != "not_applicable"
        ]
        items = [
            self.item(r, self.certificate_group(r)) for r in self.sorted_refs(refs)
        ]
        on_plan = [r for r in refs if r in self.plan]
        groups = [self.certificate_group(r) for r in on_plan]
        if on_plan and all(g == "checked by Lean" for g in groups):
            state: State = "done"
        elif any(
            g in ("checked by Lean", "Lean, not compared with the words")
            for g in groups
        ):
            state = "now"
        else:
            state = "later"
        return self.stage(
            "certificates",
            state,
            self.counted("certified", "in Lean"),
            next=self.uncertified(on_plan),
            items=items,
        )

    def certificate_group(self, ref: str) -> str:
        lean = self.value(ref, "certified")
        aligned = self.value(ref, "aligned")
        if lean in rules.BROKEN or lean == "disputed":
            return "check again"
        if lean == "established":
            if aligned in OK:
                return "checked by Lean"
            return "Lean, not compared with the words"
        return "no Lean yet"

    def uncertified(self, on_plan) -> Next | None:
        """N3: nearest the goal, proved without Lean or Lean not compared."""
        for ref in sorted(on_plan, key=self.order):
            group = self.certificate_group(ref)
            # A definition has nothing to prove; it can still have Lean.
            if group == "no Lean yet" and self.value(ref, "proved") in OK:
                return Next(
                    rule="N3",
                    ref=ref,
                    text="Formalize in Lean: " + self.title(ref),
                    reason=self.facet(ref, "certified").reason,
                    source="research graph, facet certified",
                )
            if group == "Lean, not compared with the words":
                return Next(
                    rule="N3",
                    ref=ref,
                    text="Compare the Lean with the words: " + self.title(ref),
                    reason=self.facet(ref, "aligned").reason,
                    source="research graph, facet aligned",
                )
        return None

    def recorded_stage(
        self, key: str, facets, recorded, enough, word: str, results: Stage
    ) -> Stage:
        """Reviews and Publication: the statements with a record that counts,
        then the records themselves, also those that do not count yet."""
        refs = [
            ref
            for ref in self.nodes
            if any(self.value(ref, f) in recorded for f in facets)
        ]
        items = [self.item(r, "recorded") for r in self.sorted_refs(refs)]
        entries = [
            self.record_item(n)
            for n in self.graph.nodes
            if n.id.startswith("shared:") and n.attrs.get("facet") in facets
        ]
        # The newest first; what no longer stands last.
        entries.sort(
            key=lambda i: (i.group != "record past", i.record.at if i.record else ""),
            reverse=True,
        )
        items += entries
        if self.goals and all(
            any(self.value(g, f) in enough for f in facets) for g in self.goals
        ):
            state: State = "done"
        elif items:
            state = "now"
        else:
            state = "later"
        waiting = sum(i.group == "record waiting" for i in entries)
        parts = [
            f"{len(refs)} {word}" if refs else "",
            f"{waiting} not counting yet" if waiting else "",
        ]
        if not refs:
            # A submission or a refusal: the latest one that stands, in words.
            latest = next((i for i in entries if i.group == "record"), None)
            if latest is not None:
                parts.insert(0, latest.title.split(" · ")[0].lower())
        count = " · ".join(p for p in parts if p) or "nothing yet"
        line = ""
        if state == "later" and results.state != "done":
            line = "Starts when a result stands."
        return self.stage(key, state, count, line=line, items=items)

    def record_item(self, node: GraphNode) -> Item:
        a = node.attrs
        group, why = standing(a)
        names = list(a["statements"])
        return Item(
            ref=node.id,
            kind="record",
            title=words(node.kind, a["outcome"])
            + " · "
            + ", ".join(self.title(n) for n in names),
            group={
                "waiting": "record waiting",
                "counts": "record",
                "past": "record past",
            }[group],
            on_plan=any(n in self.plan for n in names),
            note=why,
            record=Entry(
                id=node.id[len("shared:") :],
                dimension=node.kind,
                standing=group,
                committed=bool(a["commit"]),
                statements=names,
                **{
                    k: a[k]
                    for k in ("outcome", "scope", "source", "by", "role", "at", "file")
                },
            ),
        )

    def workbench(self) -> Workbench:
        results = self.results_stage()
        stages = [
            self.problem_stage(),
            self.goal_stage(),
            self.experiment_stage(),
            results,
            self.certificates_stage(),
            self.recorded_stage(
                "reviews", ("reviewed",), RECORDED, OK, "reviewed", results
            ),
            # A refusal is a record, not a publication. The graph keeps a
            # reported posting or acceptance at partial until a Publication
            # record exists; for this stage it is what the rule asks.
            self.recorded_stage(
                "publication",
                ("disseminated", "published"),
                ("established", "partial", "stale"),
                ("established", "partial"),
                "published",
                results,
            ),
        ]
        return Workbench(
            project=self.graph.project,
            title=self.snapshot.get("title", ""),
            problem=self.snapshot.get("problem", ""),
            rules=rules.summary(),
            graph_rules=str(self.graph.rules.get("version", "")),
            stages=stages,
        )


__all__ = ["Workbench", "derive", "rules", "view"]
