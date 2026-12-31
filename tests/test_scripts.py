"""Browser scripts: every file parses, and the Node unit tests pass."""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "src" / "mathfactory" / "static"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="Node.js is not installed")


def run(*argv):
    done = subprocess.run(
        [NODE, *map(str, argv)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def test_scripts_parse():
    scripts = sorted(STATIC.glob("*.js")) + sorted((STATIC / "partner").glob("*.js"))
    assert len(scripts) >= 9
    for script in scripts:
        run("--check", script)


def test_unit_tests_pass():
    tests = sorted((ROOT / "tests" / "js").glob("*.test.js"))
    assert tests
    out = run("--test", *tests)
    assert "fail 0" in out


def test_page_loads_every_script_it_needs():
    page = (STATIC / "index.html").read_text()
    # workspace.js uses the address functions as soon as it runs.
    assert 0 < page.index("/static/address.js") < page.index("/static/workspace.js")
    # The cockpit needs the helpers of the workspace, the layout and the model.
    for needed in (
        "workspace.js",
        "library.js",
        "cytoscape/cytoscape.min.js",
        "graph-layout.js",
        "graph-model.js",
        # The stage filters (ADR 0020, W3).
        "workbench-model.js",
    ):
        assert page.index(f"/static/{needed}") < page.index("/static/cockpit.js")
    # Projects draws each project's stage bar.
    assert page.index("/static/workbench-model.js") < page.index("/static/library.js")


def test_the_files_area_loads_after_what_it_uses():
    page = (STATIC / "index.html").read_text()
    for needed in ("workspace.js", "library.js", "markdown.js"):
        assert page.index(f"/static/{needed}") < page.index("/static/files.js")
    assert page.index("/static/codemirror/codemirror.min.js") < page.index(
        "/static/files.js"
    )
    assert page.index("/static/files-model.js") < page.index("/static/files.js")


def test_the_workbench_loads_after_what_it_uses():
    page = (STATIC / "index.html").read_text()
    for needed in (
        "workspace.js",
        "library.js",
        "markdown.js",
        "files.js",
        "workbench-model.js",
        # The actions (W5a) are offered from the Workbench's first drawing.
        "actions-model.js",
        "actions.js",
    ):
        assert page.index(f"/static/{needed}") < page.index("/static/workbench.js")
    assert page.index("/static/actions-model.js") < page.index("/static/actions.js")


def test_the_codemirror_bundle_is_the_recorded_build():
    """CodeMirror is bundled by vendor/codemirror (README there). The bytes are
    those of that build, with the licences of everything in it."""
    folder = STATIC / "codemirror"
    digest = hashlib.sha256((folder / "codemirror.min.js").read_bytes()).hexdigest()
    assert digest == "ea1a30932d6650fde6dea6742facabbc5a7f7b60edf249eef663ea96454764be"
    recipe = json.loads((ROOT / "vendor/codemirror/package.json").read_text())
    readme = (folder / "README.txt").read_text()
    for name, version in recipe["devDependencies"].items():
        assert version in readme, name
        # Exact versions only: the lock file and the build stay reproducible.
        assert version[0].isdigit(), name
    licences = (folder / "LICENSE").read_text()
    sections = [line for line in licences.splitlines() if line.startswith("==== ")]
    assert len(sections) == 22 and all("(MIT)" in line for line in sections)
    assert "Permission is hereby granted" in licences


def test_the_bundled_renderer_is_the_published_file():
    """Cytoscape.js is vendored unchanged, with its licence and its version."""
    folder = STATIC / "cytoscape"
    digest = hashlib.sha256((folder / "cytoscape.min.js").read_bytes()).hexdigest()
    # dist/cytoscape.min.js of the npm package cytoscape 3.35.1.
    assert digest == "01f8eb13651e2ab576d59b3757006707a916e460828707de37a34b40b7a0ff06"
    assert "3.35.1" in (folder / "README.txt").read_text()
    assert "Permission is hereby granted" in (folder / "LICENSE").read_text()
    # Every script comes from the application itself, never from a network.
    page = (STATIC / "index.html").read_text()
    assert page.count("<script") == page.count('<script defer src="/static/')
