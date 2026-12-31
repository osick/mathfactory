"""One research graph with derived state. A read-only, rebuildable projection.

The graph adds no authority. MathHarness stays authoritative for mathematical
status. Nothing here calls a model, writes a store or changes a project.
"""

from .build import Sources, build
from .contracts import Graph
from .derive import derive


def research_graph(sources: Sources) -> Graph:
    """Project the sources into one graph and derive the state of every claim."""
    return derive(build(sources))


__all__ = ["Graph", "Sources", "build", "derive", "research_graph"]
