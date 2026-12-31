"""Rule table v4 of the Workbench (ADR 0020): the state of each stage and its
one "Next here".

This table is data. Changing it changes what the Workbench shows, so it carries
a version and every Workbench names the version it was derived with. Nothing
here ranks work, estimates anything or uses a model.
"""

VERSION = "mf/workbench-rules/4"

# The stage states, in order.
STATES = ("later", "now", "done")

# Stage: (name, the one sentence the page shows under "How is this decided?").
STAGES = {
    "problem": (
        "Problem",
        "Done when the mathematician accepted the problem as written (mh problem accept). The text comes from PROBLEM.md; its headings and hints alone are not a problem yet.",
    ),
    "goal": (
        "Goal",
        "Done when mh.toml names a goal and the goal's statement uses other statements: its plan.",
    ),
    "experiment": (
        "Experiment",
        "Never done: computations, attempts and open questions stay open. They are evidence and ideas, never a proof.",
    ),
    "results": (
        "Results",
        "Done when the goal is proved, together with everything it uses, as MathHarness says. In progress when some statement on the plan is.",
    ),
    "certificates": (
        "Certificates",
        "Done when every statement on the plan that can have Lean has a Lean proof that passed, and every Lean definition on it was compared with the words. In progress when some do.",
    ),
    "reviews": (
        "Reviews",
        "Only a review by a person, recorded with its source and signed by its author's commit, counts. Done when the goal has one that found it correct, by a reviewer independent of the authors. A review by an agent is a check under Results.",
    ),
    "publication": (
        "Publication",
        "Any way of making a goal public counts, such as a preprint, a public repository or a web page, and so does a journal's acceptance. It is recorded and, signed by its author's commit. Done when every goal has one. A submission or a refusal is listed and changes no other stage. Math Factory never submits anything by itself.",
    ),
}

# The facet each statement's path shows, in order (graph rules mf/graph-rules/2).
PATH = (
    ("stated", "Stated"),
    ("proved", "Proved"),
    ("certified", "Lean"),
    ("aligned", "Matches words"),
    ("reviewed", "Reviewed"),
    ("published", "Published"),
)

# Facet values that mean "check this again" (rule N2).
BROKEN = ("failed", "stale")

# The facets rule N2 reads: what can be wrong with the mathematics. A journal
# that declines a paper has not found a gap.
CHECKED = ("stated", "proved", "certified", "aligned", "reviewed")

# The rules for "Next here": at most one per stage, from a named source.
NEXT = {
    "N1": "MathHarness's first suggestion, in its own words (mh next).",
    "N2": "A statement on the plan whose check failed or whose text changed "
    "after its check, the one nearest the goal. It comes before N1.",
    "N3": "The statement on the plan nearest the goal that is proved but has no "
    "Lean, or a Lean definition not yet compared with the words.",
    "N4": "An open question in the journal that waits for an answer, blocking "
    "ones first, then the oldest.",
    "N5": "What is missing: a written and accepted problem, a stated goal, a plan.",
}


def summary():
    """The table as plain data, embedded in every Workbench."""
    return {
        "version": VERSION,
        "stages": {key: rule for key, (_, rule) in STAGES.items()},
        "next": dict(NEXT),
        "path": [facet for facet, _ in PATH],
    }
