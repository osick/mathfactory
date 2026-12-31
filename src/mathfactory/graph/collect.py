"""Read the stores for one graph. Read-only: nothing here writes or runs a check."""

from .. import shared
from .build import Sources


def live(project: str, snapshot, *, folder=None) -> Sources:
    """A project as MathHarness reports it now and, when the folder is given,
    the records shared in it (ADR 0017)."""
    return Sources(
        project=project,
        snapshot=snapshot,
        shared=shared.read(folder, snapshot) if folder is not None else None,
    )
