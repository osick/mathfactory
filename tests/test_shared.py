"""Records shared through the project repository (ADR 0017): reading and verifying.

Every repository here is made by the test, with real Git and real SSH
signatures. Every commit is made under the noreply identity.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from mathfactory import shared
from mathfactory.basics import digest
from mathfactory.graph import collect, research_graph

pytestmark = pytest.mark.skipif(
    not shutil.which("ssh-keygen"), reason="SSH signing needs ssh-keygen"
)
IDENTITY = [
    "-c",
    "user.name=someone",
    "-c",
    "user.email=1+someone@users.noreply.github.com",
]


def git(path, *args):
    return subprocess.run(
        ["git", *IDENTITY, "-C", str(path), *args], check=True, capture_output=True
    ).stdout


def statement(name, text, uses=()):
    return {
        "id": name,
        "title": "Synthetic " + name,
        "kind": "theorem" if name == "T" else "lemma",
        "status": "reviewed",
        "status_text": "reviewed",
        "how": "",
        "solid": True,
        "statement": text,
        "proof": "Synthetic proof",
        "uses": list(uses),
        "missing_uses": [],
        "notes": [],
        "lean": [],
        "check": "",
        "bounds": "",
        "error": "",
        "file": f"blueprint/{name}.md",
        "checks": [],
    }


def snapshot(lemma="A lemma", proof="Synthetic proof", theorem=True):
    nodes = [statement("L", lemma)]
    nodes[0]["proof"] = proof
    if theorem:
        nodes.append(statement("T", "A theorem", ["L"]))
    return {
        "title": "Synthetic problem",
        "name": "synthetic",
        "version": "test",
        "generated_at": "2026-01-01T00:00:00Z",
        "problem_frozen": True,
        "goal_reached": True,
        "goals": ["T"] if theorem else ["L"],
        "nodes": nodes,
    }


class Project:
    """A Git repository with two SSH keys. Alice is listed; Bob is not, at first."""

    def __init__(self, root: Path):
        self.root = root
        self.path = root / "project"
        self.path.mkdir()
        self.keys = {}
        for name in ("alice", "bob"):
            key = root / name
            subprocess.run(
                ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", key],
                check=True,
            )
            self.keys[name] = key
        git(self.path, "init", "-q")
        (self.path / "mh.toml").write_text('name = "synthetic"\n')
        self.signers("alice")
        self.commit("alice", "Start")

    def public(self, name):
        return " ".join(Path(str(self.keys[name]) + ".pub").read_text().split()[:2])

    def signers(self, *names):
        folder = self.path / shared.FOLDER
        folder.mkdir(exist_ok=True)
        (folder / "allowed_signers").write_text(
            "".join(f"{n} {self.public(n)}\n" for n in names)
        )

    def commit(self, signer=None, message="change"):
        git(self.path, "add", "-A")
        sign = (
            [
                "-c",
                "gpg.format=ssh",
                "-c",
                f"user.signingkey={self.keys[signer]}",
                "commit",
                "-S",
            ]
            if signer
            else ["commit"]
        )
        git(self.path, *sign, "-q", "-m", message)

    def record(self, snap=None, **change):
        snap = snap or snapshot()
        body = {
            "schema_version": "mf/shared/1",
            "kind": "assessment",
            "dimension": "expert_review",
            "outcome": "reported",
            "subjects": [{"statement": "T", "context": shared.context(snap, "T")}],
            "commit": git(self.path, "rev-parse", "HEAD").decode().strip(),
            "scope": "The proof of T",
            "source": "Report received on 1 December 2026",
            "by": "alice",
            "role": "author",
            "at": "2026-12-01T10:00:00Z",
            "independent": True,
            **change,
        }
        file = shared.write_example(self.path, body)
        return file.stem


@pytest.fixture
def repo(tmp_path):
    return Project(tmp_path)


def facet(path, snap=None, name="reviewed"):
    snap = snap or snapshot()
    result = research_graph(collect.live("demo", snap, folder=path))
    node = next(n for n in result.nodes if n.id == "claim:T")
    return node.facets[name], result


def entries(path, snap=None):
    return {e["id"]: e for e in shared.read(path, snap or snapshot())["records"]}


def test_a_record_joins_a_statement_to_its_record_and_never_two_statements(repo):
    """Between two statements the graph knows one kind of edge: a dependency
    that counts. The Graph's page relies on it."""
    repo.record()
    repo.commit("alice")
    _, result = facet(repo.path)
    assert any(e.target.startswith("shared:") for e in result.edges)
    between = [
        e
        for e in result.edges
        if e.source.startswith("claim:") and e.target.startswith("claim:")
    ]
    assert between and all(e.type == "depends_on" and e.counts for e in between)


def test_without_a_folder_nothing_is_known(tmp_path):
    value, result = facet(tmp_path)
    assert value.value == "unknown" and result.revision["shared"] is False
    assert shared.read(tmp_path, snapshot()) == {
        "present": False,
        "records": [],
        "errors": [],
    }


def test_a_signed_current_record_establishes_the_facet(repo):
    value, _ = facet(repo.path)
    # The folder is there, without a record: missing, not unknown.
    assert value.value == "missing" and "No signed record" in value.reason
    key = repo.record()
    # Not committed yet: visible, and it counts for nothing.
    assert entries(repo.path)[key]["signed"] is False
    value, result = facet(repo.path)
    assert value.value == "missing"
    edge = next(e for e in result.edges if e.target == "shared:" + key)
    assert edge.authority == "unsigned" and not edge.counts
    repo.commit("alice")
    entry = entries(repo.path)[key]
    assert entry["signed"] and entry["signer"] == "alice"
    assert entry["applicability"] == "matching"
    value, result = facet(repo.path)
    assert value.value == "established"
    assert "by alice, signed with the key listed for them" in value.reason
    node = next(n for n in result.nodes if n.id == "shared:" + key)
    assert node.attrs["by"] == "alice" and node.attrs["signed"] is True


def test_a_report_without_known_independence_is_partial(repo):
    repo.record(independent=None)
    repo.commit("alice")
    assert facet(repo.path)[0].value == "partial"


@pytest.mark.parametrize(
    ("signer", "by"),
    [(None, "alice"), ("bob", "alice"), ("alice", "bob")],
    ids=["unsigned commit", "unlisted key", "another author's name"],
)
def test_a_record_counts_only_under_its_authors_listed_key(repo, signer, by):
    key = repo.record(by=by)
    repo.commit(signer)
    entry = entries(repo.path)[key]
    assert entry["signed"] is False
    assert facet(repo.path)[0].value == "missing"


def test_a_changed_statement_makes_the_record_stale(repo):
    key = repo.record()
    repo.commit("alice")
    # A changed proof leaves it current: the review read the statements.
    assert entries(repo.path, snapshot(proof="Another proof"))[key][
        "applicability"
    ] == ("matching")
    # A changed statement that T uses makes it stale, as MathHarness rules.
    changed = snapshot(lemma="A different lemma")
    assert entries(repo.path, changed)[key]["applicability"] == "stale"
    assert facet(repo.path, changed)[0].value == "stale"
    # A statement that no longer exists: orphaned.
    assert entries(repo.path, snapshot(theorem=False))[key]["applicability"] == (
        "orphaned"
    )


def test_what_each_kind_of_record_can_establish(repo):
    """The author's word establishes an attestation. A pending record supports
    nothing. A deposit or a venue's decision is partial. A shared record
    cannot speak about what MathHarness owns."""
    before, _ = facet(repo.path, name="certified")
    with pytest.raises(ValueError, match="dimension"):
        repo.record(dimension="formal_validity")
    repo.record()
    repo.record(dimension="author_attestation")
    repo.record(dimension="novelty", outcome="pending", source=None)
    repo.record(dimension="journal")
    repo.record(dimension="dissemination")
    repo.commit("alice")
    _, result = facet(repo.path)
    nodes = {n.id: n for n in result.nodes}
    theorem = nodes["claim:T"].facets
    assert theorem["reviewed"].value == "established"
    assert theorem["reviewed"].scope == "The proof of T"
    assert theorem["attested"].value == "established"
    assert theorem["novelty"].value == "missing"
    assert "pending" in theorem["novelty"].reason
    assert theorem["published"].value == "partial"
    assert theorem["disseminated"].value == "partial"
    assert theorem["certified"].value == before.value
    problem = nodes["problem:demo"]
    assert problem.levels["reviewed"].holds and not problem.levels["published"].holds
    edges = {e.type: e for e in result.edges if e.family == "evidence" and e.counts}
    assert edges["reviewed_by"].authority == "external"
    assert edges["attested_by"].authority == "owner"
    # The latest record decides, and independence must be stated.
    repo.record(independent=None, scope="second", at="2026-12-03T10:00:00Z")
    repo.record(
        dimension="author_attestation", outcome="disputed", at="2026-12-03T10:00:00Z"
    )
    repo.commit("alice")
    theorem = {n.id: n for n in facet(repo.path)[1].nodes}["claim:T"].facets
    assert theorem["reviewed"].value == "partial"
    assert theorem["attested"].value == "disputed"


def test_only_the_author_supersedes_a_record(repo):
    first = repo.record()
    repo.commit("alice")
    second = repo.record(
        outcome="withdrawn", source=None, supersedes=first, at="2026-12-02T10:00:00Z"
    )
    repo.commit("alice")
    found = entries(repo.path)
    assert found[first]["applicability"] == "superseded"
    assert found[second]["applicability"] == "matching"
    assert facet(repo.path)[0].value == "missing"


def test_a_supersession_by_someone_else_is_refused(repo):
    repo.signers("alice", "bob")
    repo.commit("alice", "Add Bob")
    first = repo.record()
    repo.commit("alice")
    repo.record(by="bob", supersedes=first, outcome="disputed")
    repo.commit("bob")
    data = shared.read(repo.path, snapshot())
    assert any("Only its author" in e["message"] for e in data["errors"])
    assert entries(repo.path)[first]["applicability"] == "matching"


def test_a_signer_added_by_a_listed_key_counts(repo):
    repo.signers("alice", "bob")
    repo.commit("alice", "Add Bob")
    key = repo.record(by="bob")
    repo.commit("bob")
    assert entries(repo.path)[key]["signed"] is True


def test_a_signer_added_by_an_unlisted_key_breaks_the_chain(repo):
    key = repo.record()
    repo.commit("alice")
    repo.signers("alice", "bob")
    repo.commit("bob", "Bob lists himself")
    data = shared.read(repo.path, snapshot())
    assert any("not listed before" in e["message"] for e in data["errors"])
    assert entries(repo.path)[key]["signed"] is False
    _, result = facet(repo.path)
    assert any(e.code == "invalid_shared_record" for e in result.errors)


def test_files_that_are_not_records_are_reported(repo):
    folder = repo.path / shared.RECORDS / "assessment"
    folder.mkdir(parents=True)
    (folder / ("0" * 64 + ".json")).write_text("{}")
    loose = json.dumps({"kind": "assessment"}, indent=2).encode()
    (folder / (digest(loose) + ".json")).write_bytes(loose)
    other = repo.path / shared.RECORDS / "release"
    other.mkdir()
    body = b"{}"
    (other / (digest(body) + ".json")).write_bytes(body)
    (folder / "link.json").symlink_to(folder / ("0" * 64 + ".json"))
    messages = [e["message"] for e in shared.read(repo.path, snapshot())["errors"]]
    assert sum("SHA-256" in m for m in messages) == 1
    assert any(m.startswith("Invalid record") for m in messages)
    assert any("Unknown kind" in m for m in messages)
    assert any("regular file" in m for m in messages)


def test_a_record_must_be_canonical(repo):
    good = json.loads(
        (
            repo.path / shared.RECORDS / "assessment" / (repo.record() + ".json")
        ).read_text()
    )
    spaced = json.dumps(good, indent=1, sort_keys=True).encode()
    folder = repo.path / shared.RECORDS / "assessment"
    (folder / (digest(spaced) + ".json")).write_bytes(spaced)
    messages = [e["message"] for e in shared.read(repo.path, snapshot())["errors"]]
    assert any("canonical" in m for m in messages)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"source": None}, "needs its source"),
        ({"reviewer": "A. Reviewer"}, "consent"),
        ({"by": "has space"}, "string_pattern"),
        ({"dimension": "informal_review"}, "dimension"),
    ],
)
def test_invalid_records(repo, change, message):
    with pytest.raises(ValueError, match=message):
        repo.record(**change)


def test_a_folder_inside_another_repository_is_refused(repo):
    inner = repo.path / "inner"
    (inner / shared.FOLDER).mkdir(parents=True)
    data = shared.read(inner, snapshot())
    assert data["present"] and "own Git repository" in data["errors"][0]["message"]


def test_context_follows_used_statements():
    snap = snapshot()
    assert shared.context(snap, "T") != shared.context(snapshot(lemma="x"), "T")
    assert shared.context(snap, "T") == shared.context(snapshot(proof="x"), "T")
    assert shared.context(snap, "missing") is None


def test_the_contract_file_is_the_model():
    path = Path(__file__).parents[1] / "contracts/shared-v1.schema.json"
    assert json.loads(path.read_text()) == shared.Assessment.model_json_schema()


def test_the_read_only_cockpit_shows_shared_records(repo, client_for, monkeypatch):
    from mathfactory.api import create_app
    from mathfactory.harness import HarnessAdapter

    key = repo.record()
    repo.commit("alice")
    monkeypatch.setattr(HarnessAdapter, "snapshot", lambda self, path: snapshot())
    client = client_for(create_app({"demo": repo.path}, HarnessAdapter("mh")))
    data = client.get("/api/projects/demo/graph").json()
    assert data["revision"]["shared"] is True
    node = next(n for n in data["nodes"] if n["id"] == "shared:" + key)
    assert node["attrs"]["signed"] is True
