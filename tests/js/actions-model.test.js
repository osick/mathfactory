"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const model = require("../../src/mathfactory/static/actions-model.js");

const names = (offers) =>
  offers.map((o) => (o.action ?? o.record) + ":" + o.label);

test("every stage offers what MathHarness can do there", () => {
  const open = { problem: "Is it?", problem_frozen: false };
  assert.deepEqual(names(model.forStage("problem", open)), [
    "accept_problem:Accept the problem",
  ]);
  // Accepted, or nothing written yet: nothing to accept.
  assert.deepEqual(
    model.forStage("problem", { ...open, problem_frozen: true }),
    [],
  );
  const blank = "# Title\n\n## The question\n\n<!-- In your own\nwords. -->\n";
  for (const problem of [" ", blank])
    assert.deepEqual(model.forStage("problem", { problem }), []);
  assert.equal(
    model.forStage("problem", { problem: blank + "#\nIs it?" }).length,
    1,
  );
  assert.deepEqual(names(model.forStage("goal", {})), [
    "new_statement:New statement",
  ]);
  assert.deepEqual(names(model.forStage("experiment", {})), [
    "dead_end:Record a dead end",
    "decision:Record a decision",
  ]);
  assert.deepEqual(names(model.forStage("results", {})), [
    "verify:Run all machine checks",
  ]);
  assert.deepEqual(names(model.forStage("certificates", {})), [
    "verify:Run all machine checks",
  ]);
  const packet = model.forStage("reviews", {});
  assert.deepEqual(names(packet), [
    "review:Record a review",
    "packet:Review packet",
  ]);
  // Chosen in the form: the stage lists no statement of its own yet.
  assert.equal(packet[1].fields[0].type, "statement");
  assert.deepEqual(names(model.forStage("publication", {})), [
    "posting:Record a publication",
    "decision:Record a journal decision",
    "paper:Write the paper skeleton",
  ]);
  assert.deepEqual(model.forStage("nowhere", {}), []);
});

test("an item offers the actions on it", () => {
  const statement = { ref: "main", kind: "theorem" };
  const node = { id: "main", kind: "theorem" };
  assert.deepEqual(names(model.forItem("results", statement, node)), [
    "sign:Sign or reject",
    "verify:Check again",
    "review_via:Ask an agent to review",
    "dead_end:Record a dead end",
  ]);
  const [sign, , , dead] = model.forItem("results", statement, node);
  assert.deepEqual(sign.preset, { statement: "main" });
  assert.deepEqual(dead.preset, { about: "main" });
  assert.deepEqual(names(model.forItem("certificates", statement, node)), [
    "verify:Build its Lean proof",
  ]);
  assert.deepEqual(names(model.forItem("reviews", statement, node)), [
    "review:Record a review",
    "packet:Review packet",
  ]);
  assert.deepEqual(model.forItem("goal", statement, node), []);
  const computation = { ref: "search", kind: "computation" };
  assert.deepEqual(
    names(model.forItem("experiment", computation, { kind: "computation" })),
    ["verify:Run this computation"],
  );
  const question = { ref: "q1", kind: "question" };
  const [answer] = model.forItem("experiment", question, null);
  assert.equal(answer.action, "answer");
  assert.deepEqual(answer.preset, { question: "q1" });
  // A run, a conversation or nothing chosen: nothing to do through mh.
  assert.deepEqual(model.forItem("experiment", { kind: "attempt" }, null), []);
  assert.deepEqual(model.forItem("results", null, null), []);
});

test("a request carries the preset and the filled fields only", () => {
  const [, , , dead] = model.forItem(
    "results",
    { ref: "main" },
    { kind: "lemma" },
  );
  assert.deepEqual(
    model.request(dead, { title: "Sieve", text: "too weak", reopen_if: "" }),
    {
      action: "dead_end",
      statements: ["main"],
      title: "Sieve",
      text: "too weak",
    },
  );
  const [decision] = model.forStage("experiment", {}).slice(1);
  assert.deepEqual(model.request(decision, { title: "Stop", about: "" }), {
    action: "decision",
    title: "Stop",
  });
});

test("a review names its model, and none is chosen beforehand", () => {
  const [, , review] = model.forItem(
    "results",
    { ref: "m" },
    { kind: "lemma" },
  );
  assert.equal(review.action, "review_via");
  assert.deepEqual(review.preset, { statement: "m" });
  assert.deepEqual(model.missing(review, {}), ["The model that reviews"]);
  assert.deepEqual(model.request(review, { judge: '["one","a/b-1"]' }), {
    action: "review_via",
    statement: "m",
    provider: "one",
    model: "a/b-1",
  });
});

test("the form says what is missing", () => {
  const [sign] = model.forItem("results", { ref: "m" }, { kind: "lemma" });
  assert.deepEqual(model.missing(sign, { verdict: "pass" }), []);
  assert.deepEqual(model.missing(sign, { verdict: "gap", text: " " }), ["why"]);
  const [dead] = model.forStage("experiment", {});
  assert.deepEqual(model.missing(dead, { title: "x" }), ["What killed it"]);
  const [, packet] = model.forStage("reviews", {});
  assert.deepEqual(model.missing(packet, {}), ["Statement"]);
  assert.equal(model.READS.has("packet"), true);
  assert.equal(model.READS.has("sign"), false);
});

test("a record is asked for in plain words and nothing is assumed", () => {
  const [review] = model.forStage("reviews", { goals: ["main", "other"] });
  // About the goal by default; the verdict is never filled in.
  assert.equal(review.preset.statement, "main");
  assert.equal(review.preset.result, undefined);
  const given = { result: "correct", scope: "The proof", by: "someone" };
  assert.deepEqual(model.missing(review, given), [
    "Where the report is: a link, or “letter of 1 December”",
  ]);
  const named = { ...given, source: "A letter", reviewer: "A. Reviewer" };
  assert.deepEqual(model.missing(review, named), [
    "to whom the reviewer agreed to be named",
  ]);
  assert.deepEqual(model.missing(review, { ...named, consent: "group" }), []);
  assert.deepEqual(model.request(review, { ...given, source: "A letter" }), {
    form: "review",
    statement: "main",
    role: "author",
    result: "correct",
    scope: "The proof",
    by: "someone",
    source: "A letter",
  });
  // A submission has no decision to point to yet.
  const decision = model.forStage("publication", { goals: ["main"] })[1];
  assert.deepEqual(
    model.missing(decision, { ...given, result: "submitted" }),
    [],
  );
});

test("a record is shown in words before it is written", () => {
  const r = {
    dimension: "expert_review",
    scope: "The proof",
    source: "A letter",
    independent: null,
    reviewer: null,
    consent: null,
    conflict: null,
    by: "someone",
    role: "author",
  };
  assert.deepEqual(model.summary(r), [
    ["What", "The proof"],
    ["Source", "A letter"],
    ["Independent of the authors", "not known"],
    ["Recorded by", "someone, author"],
  ]);
  const named = { ...r, independent: false, reviewer: "A", consent: "group" };
  assert.deepEqual(model.summary(named).slice(2, 5), [
    ["Independent of the authors", "no"],
    ["Reviewer", "A"],
    ["Agreed to be named to", "everyone with this repository"],
  ]);
});

test("a record can be updated or withdrawn, not one that is past", () => {
  const record = {
    id: "a".repeat(64),
    dimension: "journal",
    outcome: "pending",
    scope: "A journal",
    source: null,
    by: "someone",
    role: "author",
    standing: "counts",
  };
  const item = { ref: "shared:x", kind: "record", record };
  const [o] = model.forItem("publication", item, undefined);
  assert.equal(o.label, "Update this record");
  assert.equal(o.preset.result, "submitted");
  assert.equal(o.preset.updates, record.id);
  assert.ok(!o.fields.some((f) => ["statement", "by"].includes(f.name)));
  const answers = o.fields.find((f) => f.name === "result").choices;
  assert.equal(answers.at(-1)[0], "withdrawn");
  const past = { ...item, record: { ...record, standing: "past" } };
  assert.deepEqual(model.forItem("publication", past, undefined), []);
});
