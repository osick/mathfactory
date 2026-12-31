"""Derive the state of every claim and problem from the graph. Pure and deterministic.

State is a set of independent facets. A facet that MathHarness owns takes its
value from what MathHarness reports. The graph recomputes only the closure over
proof dependencies and compares it with MathHarness. A difference is reported
as an error and never resolved in favour of the graph.
"""

from collections import defaultdict

from . import rules
from .contracts import Blocker, Facet, Graph, Level, Node, Problem, Value

FRONTIER = 12
OK = ("established", rules.NOT_APPLICABLE)


class State:
    def __init__(self, graph: Graph):
        self.graph = graph
        self.nodes = {n.id: n for n in graph.nodes}
        self.out = defaultdict(list)
        for edge in graph.edges:
            # An edge that does not count is invisible to the derivation.
            if edge.counts:
                self.out[edge.source, edge.type].append(edge)
        self.claims = [n for n in graph.nodes if n.type == "claim"]
        self.deps = {
            c.id: [e.target for e in self.out[c.id, "depends_on"]] for c in self.claims
        }
        self.shared = bool(graph.revision.get("shared"))
        self.errors = list(graph.errors)
        self.cyclic = self.circular()

    def circular(self):
        """Claims that are part of, or rest on, a circular argument."""
        waiting = {c: set(d) for c, d in self.deps.items()}
        done: set[str] = set()
        while True:
            ready = sorted(c for c, d in waiting.items() if d <= done)
            if not ready:
                return set(waiting)
            for c in ready:
                done.add(c)
                del waiting[c]

    def evidence(self, claim, facet):
        """Supporting records for a facet: (edge path, evidence node), also via a manuscript."""
        types = rules.FACETS[facet][3]
        starts = [((), claim)] + [
            ((e.id,), e.target) for e in self.out[claim, "written_up_in"]
        ]
        found = []
        for prefix, origin in starts:
            for kind in types:
                for edge in self.out[origin, kind]:
                    node = self.nodes[edge.target]
                    if node.type != "evidence":
                        continue
                    if node.attrs.get("facet", facet) == facet:
                        found.append(((*prefix, edge.id), node))
        return found

    def settle(self, found):
        """One value from several records: the latest current record decides."""
        live = [f for f in found if f[1].attrs.get("applicability") != "superseded"]
        current = [f for f in live if f[1].attrs.get("current", True)]
        if not live:
            return "missing", None
        deciding = max(
            current or live, key=lambda f: (f[1].attrs.get("at", ""), f[1].id)
        )
        if not current:
            return "stale", deciding
        outcome = deciding[1].attrs.get("outcome")
        return rules.OUTCOMES.get(outcome, "unknown"), deciding

    def withheld(self, claim: Node):
        """MathHarness reports a good status and still does not let it stand alone."""
        a = claim.attrs
        return (
            a["status"] in ("reviewed", "verified", "cited", "definition")
            and a["solid"] is False
            and not a["missing_uses"]
            and claim.id not in self.cyclic
            and all(self.nodes[d].attrs["solid"] for d in self.deps[claim.id])
        )


def facet(value, reason, deciding=None, **more):
    return Facet(
        value=value, reason=reason, path=list(deciding[0]) if deciding else [], **more
    )


def machine(state: State, claim: Node, kind, named, what):
    """A machine check of one kind, as far as MathHarness reports it."""
    a = claim.attrs
    found = state.evidence(claim.id, kind)
    value, deciding = state.settle(found)
    if not named:
        return None
    # MathHarness does not gate a definition on its Lean check, so its record
    # decides. For every other statement MathHarness must confirm the check.
    confirmed = a["status"] in ("verified", "definition") or (
        a["status"] == "reviewed" and not state.withheld(claim)
    )
    if confirmed and value == "established":
        return facet(
            value,
            f"MathHarness reports a passing {what} for the present text.",
            deciding,
        )
    if value == "established":
        return facet(
            "partial",
            f"A {what} of the present text passed. MathHarness does not report "
            "the statement as machine-checked for the present sources.",
            deciding,
        )
    reasons = {
        "failed": f"The latest {what} of the present text fails.",
        "stale": f"The statement changed since its last {what}.",
        "missing": f"No {what} is recorded.",
    }
    return facet(
        value, reasons.get(value, f"The {what} has an unknown verdict."), deciding
    )


def local(state: State, claim: Node) -> dict[str, Facet]:
    a = claim.attrs
    status = a["status"]
    notes = " ".join(a["notes"])
    out = {}

    if a["error"]:
        out["stated"] = facet("failed", "MathHarness cannot read it: " + a["error"])
    elif a["has_statement"]:
        out["stated"] = facet(
            "established", "An exact statement in the present project text."
        )
    else:
        out["stated"] = facet("missing", "The statement has no text.")

    value = rules.PROVED.get(status, "unknown")
    reviews = state.evidence(claim.id, "proved")
    harness = [f for f in reviews if f[1].kind in ("review", "sign")]
    seen, deciding = state.settle(harness)
    reason = f"MathHarness status: {a['status_text'] or status}."
    if status == "claimed" and seen == "stale":
        value, reason = "stale", "The text changed since its last review."
    elif status == "cited" and seen != "established":
        value, reason = "partial", "Nobody has compared it with its source yet."
    elif status in ("reviewed", "cited") and state.withheld(claim):
        value = "partial"
        reason = notes or "MathHarness does not let this review stand alone."
    elif status in ("reviewed", "verified") and seen != "established":
        state.errors.append(
            Problem(
                node=claim.id,
                code="status_without_record",
                message=f"MathHarness reports {status}, but the snapshot has no "
                "current passing review record.",
            )
        )
    elif value == "unknown":
        state.errors.append(
            Problem(
                node=claim.id,
                code="unknown_status",
                message=f"Unknown MathHarness status {status}",
            )
        )
    out["proved"] = facet(value, reason, deciding if value in OK else None)

    lean = machine(state, claim, "certified", bool(a["lean"]), "Lean check")
    if lean is None:
        lean = (
            facet(rules.NOT_APPLICABLE, "A definition without a Lean declaration.")
            if status == "definition"
            else facet("missing", "No Lean declaration is named.")
        )
    out["certified"] = lean

    if not a["lean"]:
        out["aligned"] = facet(rules.NOT_APPLICABLE, "There is no Lean declaration.")
    elif status == "definition":
        out["aligned"] = facet(
            "unknown",
            "MathHarness keeps no record that the Lean definition was compared "
            "with the words.",
        )
    elif status == "verified" and a["how"] == "Lean":
        out["aligned"] = facet(
            "established",
            "The reviewer compared the Lean statement with the words.",
            deciding,
        )
    else:
        out["aligned"] = facet(
            "missing",
            "MathHarness does not report that the Lean statement was compared "
            "with the words.",
        )

    run = machine(
        state, claim, "computed", bool(a["command"]), "re-run of the computation"
    )
    if run is not None:
        run.scope = a["bounds"] or None
    else:
        run = facet(rules.NOT_APPLICABLE, "No computation is named.")
    out["computed"] = run

    for name in ("attested", "novelty", "reviewed", "disseminated", "published"):
        out[name] = recorded(state, claim, name)

    return out


def recorded(state: State, claim: Node, name) -> Facet:
    """A facet that only shared records and external evidence can support."""
    label = rules.FACETS[name][0].lower()
    found = state.evidence(claim.id, name)
    published = [
        ((e.id,), state.nodes[e.target]) for e in state.out[claim.id, "published_as"]
    ]
    if name == "published" and published:
        return facet("established", "Connected to a published artifact.", published[0])
    found = [f for f in found if f[1].type == "evidence"]
    if not found:
        if state.shared:
            return facet("missing", f"No signed record for {label} in the project.")
        return facet("unknown", "This project has no records yet.")
    value, deciding = state.settle(found)
    node = deciding[1]
    scope = node.attrs.get("scope")
    if value == "stale":
        reason = "The record is bound to an earlier version."
    elif value == "missing":
        reason = f"The latest record is {node.attrs.get('outcome')}."
    elif value in ("failed", "disputed"):
        reason = f"The latest record reports it as {value}."
    elif name in ("disseminated", "published"):
        value = "partial"
        reason = (
            "An outcome is recorded. A Publication record, which does not exist "
            "yet, is needed to establish it."
        )
    elif name == "reviewed" and node.attrs.get("independent") is not True:
        value, reason = "partial", "A report is recorded. Its independence is not."
    else:
        # Only a signed record is on an edge that counts.
        reason = (
            f"A current record by {node.attrs['by']}, signed with the key listed "
            "for them, is in the project's shared records."
        )
    return facet(value, reason, deciding, scope=scope)


def close(state: State, facets):
    """Closure over proof dependencies, in dependency order."""
    closing = [name for name, rule in rules.FACETS.items() if rule[2]]
    order, waiting = [], {c: set(d) for c, d in state.deps.items()}
    done: set[str] = set()
    while waiting:
        ready = sorted(c for c, d in waiting.items() if d <= done)
        if not ready:
            break
        for c in ready:
            done.add(c)
            del waiting[c]
            order.append(c)
    for claim in order:
        gaps = state.nodes[claim].attrs["missing_uses"]
        for name in closing:
            mine = facets[claim][name]
            values = [mine.value] + [facets[d][name].closed for d in state.deps[claim]]
            mine.closed = rules.weakest([*values, *(["missing"] if gaps else [])])
            if mine.value not in OK:
                mine.frontier = [
                    Blocker(
                        node=claim, facet=name, value=mine.value, reason=mine.reason
                    )
                ]
            elif mine.closed not in OK:
                mine.frontier = blockers(state, facets, claim, name)
            if gaps and mine.closed not in OK and len(mine.frontier) < FRONTIER:
                mine.frontier.append(
                    Blocker(
                        node=claim,
                        facet=name,
                        value="missing",
                        reason="It uses statements that do not exist: "
                        + ", ".join(gaps),
                    )
                )
    for claim in sorted(waiting):
        for name in closing:
            mine = facets[claim][name]
            mine.closed = "failed"
            mine.frontier = [
                Blocker(
                    node=claim,
                    facet=name,
                    value="failed",
                    reason="It is part of, or rests on, a circular argument.",
                )
            ]
    for claim, mine in facets.items():
        for name, item in mine.items():
            if name not in closing and item.value not in OK:
                item.frontier = [
                    Blocker(
                        node=claim, facet=name, value=item.value, reason=item.reason
                    )
                ]


def blockers(state: State, facets, claim, name):
    """The nearest claims below this one whose own value blocks the closure."""
    found: list[Blocker] = []
    seen, level = {claim}, [claim]
    while level and len(found) < FRONTIER:
        following = []
        for current in level:
            for dep in sorted(state.deps[current]):
                if dep in seen:
                    continue
                seen.add(dep)
                item = facets[dep][name]
                if item.value not in OK:
                    found.append(
                        Blocker(
                            node=dep, facet=name, value=item.value, reason=item.reason
                        )
                    )
                elif item.closed not in OK:
                    following.append(dep)
        level = following
    return found[:FRONTIER]


def level(values):
    return {
        key: Level(
            holds=all(values[f] == "established" for f in required),
            missing=[f for f in required if values[f] != "established"],
        )
        for key, required in rules.LEVELS.items()
    }


def effective(mine):
    return {name: item.closed or item.value for name, item in mine.items()}


def problem(state: State, node: Node, facets):
    goals = [e.target for e in state.out[node.id, "states"]]
    route, todo = set(), list(goals)
    while todo:
        current = todo.pop()
        if current not in route:
            route.add(current)
            todo.extend(state.deps[current])
    out = {}
    for name in rules.FACETS:
        values = [effective(facets[g])[name] for g in goals]
        value: Value = rules.weakest(values) if goals else "unknown"
        reason = f"The weakest value over {len(goals)} goal statement(s)."
        if not goals:
            reason = "The problem names no goal statement."
        elif (
            name == "stated" and value == "established" and not node.attrs.get("frozen")
        ):
            value, reason = "partial", "The problem text is not frozen."
        frontier = []
        for goal in goals:
            for item in facets[goal][name].frontier:
                if item not in frontier:
                    frontier.append(item)
        local_values = [facets[c][name].value for c in sorted(route)]
        out[name] = Facet(
            value=value,
            reason=reason,
            path=[e.id for e in state.out[node.id, "states"]],
            frontier=frontier[:FRONTIER],
            established=local_values.count("established"),
            applicable=len(local_values) - local_values.count(rules.NOT_APPLICABLE),
        )
    return out, goals


def derive(graph: Graph) -> Graph:
    state = State(graph)
    facets = {c.id: local(state, c) for c in state.claims}
    close(state, facets)
    nodes = []
    solid = {}
    for node in graph.nodes:
        if node.type == "claim":
            mine = facets[node.id]
            solid[node.id] = mine["proved"].closed in OK
            if (
                node.attrs["solid"] is not None
                and solid[node.id] != node.attrs["solid"]
            ):
                state.errors.append(
                    Problem(
                        node=node.id,
                        code="closure_mismatch",
                        message="The graph derives "
                        + ("a closed" if solid[node.id] else "an open")
                        + " proof. MathHarness reports solid="
                        + str(node.attrs["solid"]).lower()
                        + ". MathHarness is authoritative.",
                    )
                )
            node = node.model_copy(
                update={"facets": mine, "levels": level(effective(mine))}
            )
        nodes.append(node)
    for index, node in enumerate(nodes):
        if node.type != "problem":
            continue
        mine, goals = problem(state, node, facets)
        reached = node.attrs.get("goal_reached")
        if reached is not None and reached != any(solid[g] for g in goals):
            state.errors.append(
                Problem(
                    node=node.id,
                    code="goal_mismatch",
                    message="The graph and MathHarness disagree on whether a goal "
                    "is reached. MathHarness is authoritative.",
                )
            )
        nodes[index] = node.model_copy(
            update={
                "facets": mine,
                "levels": level({k: v.value for k, v in mine.items()}),
            }
        )
    return graph.model_copy(update={"nodes": nodes, "errors": state.errors})
