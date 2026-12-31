"""One product: what a person recorded keeps its identity, and nothing of
the laboratory comes back.

The hashes below were computed once, on 29 December 2026, before the
laboratory left Math Factory. They must never change: records in people's
projects were made with them.
"""

import re
import subprocess
import tomllib
from pathlib import Path

import pytest

from mathfactory.basics import digest, encode
from mathfactory.work import project_work


def test_hash_and_encoding_are_what_records_were_made_with():
    assert (
        digest(b"abc")
        == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )
    assert (
        encode({"b": 1, "a": [1.5, "é", None]}) == b'{"a":[1.5,"\\u00e9",null],"b":1}'
    )


def test_a_work_item_keeps_its_id():
    # A stand-in: one statement and one suggestion, not a real project.
    snapshot = {
        "name": "demo",
        "goals": ["T"],
        "nodes": [
            {
                "id": "T",
                "title": "Theorem",
                "kind": "theorem",
                "status_text": "open",
                "checks": [],
            }
        ],
        "next": [{"node": "T", "action": "prove", "why": "It is the goal."}],
    }
    work = project_work("demo", snapshot)
    assert work["trackable"] == {
        "T": {
            "item": "cff0ea795668f59e5699a1a198ba29ac10e8cf8bd5787a65cfe1f386a02d6632",
            "expected": "2144e52b8e1a7adc20384b69534676e690f5576e2c1a5507f6dd976b1922dfd7",
            "version": "0c6cfe9ea23f0812333dc6d28239e029cb18fdd35e87aae41847d8b5e3337f8e",
        }
    }
    assert [
        (i["id"], i["kind"], i["expected"], i["version"]) for i in work["items"]
    ] == [
        (
            "a55cce894eddb43f0d0b6dabba01e8da9d59de0ba74651d1c36611f885167686",
            "suggestion",
            "2426e506f85731c6301780fcb57a9c39797e521b257a2d214e0ac721efb18f2e",
            "37c94bb6b8d90d5d0e3ac09a4ef31bd19136d733dc73bc9f456b6c8b97514488",
        )
    ]


# --- Nothing of the laboratory is left ---------------------------------------
#
# The laboratory (local workers, the registry, the three launcher scripts) lives
# in a repository of its own since 29 December 2026 (ADR 0029). These tests
# fail when one of its names comes back into the product.

ROOT = Path(__file__).parents[1]
SRC = ROOT / "src/mathfactory"
VENDORED = {"katex", "codemirror", "cytoscape", "markdown-it"}


def product_files(scope):
    """The product's own text files: all of them, the Python files or the page."""
    for path in sorted(SRC.rglob("*")):
        parts = path.relative_to(SRC).parts
        if (
            not path.is_file()
            or path.suffix not in {".py", ".js", ".html", ".css"}
            or VENDORED & set(parts)
        ):
            continue
        if scope == "python" and path.suffix != ".py":
            continue
        if scope == "page" and parts[0] != "static":
            continue
        yield path


def lit(*words):
    return [re.escape(word) for word in words]


# Group: where to look, and what must not be found there (regular expressions).
GONE = {
    "entrances": (
        "python",
        lit(
            "launch.sh",
            "agents.sh",
            "registry.sh",
            "--graph-demo",
            "inspect-record",
            "mathfactory.offline",
            "python -m mathfactory.agents",
            "python -m mathfactory.registry",
        ),
    ),
    "page": (
        "page",
        lit(
            "launch.sh",
            "agents.sh",
            "registry.sh",
            "data-edition",
            "dataset.edition",
            "edition ===",
            "edition !==",
            "showAttempts",
            "showArtifacts",
            "openReviews",
            "registryHistory",
            "witnessReader",
            "attemptCard",
            "attemptWords",
            "howProduced",
            "runSaid",
            "stageTools",
            "cancelJob",
            "jobCard",
            "delegat",
            "captured",
            "Review desk",
            "/api/venues",
            "/attempts",
            "chat/plans",
            "chat/approvals",
            '"jobs/"',
            "development launcher",
            "Frozen history",
            "Frozen snapshots",
            '"Frozen · "',
            "review request",
            "Assess each new output",
            "No job has been",
            "evidence, job",
        )
        + [r"\barchive\b"],
    ),
    "conversation": (
        "python",
        lit(
            "pinned",
            "BASES",
            "FOLDERS",
            "delegable",
            "featured",
            "pilot_attempts",
            "venues.json",
            "venue_notes",
            "/api/venues",
            "--jobs",
            "agents.sqlite",
            "registry.sqlite",
            "Factory workflow",
        ),
    ),
    "graph": (
        "all",
        lit(
            "captured",
            "replayed_by",
            "attempted_by",
            "bounded_replay",
            "request_item",
            "attempt_item",
            "ATTEMPT_TITLES",
            "verifier",
            "numerator",
            "assessment:",
        )
        # "catalogue" is a library's, and the Partner's sandbox text names one.
        + [r"\bcatalog(?!ue)", r"\bcapture\b", r"\b[Rr]egistry\b"],
    ),
    "modules": (
        "all",
        lit(
            "mathfactory.agents",
            "mathfactory.registry",
            "from .agents",
            "from ..agents",
            "from .registry",
            "from ..registry",
            "qwen",
            "cryptography",
        ),
    ),
}


# Said with every finding, so that whoever meets it knows what to do.
WHY = (
    "\nThese names belonged to the laboratory, which lives in a repository of"
    " its own since 29 December 2026 (ADR 0029). If the product needs one of"
    " them for something of its own, take it off the list in this file and"
    " say why there."
)


@pytest.mark.parametrize("group", GONE)
def test_the_laboratory_is_not_named(group):
    scope, words = GONE[group]
    found = [
        f"{path.relative_to(ROOT)}:{number}: {word}"
        for path in product_files(scope)
        for number, line in enumerate(path.read_text().splitlines(), 1)
        for word in words
        if re.search(word, line)
    ]
    assert not found, "\n".join(found[:60]) + WHY


# The window and pi.math stand beside the Python package. They never named the
# laboratory; these are the names that would tie them to it.
BESIDE = lit(
    "launch.sh",
    "agents.sh",
    "registry.sh",
    "--graph-demo",
    "--jobs",
    "mathfactory.agents",
    "mathfactory.registry",
    "mathfactory.offline",
    "agents.sqlite",
    "registry.sqlite",
    "agent-evidence.sqlite",
    "/attempts",
    "chat/plans",
    "chat/approvals",
    "/api/venues",
    "Review desk",
)
BUILT = {"node_modules", "dist", "pi", "runtime", "licenses"}


def test_the_window_and_pi_math_do_not_name_the_laboratory():
    found = []
    read = 0
    for name in tracked():
        path = Path(name)
        if path.parts[0] not in ("desktop", "pi-math") or BUILT & set(path.parts):
            continue
        if path.name == "package-lock.json":
            continue
        try:
            text = (ROOT / name).read_text()
        except (UnicodeDecodeError, OSError):
            continue
        read += 1
        found += [
            f"{name}:{number}: {word}"
            for number, line in enumerate(text.splitlines(), 1)
            for word in BESIDE
            if re.search(word, line)
        ]
    assert read > 20, "the window's and pi.math's files were not found"
    assert not found, "\n".join(found[:60]) + WHY


# What the laboratory was made of, by the group that removes it.
FILES = {
    "entrances": [
        "launch.sh",
        "agents.sh",
        "registry.sh",
        "src/mathfactory/agents/__main__.py",
        "src/mathfactory/registry/__main__.py",
        "src/mathfactory/graph/__main__.py",
        "src/mathfactory/partner/__main__.py",
        "src/mathfactory/graph/synthetic.py",
        "contracts/job-v1.schema.json",
        "contracts/registry-v1.schema.json",
        "docs/dev/registry.md",
        "tests/test_agents.py",
        "tests/test_agents_cli.py",
        "tests/test_registry.py",
        "tests/test_registry_cli.py",
        "tests/test_offline.py",
        "tests/test_workers.py",
        "tests/test_partner_cli.py",
    ],
    "page": ["src/mathfactory/static/reviews.js"],
    "conversation": [
        "src/mathfactory/offline.py",
        "src/mathfactory/partner/delegation.py",
        "src/mathfactory/partner/audit.py",
    ],
    "modules": ["src/mathfactory/agents", "src/mathfactory/registry"],
}


@pytest.mark.parametrize("group", FILES)
def test_the_laboratorys_files_are_gone(group):
    left = [name for name in FILES[group] if (ROOT / name).exists()]
    assert not left, left


def tracked():
    """Every file of the repository; in a tree without Git, every file there."""
    listed = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files"],
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode == 0 and listed.stdout:
        return listed.stdout.splitlines()
    skip = {".git", "node_modules", "tmp", "dist", "__pycache__", ".superpowers"}
    return [
        str(path.relative_to(ROOT))
        for path in ROOT.rglob("*")
        if path.is_file() and not skip & set(path.relative_to(ROOT).parts)
    ]


def test_no_launcher_is_named():
    """In what goes into the public tree. Decision records and the changelog
    keep their words: they are records of their time."""
    kept = (
        "docs/adr/",
        "CHANGELOG.md",
        "tests/test_one_product.py",
    )
    listing = ROOT / "tools/public.toml"
    if listing.is_file():
        # What is left out has its own check, which stays with it.
        kept += tuple(tomllib.loads(listing.read_text())["leave_out"])
    word = re.compile(r"launch\.sh|agents\.sh|registry\.sh")
    found = []
    for name in tracked():
        if name.startswith(kept) or VENDORED & set(Path(name).parts):
            continue
        try:
            text = (ROOT / name).read_text()
        except (UnicodeDecodeError, OSError):
            continue
        found += [
            f"{name}:{number}"
            for number, line in enumerate(text.splitlines(), 1)
            if word.search(line)
        ]
    assert not found, "\n".join(found[:60])


def test_no_file_names_the_computer_it_was_written_on():
    """Not the home folder of whoever runs this, and no scratch folder of a
    session. The test reads the environment and names nobody."""
    words = [r"/tmp/claude-\d+"]
    home = Path.home()
    if len(home.parts) >= 3:
        words.append(re.escape(home.as_posix()) + r"(?![\w-])")
    word = re.compile("|".join(words))
    found = []
    for name in tracked():
        if VENDORED & set(Path(name).parts):
            continue
        try:
            text = (ROOT / name).read_text()
        except (UnicodeDecodeError, OSError):
            continue
        found += [
            f"{name}:{number}"
            for number, line in enumerate(text.splitlines(), 1)
            if word.search(line)
        ]
    assert not found, "\n".join(found[:60])
