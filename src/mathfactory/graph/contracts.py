"""Graph contract v1. A projection: it can be deleted and rebuilt at any time."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

Value = Literal[
    "established",
    "partial",
    "missing",
    "stale",
    "disputed",
    "failed",
    "unknown",
    "not_applicable",
]
# "unsigned": a shared record whose adding commit is not signed by its author's
# listed key (ADR 0017). Its edge never counts.
Authority = Literal["harness", "external", "owner", "unsigned"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Blocker(Record):
    """One thing that keeps a facet from being established."""

    node: str
    facet: str
    value: Value
    reason: str


class Facet(Record):
    value: Value
    # The weakest value over this claim and everything it depends on. Only for
    # facets that close over proof dependencies.
    closed: Value | None = None
    reason: str
    scope: str | None = None
    # Edge ids that support the value. Empty when nothing supports it.
    path: list[str] = []
    frontier: list[Blocker] = []
    # Problems only: how many claims on the route to the goals are established.
    established: int | None = None
    applicable: int | None = None


class Level(Record):
    holds: bool
    missing: list[str]


class Node(Record):
    id: str
    type: Literal["problem", "claim", "artifact", "evidence", "activity"]
    kind: str
    title: str
    version: str | None = None
    attrs: dict[str, Any] = {}
    facets: dict[str, Facet] = {}
    levels: dict[str, Level] = {}


class Edge(Record):
    id: str
    type: str
    family: str
    authority: Authority
    source: str
    target: str
    # True only for a counting family minted by the authority the rules name.
    counts: bool
    attrs: dict[str, Any] = {}


class Problem(Record):
    """An error to display. The graph never resolves it in its own favour."""

    node: str | None
    code: str
    message: str


class Graph(Record):
    schema_version: Literal["mf/graph/1"] = "mf/graph/1"
    project: str
    revision: dict[str, Any]
    rules: dict[str, Any]
    nodes: list[Node]
    edges: list[Edge]
    errors: list[Problem] = []
