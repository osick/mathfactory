import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from mathfactory.api import create_app
from mathfactory.harness import HarnessAdapter, HarnessError

SNAPSHOT = json.loads(
    (Path(__file__).parent / "fixtures/erdos-excerpt.json").read_text()
)


def test_exact_cli_contract(tmp_path):
    with patch("mathfactory.harness.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess([], 0, json.dumps(SNAPSHOT), "")
        result = HarnessAdapter("mh-test").snapshot(tmp_path)
        assert result == SNAPSHOT
        assert run.call_args.args[0] == [
            "mh-test",
            "-C",
            str(tmp_path),
            "status",
            "--all",
            "--json",
        ]
        assert run.call_args.kwargs["shell"] is False
        assert run.call_args.kwargs["cwd"] == tmp_path


def test_next_contract(tmp_path):
    with patch("mathfactory.harness.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess(
            [], 0, '[{"action":"prove","node":"lemma","why":"goal"}]', ""
        )
        assert HarnessAdapter().next_steps(tmp_path)[0]["node"] == "lemma"
        assert run.call_args.args[0][-2:] == ["next", "--json"]


@pytest.mark.parametrize("stdout", ["not json", "[]", '{"nodes":[]}'])
def test_bad_snapshot(tmp_path, stdout):
    with patch("mathfactory.harness.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess([], 0, stdout, "")
        with pytest.raises(HarnessError):
            HarnessAdapter().snapshot(tmp_path)


def test_failure_and_timeout(tmp_path):
    with patch("mathfactory.harness.subprocess.run") as run:
        run.return_value = subprocess.CompletedProcess([], 1, "", "private detail")
        with pytest.raises(HarnessError, match="exit code 1"):
            HarnessAdapter().snapshot(tmp_path)
        run.side_effect = subprocess.TimeoutExpired("mh", 1)
        with pytest.raises(HarnessError, match="TimeoutExpired"):
            HarnessAdapter().snapshot(tmp_path)


def test_api_read_only_and_allowlist(tmp_path, client_for):
    (tmp_path / "mh.toml").write_text('name="demo"\n')
    adapter = HarnessAdapter()
    with (
        patch.object(adapter, "snapshot", return_value=SNAPSHOT) as snap,
        patch.object(adapter, "next_steps", return_value=[]),
    ):
        client = client_for(create_app({"demo": tmp_path}, adapter))
        assert client.get("/").status_code == 200
        assert client.get("/api/projects").json() == [{"id": "demo"}]
        assert client.get("/api/projects/demo/snapshot").json() == SNAPSHOT
        snap.assert_called_once_with(tmp_path.resolve())
        assert client.get("/api/projects/demo/next").json() == []
        assert client.get("/api/projects/other/snapshot").status_code == 404
        assert client.post("/api/projects/demo/snapshot", json={}).status_code == 405


def test_api_upstream_failure(tmp_path, client_for):
    (tmp_path / "mh.toml").touch()
    adapter = HarnessAdapter()
    with patch.object(adapter, "snapshot", side_effect=HarnessError("unavailable")):
        client = client_for(create_app({"demo": tmp_path}, adapter))
        assert client.get("/api/projects/demo/snapshot").status_code == 502


def test_reject_invalid_project(tmp_path):
    with pytest.raises(ValueError):
        create_app({"demo": tmp_path})


@pytest.mark.parametrize(
    "change",
    [
        {"solid": "false"},
        {"uses": [1]},
        {"checks": [{"current": "yes"}]},
        {"status": None},
        {"statement": []},
    ],
)
def test_bad_node(tmp_path, change):
    data = dict(SNAPSHOT, nodes=[SNAPSHOT["nodes"][0] | change])
    with (
        patch.object(HarnessAdapter, "_read_json", return_value=data),
        pytest.raises(HarnessError),
    ):
        HarnessAdapter().snapshot(tmp_path)


def test_duplicate_ids_and_old_seals(tmp_path):
    data = json.loads(json.dumps(SNAPSHOT))
    data["nodes"][0]["checks"][0]["current"] = False
    with patch.object(HarnessAdapter, "_read_json", return_value=data):
        assert HarnessAdapter().snapshot(tmp_path) == data
        data["nodes"] *= 2
        with pytest.raises(HarnessError):
            HarnessAdapter().snapshot(tmp_path)


def test_contract_matches_schema():
    from mathfactory.snapshot import Snapshot

    schema = Path(__file__).parents[1] / "contracts/snapshot-v1.schema.json"
    assert json.loads(schema.read_text()) == Snapshot.model_json_schema()
