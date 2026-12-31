"""Start-up arguments of the read-only cockpit. The server itself is never started."""

import json
import sys
from pathlib import Path

import pytest
import uvicorn

from mathfactory.__main__ import main

SNAPSHOT = (Path(__file__).parent / "fixtures/erdos-excerpt.json").read_text()


@pytest.fixture
def cockpit(monkeypatch):
    """Run the entry point and return what it would have served, if anything."""
    served = []

    def serve(app, **options):
        served.append((app, options))

    monkeypatch.setattr(uvicorn, "run", serve)

    def run(*argv):
        monkeypatch.setattr(sys, "argv", ["mathfactory", "dev", *map(str, argv)])
        main()
        return served[-1]

    run.served = served
    return run


def project(root, name):
    path = root / name
    path.mkdir()
    (path / "mh.toml").write_text('name="demo"\n')
    return path


def launcher(tmp_path):
    """Stand-in for the trusted executable. Prints a stored snapshot and its arguments."""
    script = tmp_path / "mh-stub"
    log = tmp_path / "calls.jsonl"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        f"open({str(log)!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
        f"sys.stdout.write({SNAPSHOT!r})\n"
    )
    script.chmod(0o700)
    return script, log


def test_serves_only_the_named_projects_on_loopback(cockpit, tmp_path, client_for):
    one, two = project(tmp_path, "one"), project(tmp_path, "two")
    project(tmp_path, "three")
    script, log = launcher(tmp_path)
    app, options = cockpit(
        "--project", f"first={one}", "--project", f"second={two}", "--mh", script
    )
    assert options == {"host": "127.0.0.1", "port": 8765}
    client = client_for(app, "http://127.0.0.1:8765")
    assert client.get("/api/projects").json() == [{"id": "first"}, {"id": "second"}]
    assert client.get("/api/projects/three/snapshot").status_code == 404
    # The selected executable is asked, and only for a read of that project.
    assert client.get("/api/projects/second/snapshot").json() == json.loads(SNAPSHOT)
    assert [json.loads(line) for line in log.read_text().splitlines()] == [
        ["-C", str(two), "status", "--all", "--json"]
    ]
    assert client.post("/api/projects/first/snapshot", json={}).status_code == 405
    assert cockpit("--project", f"first={one}", "--port", 9001)[1]["port"] == 9001


def test_the_laboratorys_option_is_no_longer_taken(cockpit, tmp_path, capsys):
    one = project(tmp_path, "one")
    with pytest.raises(SystemExit) as stopped:
        cockpit("--project", f"p={one}", "--jobs", tmp_path / "agents.sqlite")
    assert stopped.value.code == 2 and not cockpit.served
    assert "unrecognized arguments: --jobs" in capsys.readouterr().err


def test_the_read_only_server_has_no_routes_of_the_laboratory(
    cockpit, tmp_path, client_for
):
    one = project(tmp_path, "one")
    script, _ = launcher(tmp_path)
    app, _ = cockpit("--project", f"p={one}", "--mh", script)
    client = client_for(app, "http://127.0.0.1:8765")
    assert client.get("/api/projects/p/work").status_code == 200
    for gone in ("/api/venues", "/api/projects/p/attempts"):
        assert client.get(gone).status_code == 404
    for gone in ("/chat/plans", "/chat/approvals", "/chat/jobs/x/cancel"):
        assert client.post(gone + "?project=p", json={}).status_code == 404


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["--project", "demo"],
        ["--project", "=PATH"],
        ["--project", "demo="],
        ["--project", "demo=PATH", "--project", "demo=PATH"],
        ["--project", "demo=PATH", "--port", "http"],
    ],
)
def test_malformed_selection_is_refused_before_serving(
    cockpit, tmp_path, capsys, arguments
):
    path = project(tmp_path, "one")
    with pytest.raises(SystemExit) as stop:
        cockpit(*[a.replace("PATH", str(path)) for a in arguments])
    assert stop.value.code == 2
    assert "usage:" in capsys.readouterr().err
    assert not cockpit.served


def test_only_mathharness_projects_are_admitted(cockpit, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError, match="Not a MathHarness project"):
        cockpit("--project", f"demo={empty}")
    with pytest.raises(OSError):
        cockpit("--project", f"demo={tmp_path / 'absent'}")
    with pytest.raises(ValueError, match="Invalid project ID"):
        cockpit("--project", f"../demo={project(tmp_path, 'one')}")
    assert not cockpit.served
