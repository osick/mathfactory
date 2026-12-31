"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const model = require("../../src/mathfactory/static/workbench-model.js");

const step = (facet, value, own = value, reason = facet + " reason") => ({
  facet,
  label: facet,
  value,
  own,
  reason,
});
const path = (proved, certified, more = {}) => [
  step("stated", "established"),
  step("proved", proved, more.own ?? proved),
  step("certified", certified),
  step("aligned", more.aligned ?? "not_applicable"),
  step("reviewed", "missing"),
  step("published", "missing"),
];
const item = (ref, group, p, extra = {}) => ({
  ref,
  kind: "lemma",
  title: ref,
  group,
  on_plan: true,
  distance: 1,
  path: p,
  note: "",
  ...extra,
});

test("groups follow the stage's order and keep the server's item order", () => {
  const items = [
    item("a", "proved", null),
    item("b", "open", null),
    item("c", "proved", null),
    item("d", "check again", null),
    item("e", "something new", null),
  ];
  const groups = model.groups(items);
  assert.deepEqual(
    groups.map((g) => g.group),
    ["check again", "open", "proved", "something new"],
  );
  assert.deepEqual(
    groups.find((g) => g.group === "proved").items.map((i) => i.ref),
    ["a", "c"],
  );
  assert.equal(groups[0].label, "Check again");
  assert.equal(groups[3].label, "Something new");
  assert.equal(
    model.groupLabel("rests on something open"),
    "Proved, but rests on something open",
  );
});

test("a row's tone comes from its path only", () => {
  assert.equal(
    model.tone(item("x", "proved", path("established", "established"))),
    "good",
  );
  assert.equal(
    model.tone(item("x", "proved", path("established", "not_applicable"))),
    "good",
  );
  assert.equal(
    model.tone(item("x", "p", path("established", "missing"))),
    "part",
  );
  assert.equal(
    model.tone(
      item("x", "p", path("missing", "missing", { own: "established" })),
    ),
    "part",
  );
  assert.equal(model.tone(item("x", "p", path("partial", "missing"))), "part");
  assert.equal(model.tone(item("x", "p", path("missing", "missing"))), "open");
  assert.equal(
    model.tone(item("x", "p", path("stale", "established"))),
    "broken",
  );
  assert.equal(
    model.tone(item("x", "p", path("established", "failed"))),
    "broken",
  );
  assert.equal(model.tone(item("x", "question", null)), "none");
  // A definition has nothing to prove; its Lean is what it has.
  const definition = item("d", "p", path("not_applicable", "established"));
  assert.equal(model.tone(definition), "good");
  assert.equal(model.toneWord(definition), "in Lean");
  assert.equal(
    model.toneWord(item("x", "p", path("established", "established"))),
    "proved",
  );
});

test("the steps of a path read as their values", () => {
  assert.deepEqual(model.step(step("proved", "established")), {
    mark: "✓",
    cls: "yes",
  });
  assert.equal(model.step(step("aligned", "not_applicable")).cls, "na");
  assert.equal(model.step(step("proved", "stale")).cls, "broken");
  assert.equal(
    model.step(step("proved", "missing", "established")).cls,
    "part",
  );
  assert.equal(model.step(step("proved", "partial")).cls, "part");
  assert.deepEqual(model.step(step("reviewed", "missing")), {
    mark: "",
    cls: "no",
  });
});

test("the detail names the reason of the stage's own facet", () => {
  const p = path("missing", "missing", { aligned: "missing" });
  p[1].reason = "MathHarness status: open.";
  p[2].reason = "No Lean declaration is named.";
  p[3].reason = "Not compared yet.";
  assert.equal(
    model.why("results", item("x", "open", p)),
    "MathHarness status: open.",
  );
  assert.equal(
    model.why("certificates", item("x", "no Lean yet", p)),
    "No Lean declaration is named.",
  );
  assert.equal(
    model.why(
      "certificates",
      item("x", "Lean, not compared with the words", p),
    ),
    "Not compared yet.",
  );
  assert.equal(model.why("results", item("x", "question", null)), "");
});

const stages = [
  { id: "problem", state: "done", items: [item("problem", "problem", null)] },
  { id: "goal", state: "done", items: [item("main", "goal", null)] },
  {
    id: "results",
    state: "now",
    next: { ref: "b" },
    items: [item("a", "open", null), item("b", "open", null)],
  },
  { id: "reviews", state: "later", items: [] },
];

test("a stage opens on its Next here, else its first item", () => {
  assert.equal(model.firstItem(stages[2]), "b");
  assert.equal(
    model.firstItem({ ...stages[2], next: { ref: "mh.toml" } }),
    "a",
  );
  assert.equal(model.firstItem(stages[3]), null);
});

test("the page opens on the first stage in progress", () => {
  assert.equal(model.opening(stages), "results");
  const done = stages.map((s) => ({ ...s, state: "done" }));
  assert.equal(model.opening(done), "reviews");
  const later = stages.map((s) => ({ ...s, state: "later" }));
  assert.equal(model.opening(later), "problem");
  assert.equal(model.opening([]), null);
});

test("addresses name a stage and an item, and unknown parts are dropped", () => {
  assert.equal(model.format("results", "a"), "results/a");
  assert.equal(model.format("reviews", null), "reviews");
  assert.deepEqual(model.parse("results/a", stages), {
    stage: "results",
    item: "a",
  });
  assert.deepEqual(model.parse("results", stages), {
    stage: "results",
    item: null,
  });
  assert.deepEqual(model.parse("results/gone", stages), {
    stage: "results",
    item: null,
  });
  assert.equal(model.parse("nowhere/a", stages), null);
  assert.equal(model.parse("", stages), null);
  assert.equal(model.parse(null, stages), null);
  // An item's id may itself hold a slash.
  const odd = [{ id: "goal", items: [item("a/b", "goal", null)] }];
  assert.deepEqual(model.parse("goal/a/b", odd), {
    stage: "goal",
    item: "a/b",
  });
});

test("used by follows the snapshot's own edges", () => {
  const nodes = [
    { id: "main", uses: ["a", "b"] },
    { id: "a", uses: ["b"] },
    { id: "b" },
  ];
  assert.deepEqual(model.usedBy(nodes, "b"), ["main", "a"]);
  assert.deepEqual(model.usedBy(nodes, "main"), []);
});

test("Partner conversations become one item per thread, newest first", () => {
  const turns = [
    {
      thread: "t1",
      question: "First?",
      ref: "a",
      created: "2026-12-01T10:00:00Z",
    },
    {
      thread: "t2",
      question: "Other?",
      ref: null,
      created: "2026-12-02T10:00:00Z",
    },
    {
      thread: "t1",
      question: "Again?",
      ref: "a",
      created: "2026-12-03T10:00:00Z",
    },
  ];
  const items = model.conversations(turns);
  assert.deepEqual(
    items.map((i) => [i.ref, i.title, i.turns, i.about]),
    [
      ["thread:t1", "First?", 2, "a"],
      ["thread:t2", "Other?", 1, null],
    ],
  );
  assert.equal(items[0].group, "conversation");
  assert.equal(items[0].created, "2026-12-01T10:00:00Z");
  assert.equal(items[0].path, null);
  assert.deepEqual(model.conversations(undefined), []);
});

test("a stage fills the graph with the graph's own values", () => {
  const stage = {
    id: "certificates",
    items: [
      item("a", "checked by Lean", path("established", "established")),
      item(
        "b",
        "Lean, not compared with the words",
        path("not_applicable", "established"),
      ),
      item("c", "no Lean yet", path("established", "missing")),
      item("d", "check again", path("established", "failed")),
      item("q", "question", null),
    ],
  };
  const values = model.stageValues(stage);
  assert.deepEqual(
    [...values],
    [
      ["claim:a", "established"],
      ["claim:b", "partial"],
      ["claim:c", "missing"],
      ["claim:d", "failed"],
    ],
  );
  // A group without its own value takes the value of the row's tone.
  assert.equal(
    model.stageValue(item("p", "plan", path("established", "missing"))),
    "partial",
  );
  assert.equal(
    model.stageValue(item("p", "goal", path("missing", "missing"))),
    "missing",
  );
  assert.equal(model.stageValue(item("q", "question", null)), null);
  assert.deepEqual(model.stageValues(null), new Map());
});

test("the legend counts each group of a stage with its fill", () => {
  const stage = {
    items: [
      item("a", "proved", path("established", "established")),
      item("b", "open", path("missing", "missing")),
      item("c", "proved", path("established", "missing")),
      item("q", "question", null),
    ],
  };
  assert.deepEqual(model.legend(stage), [
    { group: "question", label: "Open questions", count: 1, value: null },
    { group: "open", label: "Open", count: 1, value: "missing" },
    { group: "proved", label: "Proved", count: 2, value: "established" },
  ]);
  assert.deepEqual(model.legend(undefined), []);
});

test("a statement opens in the stage asked for, else where it lives", () => {
  const all = [
    { id: "goal", items: [item("main", "goal", null)] },
    { id: "experiment", items: [item("search", "computation", null)] },
    {
      id: "results",
      items: [item("main", "open", null), item("x", "proved", null)],
    },
    { id: "certificates", items: [item("x", "checked by Lean", null)] },
  ];
  assert.equal(model.stageOf(all, "x", "certificates"), "certificates");
  assert.equal(model.stageOf(all, "x", "goal"), "results");
  assert.equal(model.stageOf(all, "x", null), "results");
  assert.equal(model.stageOf(all, "search", "results"), "experiment");
  assert.equal(model.stageOf(all, "main", "goal"), "goal");
  assert.equal(model.stageOf(all, "gone", "results"), null);
});
