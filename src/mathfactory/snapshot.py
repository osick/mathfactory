"""Contract v1 validates consumed fields without deriving evidence or dropping extras."""

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="allow", allow_inf_nan=False)


class Action(Record):
    action: str
    node: str
    why: str


class Check(Record):
    kind: str
    verdict: str
    current: bool
    by: str
    at: str
    body: str


class Node(Record):
    id: str = Field(min_length=1)
    title: str
    kind: str
    status: str
    status_text: str
    solid: bool
    statement: str
    proof: str
    sections: dict[str, str]
    uses: list[str]
    used_by: list[str]
    missing_uses: list[str]
    weak: list[str]
    notes: list[str]
    lean: list[str]
    source: str
    error: str
    bounds: str
    check: str
    is_goal: bool
    on_route: bool
    checks: list[Check]


class Entry(Record):
    id: str
    kind: str
    title: str
    body: str
    why: str
    reopen_if: str
    answer: str
    nodes: list[str]


class Progress(Record):
    solid: int
    total: int


class Snapshot(Record):
    title: str
    name: str
    problem: str
    version: str
    generated_at: str
    problem_frozen: bool
    goal_reached: bool
    nodes: list[Node]
    goals: list[str]
    route: list[str]
    journal: list[Entry]
    next: list[Action]
    progress: Progress

    @model_validator(mode="after")
    def unique_ids(self):
        if len({node.id for node in self.nodes}) != len(self.nodes):
            raise ValueError("Duplicate statement IDs")
        return self
