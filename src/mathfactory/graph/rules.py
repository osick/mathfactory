"""Rule table v2: who may mint an edge, which facets exist, what a level requires.

This table is data. Changing it changes derived state, so it carries a version
and every graph names the version it was derived with.
"""

from typing import Any

VERSION = "mf/graph-rules/2"

# Weakest first. Roll-up and closure take the weakest value. "not_applicable"
# is left out of every comparison.
VALUES = (
    "failed",
    "disputed",
    "stale",
    "missing",
    "unknown",
    "partial",
    "established",
)
NOT_APPLICABLE = "not_applicable"

# Only these edge families can support a facet. Lineage and inventory edges
# never count.
COUNTING = ("structure", "proof", "realization", "evidence")

# Edge type: (family, the one authority that may mint it).
EDGES = {
    "states": ("structure", "harness"),
    "decomposes_into": ("structure", "owner"),
    "depends_on": ("proof", "harness"),
    "proved_by": ("realization", "harness"),
    "formalized_by": ("realization", "harness"),
    "computed_by": ("realization", "harness"),
    "written_up_in": ("realization", "owner"),
    "published_as": ("realization", "external"),
    "examined_by": ("evidence", "harness"),
    "certified_by": ("evidence", "harness"),
    "rerun_by": ("evidence", "harness"),
    "assessed_by": ("evidence", "owner"),
    "attested_by": ("evidence", "owner"),
    "reviewed_by": ("evidence", "external"),
    "disseminated_by": ("evidence", "external"),
    "decided_by": ("evidence", "external"),
    "discovered_via": ("lineage", "owner"),
    "discussed_in": ("lineage", "owner"),
    "related_to": ("inventory", "owner"),
    "includes": ("inventory", "owner"),
}

# MathHarness check record kind: edge type.
CHECKS = {
    "review": "examined_by",
    "sign": "examined_by",
    "lean": "certified_by",
    "run": "rerun_by",
}

# Facet: label, owner of the facet, whether it closes over proof dependencies,
# and the evidence edge types that can support it.
FACETS = {
    "stated": ("Stated", "harness", True, ()),
    "proved": ("Proved", "harness", True, ("examined_by",)),
    "certified": ("Certified", "harness", True, ("certified_by",)),
    "aligned": ("Aligned", "harness", True, ("examined_by", "certified_by")),
    "computed": ("Computed", "harness", False, ("rerun_by",)),
    "attested": ("Attested", "owner", False, ("attested_by",)),
    "novelty": ("Novelty assessed", "owner", False, ("assessed_by",)),
    "reviewed": ("Reviewed", "external", False, ("reviewed_by",)),
    "disseminated": ("Disseminated", "external", False, ("disseminated_by",)),
    "published": ("Published", "external", False, ("decided_by", "published_as")),
}

# The value of "proved" for each MathHarness status. MathHarness decides.
PROVED = {
    "definition": NOT_APPLICABLE,
    "open": "missing",
    "claimed": "partial",
    "gap": "failed",
    "refuted": "failed",
    "reviewed": "established",
    "verified": "established",
    "cited": "established",
}

# Dimension of a shared record: (facet, edge type, may establish the facet).
# No record speaks about a facet that MathHarness owns.
DIMENSIONS = {
    "author_attestation": ("attested", "attested_by", True),
    "novelty": ("novelty", "assessed_by", True),
    "expert_review": ("reviewed", "reviewed_by", True),
    # A deposit or a venue decision is established by a Publication record,
    # which does not exist yet. Until then a reported outcome is partial.
    "dissemination": ("disseminated", "disseminated_by", False),
    "journal": ("published", "decided_by", False),
}

# What one evidence record says, as a facet value. A pending or withdrawn record
# supports nothing. It stays visible as a node.
OUTCOMES = {
    "pass": "established",
    "reported": "established",
    "recorded": "partial",
    "fail": "failed",
    "failed": "failed",
    "gap": "failed",
    "false": "failed",
    "disputed": "disputed",
    "pending": "missing",
    "unassessed": "missing",
    "withdrawn": "missing",
}

# Named levels: every listed facet must be established. For facets that close
# over dependencies the closed value is used. A first proposal (ADR 0014).
LEVELS = {
    "solved": ("stated", "proved"),
    "certified": ("stated", "proved", "certified"),
    "reviewed": ("stated", "proved", "reviewed"),
    "published": ("stated", "proved", "published"),
}


def weakest(values) -> Any:
    """The weakest of the given values, ignoring what is not applicable."""
    real = [v for v in values if v != NOT_APPLICABLE]
    return min(real, key=VALUES.index) if real else NOT_APPLICABLE


def summary():
    """The table as plain data, embedded in every graph."""
    return {
        "version": VERSION,
        "values": [*VALUES, NOT_APPLICABLE],
        "facets": [
            {"id": key, "label": label, "owner": owner, "closure": closure}
            for key, (label, owner, closure, _) in FACETS.items()
        ],
        "levels": {key: list(facets) for key, facets in LEVELS.items()},
        "edges": {
            key: {"family": family, "authority": authority}
            for key, (family, authority) in EDGES.items()
        },
    }
