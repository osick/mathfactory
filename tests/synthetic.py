"""A large synthetic project to try the cockpit at the scale of a long proof.

Nothing here is mathematics. Every title says so. It is a stand-in for the
tests alone: they serve it in place of a project's snapshot, and the product
does not contain it.

The shape follows a long modular proof: shared definitions, chapters made
of sections, lemmas inside a section that lead to its theorem, a chapter
theorem on the section theorems, and later chapters that use earlier ones.
"""

from __future__ import annotations

import random
from typing import Any

GOOD = ("reviewed", "verified", "definition", "cited")
AT = "2026-01-01T00:00:00Z"


def _check(kind: str, name: str) -> dict[str, Any]:
    return {
        "kind": kind,
        "verdict": "pass",
        "current": True,
        "by": "synthetic",
        "at": AT,
        "file": f"checks/{name}/{AT}-{kind}.md",
    }


def snapshot(statements: int = 3000, seed: int = 1) -> dict[str, Any]:
    """A MathHarness-shaped snapshot with about `statements` statements."""
    if not 20 <= statements <= 20000:
        raise ValueError("Choose between 20 and 20000 statements")
    rng = random.Random(seed)
    nodes: list[dict[str, Any]] = []
    solid: dict[str, bool] = {}

    def add(name, title, status, uses, kind="lemma"):
        lean = status in ("verified", "definition") and rng.random() < 0.7
        checks = []
        if status in ("reviewed", "verified", "cited"):
            checks.append(_check("review", name))
        if lean and status == "verified":
            checks.append(_check("lean", name))
        solid[name] = status in GOOD and all(solid[u] for u in uses)
        nodes.append(
            {
                "id": name,
                "title": "Synthetic · " + title,
                "kind": "definition" if status == "definition" else kind,
                "status": status,
                "status_text": status + (" (Lean)" if lean else ""),
                "how": "Lean" if lean and status == "verified" else "",
                "solid": solid[name],
                "statement": "A synthetic statement without mathematical content.",
                "proof": "" if status in ("definition", "open") else "Synthetic.",
                "uses": list(uses),
                "missing_uses": [],
                "notes": ["Synthetic data. Not mathematics."],
                "lean": [f"Synthetic.{name}"] if lean else [],
                "check": "",
                "bounds": "",
                "error": "",
                "file": f"blueprint/{name}.md",
                "checks": checks,
            }
        )
        return name

    basics = [
        add(f"def-{i:02d}", f"basic definition {i}", "definition", [])
        for i in range(1, max(4, statements // 250) + 1)
    ]
    chapters = max(2, round((statements / 16) ** 0.5))
    per_section = 9
    sections = max(2, round((statements - len(basics)) / chapters / per_section))

    def gap():
        """Mostly settled, with a few gaps, so that the lenses have something to show."""
        return rng.choices(["verified", "reviewed", "claimed", "open"], [70, 24, 4, 2])[
            0
        ]

    finished: list[str] = []
    for c in range(1, chapters + 1):
        results: list[str] = []
        for s in range(1, sections + 1):
            local = [
                add(
                    f"c{c:02d}-s{s:02d}-d{i}",
                    f"chapter {c} · section {s} · definition {i}",
                    "definition",
                    rng.sample(basics, 1),
                )
                for i in range(1, 3)
            ]
            lemmas: list[str] = []
            for i in range(1, per_section - 2):
                pool = local + lemmas[-4:]
                uses = set(rng.sample(pool, min(len(pool), rng.randint(1, 3))))
                # Now and then a section leans on an earlier result.
                if results and rng.random() < 0.15:
                    uses.add(rng.choice(results))
                if finished and rng.random() < 0.08:
                    uses.add(rng.choice(finished[-3:]))
                lemmas.append(
                    add(
                        f"c{c:02d}-s{s:02d}-l{i}",
                        f"chapter {c} · section {s} · lemma {i}",
                        gap(),
                        sorted(uses),
                    )
                )
            results.append(
                add(
                    f"c{c:02d}-s{s:02d}",
                    f"chapter {c} · theorem of section {s}",
                    gap(),
                    lemmas[-3:],
                    "proposition",
                )
            )
        earlier = rng.sample(finished, min(2, len(finished)))
        finished.append(
            add(
                f"c{c:02d}",
                f"theorem of chapter {c}",
                gap(),
                results + earlier,
                "theorem",
            )
        )
    goal = add("main", "main theorem", "open", finished[-4:], "theorem")
    # Everything the goal rests on, in the order in which it was stated.
    uses_of = {n["id"]: n["uses"] for n in nodes}
    rests, stack = {goal}, [goal]
    while stack:
        for used in uses_of[stack.pop()]:
            if used not in rests:
                rests.add(used)
                stack.append(used)
    route = [n["id"] for n in nodes if n["id"] in rests]
    used_by: dict[str, list[str]] = {n["id"]: [] for n in nodes}
    for n in nodes:
        for used in n["uses"]:
            used_by[used].append(n["id"])
    for n in nodes:
        n.update(
            weak=[],
            sections={},
            source="",
            used_by=used_by[n["id"]],
            on_route=n["id"] in rests,
            is_goal=n["id"] == goal,
        )
    return {
        "title": f"Synthetic project with {len(nodes)} statements. Not mathematics.",
        "name": "synthetic",
        "version": "synthetic",
        "generated_at": AT,
        "problem_frozen": True,
        "goal_reached": solid[goal],
        "problem": "# Synthetic project\n\nGenerated to try the cockpit at the scale "
        "of a long proof. Not mathematics.",
        "goals": [goal],
        "route": route,
        "journal": [],
        "next": [],
        "progress": {"solid": sum(solid[i] for i in route), "total": len(route)},
        "nodes": nodes,
    }
