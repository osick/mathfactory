"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const model = require("../../src/mathfactory/static/history-model.js");

const nodes = [
  {
    id: "a",
    title: "Lemma A",
    file: "blueprint/a.md",
    checks: [
      {
        kind: "lean",
        verdict: "pass",
        by: "mh verify",
        at: "2026-11-02T10:00:00Z",
        current: false,
        file: "checks/a/1.md",
      },
    ],
  },
  { id: "b", file: "blueprint/b.md", checks: [] },
];
const journal = [
  {
    id: "j1",
    kind: "question",
    title: "Is B needed?",
    at: "2026-11-01T09:00:00Z",
    body: "Maybe not.",
    answer: "Yes, for the bound.",
    answered_at: "2026-11-03T09:00:00Z",
    answered_by: "owner",
    nodes: ["b", "gone"],
    open: false,
  },
  { id: "j2", kind: "note", at: "not a date", nodes: [] },
];
const commits = [
  {
    hash: "0123456789abcdef",
    at: "2026-11-02T12:00:00+01:00",
    author: "Ada",
    subject: "Prove A",
    files: ["blueprint/a.md", "lean/A.lean"],
  },
];
const work = [
  {
    id: "w1",
    ref: "a",
    title: "Inspect old seals",
    events: [
      { at: "2026-11-04T08:00:00Z", action: "set_aside", note: "Later" },
    ],
  },
];

test("one timeline from journal, checks, commits and own decisions", () => {
  const all = model.timeline({ nodes, journal, commits, work });
  assert.deepEqual(
    all.map((e) => [e.kind, e.label]),
    [
      ["mine", "Set aside"],
      ["journal", "answer"],
      ["commit", "01234567"],
      ["check", "lean"],
      ["journal", "question"],
    ],
  );
  const [mine, answer, commit, check, question] = all;
  assert.deepEqual(mine.statements, ["a"]);
  assert.equal(mine.text, "Later");
  assert.equal(answer.by, "owner");
  // A journal entry names only statements that exist.
  assert.deepEqual(question.statements, ["b"]);
  // A commit names the statements whose files it changed.
  assert.deepEqual(commit.statements, ["a"]);
  assert.equal(commit.by, "Ada");
  assert.equal(check.title, "Lemma A");
  assert.equal(check.current, false);
  assert.equal(check.file, "checks/a/1.md");
});

test("an entry without a readable date is left out, not placed anywhere", () => {
  const all = model.timeline({ journal });
  assert.ok(all.every((e) => e.title !== "j2"));
});

test("filters by kind, statement and text; days group in order", () => {
  const all = model.timeline({ nodes, journal, commits, work });
  assert.equal(model.filter(all, { kind: "commit" }).length, 1);
  assert.deepEqual(
    model.filter(all, { statement: "b" }).map((e) => e.label),
    ["answer", "question"],
  );
  assert.deepEqual(
    model.filter(all, { query: "LEAN/A" }).map((e) => e.kind),
    ["commit"],
  );
  assert.equal(model.filter(all, {}).length, all.length);
  const days = model.days(all);
  // The commit and the check share 2 November.
  assert.equal(days.length, 4);
  assert.equal(days[2][1].length, 2);
  assert.ok(days.every(([day]) => /^\d{4}-\d\d-\d\d$/.test(day)));
  assert.equal(days[0][1][0].kind, "mine");
});

test("an empty project has an empty timeline", () => {
  assert.deepEqual(model.timeline({}), []);
});
