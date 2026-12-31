"""pi as a program that MathHarness starts for a review (ADR 0025).

MathHarness hands over the review packet on the standard input and reads one
JSON object: the report, and what the run cost. blind.py writes this command
into the `mh.toml` of the copy in which the review runs.
"""

import argparse
import json
import signal
import sys
import threading
from pathlib import Path

from . import pi

SECONDS = 28 * 60  # MathHarness itself ends a review after 30 minutes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--program", required=True)
    parser.add_argument("--mh", required=True)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--extension")
    parser.add_argument("--model", required=True, help="with its provider in front")
    given = parser.parse_args()
    # Stop reaches this program, but not pi and what pi started: they run in
    # groups of their own. pi is told, and ends them.
    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    choice = pi.Choice(
        given.program,
        given.provider,
        given.model.removeprefix(given.provider + "/"),
        extension=Path(given.extension) if given.extension else None,
    )
    found = pi.referee(
        choice,
        sys.stdin.read(),
        mh=given.mh,
        folder=Path.cwd(),
        seconds=SECONDS,
        cancelled=stop.is_set,
    )
    failed = found.state != "complete"
    print(
        json.dumps(
            {
                # What a cut off or failed run said is no report.
                "result": "" if failed else found.text,
                "total_cost_usd": found.usd,
                "num_turns": found.turns,
                "modelUsage": {choice.name: {"costUSD": found.usd}},
                "is_error": failed,
                "subtype": found.reason or found.state,
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
