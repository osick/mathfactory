"""Project work is a projection. Personal decisions never update a research record."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .basics import Digest, digest, encode, now


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    item: Digest
    expected: Digest
    action: Literal["track", "save", "resolve", "set_aside", "reopen"]
    note: Annotated[str, Field(max_length=4000)] = ""


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS work_events(
        seq INTEGER PRIMARY KEY, project TEXT, revision TEXT, item TEXT,
        version TEXT, at TEXT, action TEXT, note TEXT)""")


def project_work(project, snapshot, *, events=(), saved=()):
    """Derive both read-only lists and authenticated work from the same records.

    A decision follows the statement it is about, not the folder: it stays
    while the statement is unchanged and is pending again when it changes."""
    by_id: dict = {}
    for event in events:
        by_id.setdefault(event["item"], []).append(dict(event))
    nodes = {node["id"]: node for node in snapshot["nodes"]}
    items = {}
    trackable = {}

    def add(kind, ref, title, reason, status, identity, version, **links):
        # The two empty places held a commit and a tree. No record of a
        # person's project ever named one, and the ids must stay as they are.
        key = digest(encode([project, None, None, kind, ref, identity]))
        version = digest(encode(version))
        history = by_id.get(key, [])
        latest = history[-1] if history else {}
        expected = digest(encode([key, version, latest.get("seq")]))
        if kind == "personal" and not history:
            trackable[ref] = {"item": key, "expected": expected, "version": version}
            return
        same = latest.get("version") == version
        resolved = same and latest["action"] in ("resolve", "set_aside")
        items[key] = {
            "id": key,
            "version": version,
            "expected": expected,
            "kind": kind,
            "ref": ref,
            "title": title,
            "reason": reason,
            "status": status,
            "phase": "resolved" if resolved else "pending",
            "events": history,
            "note": latest.get("note", "") if same else "",
            **links,
        }

    conversations: dict = {}
    for turn in saved:
        if turn["ref"]:
            conversations.setdefault(turn["ref"], []).append(
                {k: turn[k] for k in ("id", "question", "state", "provider")}
            )
    for n in nodes.values():
        ref = n["id"]
        add(
            "personal",
            ref,
            n["title"] or ref,
            "Added from the reader for personal follow-up.",
            "Follow-up",
            ref,
            n,
        )
        current = {c["kind"] for c in n["checks"] if c["current"]}
        old = [c for c in n["checks"] if not c["current"] and c["kind"] not in current]
        if old:
            add(
                "seal",
                ref,
                "Inspect old seals",
                "No matching seal for " + ", ".join(sorted({c["kind"] for c in old})),
                "Old seal",
                ref,
                [n, old],
            )
    for suggestion in snapshot["next"]:
        ref = suggestion["node"]
        add(
            "suggestion",
            ref,
            # A suggestion for the project as a whole names no statement.
            " · ".join(
                part
                for part in (
                    suggestion["action"].capitalize(),
                    nodes.get(ref, {}).get("title") or ref,
                )
                if part
            ),
            suggestion["why"],
            "Suggested",
            suggestion,
            [suggestion, nodes.get(ref)],
        )
    for turn in saved:
        if turn["saved"]:
            add(
                "bookmark",
                turn["ref"],
                turn["question"][:110],
                turn["answer"],
                "Saved draft",
                turn["id"],
                [turn["id"], turn["answer"]],
                turn=turn["id"],
            )
    return {
        "conversations": conversations,
        "items": list(items.values()),
        "trackable": trackable,
    }


def personal_work(scope, decision=None):
    """Serialize checks and writes with the shared Partner connection."""
    with scope.lock:
        if decision:
            scope.read_snapshot()
        scope.fresh()

        def read():
            events = scope.db.execute(
                "SELECT seq,item,version,at,action,note FROM work_events"
                " WHERE project=? ORDER BY seq",
                (scope.project,),
            )
            return project_work(
                scope.project, scope.snapshot, events=events, saved=scope.turns()
            )

        data = read()
        if decision is None:
            return data
        item = next((it for it in data["items"] if it["id"] == decision.item), None)
        if decision.action == "track":
            pin = next(
                (p for p in data["trackable"].values() if p["item"] == decision.item),
                None,
            )
            if not pin or pin["expected"] != decision.expected:
                raise ValueError("Statement changed or already tracked")
            version = pin["version"]
        else:
            if not item or item["expected"] != decision.expected:
                raise ValueError("Work changed. Refresh and review the current record.")
            allowed = {
                "pending": {"save", "resolve", "set_aside"},
                "resolved": {"reopen"},
            }
            if decision.action not in allowed[item["phase"]]:
                raise ValueError("Action unavailable in this state")
            version = item["version"]
        scope.fresh()
        with scope.db:
            scope.db.execute(
                """INSERT INTO work_events(project,revision,item,version,at,action,note)
                          VALUES(?,?,?,?,?,?,?)""",
                (
                    scope.project,
                    scope.tree,
                    decision.item,
                    version,
                    now(),
                    decision.action,
                    decision.note,
                ),
            )
        return read()
