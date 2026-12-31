"""Project the existing stores into typed nodes and edges. Pure: no IO, no state.

Every edge is minted here from a named kind of source record, with the
authority that kind of record carries. An agent has no way to add an edge:
nothing but MathHarness and the shared records is read.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from . import rules
from .contracts import Edge, Graph, Node, Problem


@dataclass(frozen=True)
class Sources:
    """What one graph is built from. Collected elsewhere, never fetched here."""

    project: str
    # A MathHarness snapshot: the only source of mathematical status.
    snapshot: Mapping[str, Any]
    # Records shared through the project repository, as shared.read gives them.
    shared: Mapping[str, Any] | None = None


class Builder:
    def __init__(self, project: str):
        self.project = project
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: dict[str, dict[str, Any]] = {}
        self.errors: list[Problem] = []

    def error(self, node, code, message):
        self.errors.append(Problem(node=node, code=code, message=message))

    def node(self, key, type_, kind, title, version=None, **attrs):
        item = self.nodes.setdefault(
            key, {"id": key, "type": type_, "kind": kind, "title": title, "attrs": {}}
        )
        if version:
            item["version"] = version
        item["attrs"].update(attrs)
        return key

    def edge(self, type_, source, target, authority=None, **attrs):
        if type_ not in rules.EDGES:
            self.error(source, "unknown_edge_type", f"Unknown edge type {type_}")
            return
        if source not in self.nodes or target not in self.nodes:
            self.error(
                source if source in self.nodes else None,
                "dangling_edge",
                f"{type_} names a node that is not in the graph: {source} to {target}",
            )
            return
        family, minted_by = rules.EDGES[type_]
        authority = authority or minted_by
        key = f"{type_}:{source}>{target}"
        if authority != minted_by:
            key = f"{authority}:{key}"
        self.edges[key] = {
            "id": key,
            "type": type_,
            "family": family,
            "authority": authority,
            "source": source,
            "target": target,
            "counts": family in rules.COUNTING and authority == minted_by,
            "attrs": attrs,
        }


def claim_id(name):
    return "claim:" + name


def snapshot(b: Builder, snap):
    problem = b.node(
        "problem:" + b.project,
        "problem",
        "project",
        snap.get("title") or b.project,
        name=snap.get("name"),
        frozen=snap.get("problem_frozen"),
        goal_reached=snap.get("goal_reached"),
        progress=snap.get("progress"),
    )
    nodes = {n["id"]: n for n in snap["nodes"]}
    for name, n in nodes.items():
        b.node(
            claim_id(name),
            "claim",
            n.get("kind") or "",
            n.get("title") or name,
            status=n.get("status"),
            status_text=n.get("status_text"),
            solid=n.get("solid"),
            how=n.get("how") or "",
            is_goal=name in snap.get("goals", []),
            on_route=n.get("on_route"),
            bounds=n.get("bounds") or "",
            notes=list(n.get("notes") or []),
            missing_uses=list(n.get("missing_uses") or []),
            lean=list(n.get("lean") or []),
            command=n.get("check") or "",
            error=n.get("error") or "",
            has_statement=bool((n.get("statement") or "").strip()),
        )
    for name in snap.get("goals", []):
        if name in nodes:
            b.edge("states", problem, claim_id(name))
        else:
            b.error(problem, "unknown_goal", f"The goal {name} is not a statement")
    for name, n in nodes.items():
        me = claim_id(name)
        for used in n.get("uses") or []:
            if used in nodes:
                b.edge("depends_on", me, claim_id(used))
        if n.get("file") and (n.get("proof") or "").strip():
            b.edge(
                "proved_by",
                me,
                b.node("artifact:" + n["file"], "artifact", "blueprint", n["file"]),
            )
        for decl in n.get("lean") or []:
            b.edge(
                "formalized_by",
                me,
                b.node("lean:" + decl, "artifact", "lean_declaration", decl),
            )
        if n.get("check"):
            b.edge(
                "computed_by",
                me,
                b.node(
                    "command:" + name,
                    "artifact",
                    "computation",
                    n["check"],
                    bounds=n.get("bounds") or "",
                ),
            )
        for index, check in enumerate(n.get("checks") or []):
            kind = check.get("kind")
            if kind not in rules.CHECKS:
                b.error(me, "unknown_check", f"Unknown MathHarness check kind {kind}")
                continue
            evidence = b.node(
                "check:" + (check.get("file") or f"{name}/{index}"),
                "evidence",
                kind,
                f"{kind}: {check.get('verdict')}",
                outcome=check.get("verdict"),
                current=bool(check.get("current")),
                by=check.get("by"),
                at=check.get("at") or "",
            )
            b.edge(rules.CHECKS[kind], me, evidence)


def shared(b: Builder, src: Sources):
    """Shared records (ADR 0017). Only a signed record mints its edge; an
    unsigned one stays visible on an edge that never counts."""
    if not src.shared:
        return
    for problem in src.shared["errors"]:
        b.error(
            None, "invalid_shared_record", f"{problem['file']}: {problem['message']}"
        )
    for entry in src.shared["records"]:
        record = entry["record"]
        facet, edge, _ = rules.DIMENSIONS[record["dimension"]]
        evidence = b.node(
            "shared:" + entry["id"],
            "evidence",
            record["dimension"],
            f"{record['dimension']}: {record['outcome']}",
            entry["id"],
            facet=facet,
            outcome=record["outcome"],
            applicability=entry["applicability"],
            current=entry["applicability"] == "matching",
            statements=[s["statement"] for s in record["subjects"]],
            scope=record["scope"],
            independent=record["independent"],
            source=record["source"],
            at=record["at"],
            by=record["by"],
            role=record["role"],
            signed=entry["signed"],
            signer=entry["signer"],
            file=entry["file"],
            commit=entry["commit"],
        )
        for item in record["subjects"]:
            claim = claim_id(item["statement"])
            if claim in b.nodes:
                b.edge(edge, claim, evidence, None if entry["signed"] else "unsigned")


def build(src: Sources) -> Graph:
    b = Builder(src.project)
    snapshot(b, src.snapshot)
    shared(b, src)
    # Everything belongs to the problem, also what nothing else points at.
    reached = {e["target"] for e in b.edges.values()}
    problem = "problem:" + src.project
    for key in sorted(b.nodes.keys() - reached - {problem}):
        if b.nodes[key]["type"] != "claim":
            b.edge("includes", problem, key)
    snap = src.snapshot
    revision: dict[str, Any] = {
        "kind": "live",
        "generated_at": snap.get("generated_at"),
        "harness_version": snap.get("version"),
        # With a shared records folder, a facet without a record is missing,
        # not unknown.
        "shared": bool(src.shared and src.shared["present"]),
    }
    return Graph(
        project=src.project,
        revision=revision,
        rules=rules.summary(),
        nodes=[Node(**b.nodes[key]) for key in sorted(b.nodes)],
        edges=[Edge(**b.edges[key]) for key in sorted(b.edges)],
        errors=b.errors,
    )
