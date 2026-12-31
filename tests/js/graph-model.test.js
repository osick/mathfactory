"use strict";
const assert = require("node:assert/strict");
const { test } = require("node:test");
const gm = require("../../src/mathfactory/static/graph-model.js");
const { layout } = require("../../src/mathfactory/static/graph-layout.js");
// Derived by the server from a labelled synthetic project. A Python test keeps
// this file equal to what the server derives today.
const graph = require("../fixtures/graph-synthetic.json");

const m = gm.model(graph);
const input = gm.layoutInput(m);
const placed = layout(input.nodes, input.edges);

test("only proof dependencies that count shape the picture", () => {
  assert.equal(m.claims.length, 5);
  assert.deepEqual(m.uses.get("claim:T").sort(), ["claim:L", "claim:M"]);
  assert.deepEqual(m.users.get("claim:D").sort(), ["claim:L", "claim:M", "claim:X"]);
  assert.deepEqual(m.uses.get("claim:X"), ["claim:D"]);
  assert.ok(!("lineage" in m));
});

test("an edge between two statements that is no dependency is left aside", () => {
  // No source in the program makes such an edge today. One that arrives all
  // the same, from a newer server, changes nothing in the picture.
  const odd = structuredClone(graph);
  const like = odd.edges.find((e) => e.type === "depends_on");
  const between = { ...like, counts: false, source: "claim:X", target: "claim:T" };
  odd.edges.push(
    { ...between, id: "odd:1", type: "related_to", family: "inventory" },
    { ...between, id: "odd:2", authority: "unsigned" },
    { ...between, id: "odd:3", type: "related_to", family: "inventory", counts: true },
  );
  const o = gm.model(odd);
  assert.deepEqual(o.uses.get("claim:X"), ["claim:D"]);
  assert.deepEqual(o.users.get("claim:T"), m.users.get("claim:T"));
  assert.deepEqual(o.around.get("claim:X"), m.around.get("claim:X"));
  assert.deepEqual(gm.layoutInput(o), input);
});

test("the strip shows the closed value of every facet in the rule order", () => {
  const strip = gm.strip(m, m.nodes.get("claim:T"));
  assert.deepEqual(
    strip.map((s) => s.id),
    graph.rules.facets.map((f) => f.id),
  );
  const proved = strip.find((s) => s.id === "proved");
  // T itself is reviewed. It rests on M, whose review is stale.
  assert.equal(m.nodes.get("claim:T").facets.proved.value, "established");
  assert.equal(proved.value, "stale");
  assert.equal(proved.mark, gm.MARKS.stale);
  assert.equal(new Set(Object.values(gm.MARKS)).size, Object.keys(gm.MARKS).length);
});

test("describe names the value, the support and what blocks", () => {
  const theorem = m.nodes.get("claim:T");
  const proved = gm.describe(m, theorem, "proved");
  assert.equal(proved.word, "stale");
  assert.equal(proved.own, "established");
  assert.deepEqual(proved.blocked.map((b) => b.node), ["claim:M"]);
  assert.equal(proved.blocked[0].title, "Synthetic M");
  const lemma = gm.describe(m, m.nodes.get("claim:L"), "certified");
  assert.equal(lemma.word, "established");
  assert.equal(lemma.support[0].edge.authority, "harness");
  assert.equal(lemma.support[0].node.type, "evidence");
  const problem = gm.describe(m, m.problem, "proved");
  assert.equal(problem.count, "2 of 3");
  assert.equal(gm.describe(m, theorem, "proved").count, null);
});

test("trace and blocking find what a statement and a level rest on", () => {
  const traced = gm.trace(m, "claim:T");
  assert.deepEqual([...traced.upstream].sort(), ["claim:D", "claim:L", "claim:M"]);
  assert.ok(traced.frontier.has("claim:M"));
  const blocks = gm.blocking(m, "solved");
  assert.deepEqual([...blocks.keys()], ["claim:M"]);
  assert.equal(gm.blocking(m, "no-such-level").size, 0);
});

test("a lens gives one value per statement", () => {
  const theorem = m.nodes.get("claim:T"),
    lemma = m.nodes.get("claim:L");
  assert.equal(gm.lensValue(m, theorem, "status"), null);
  assert.equal(gm.lensValue(m, theorem, "proved"), "stale");
  assert.equal(gm.lensValue(m, lemma, "proved"), "established");
  assert.equal(gm.lensValue(m, theorem, "stale"), "stale");
  assert.equal(gm.lensValue(m, lemma, "stale"), "not_applicable");
  assert.equal(gm.lensValue(m, lemma, "level:solved"), "established");
  assert.equal(gm.lensValue(m, theorem, "level:solved"), "missing");
  // A lens the page does not know fills no card.
  assert.equal(gm.lensValue(m, theorem, "lineage"), null);
});

test("docked objects are grouped: records, and files and declarations", () => {
  const docked = gm.satellites(m, "claim:T");
  assert.deepEqual(Object.keys(docked), ["evidence", "artifact"]);
  assert.equal(docked.evidence.length, 1);
  assert.ok(gm.satellites(m, "claim:L").artifact.length >= 2);
});

test("keys follow dependencies and the list twin reads layer by layer", () => {
  const order = gm.rows(m, placed).map((c) => c.id);
  assert.equal(order[0], "claim:D");
  assert.equal(order.length, 5);
  assert.equal(gm.step(m, placed, "claim:T", "left") !== null, true);
  assert.ok(m.uses.get("claim:T").includes(gm.step(m, placed, "claim:T", "left")));
  assert.equal(gm.step(m, placed, "claim:L", "right"), "claim:T");
  assert.equal(gm.step(m, placed, "claim:D", "left"), null);
  const column = placed.nodes.filter((n) => n.layer === 1).sort((a, b) => a.y - b.y);
  assert.equal(gm.step(m, placed, column[0].id, "down"), column[1].id);
  assert.equal(gm.step(m, placed, column[0].id, "up"), null);
  assert.equal(gm.step(m, placed, "claim:absent", "left"), null);
});

test("find matches title, id, kind and status", () => {
  assert.deepEqual(gm.find(m, "conjecture"), ["claim:X"]);
  assert.deepEqual(gm.find(m, "  CLAIMED "), ["claim:M"]);
  assert.equal(gm.find(m, "synthetic").length, 5);
  assert.deepEqual(gm.find(m, ""), []);
});

// A chain a -> b -> c -> goal with a side lemma used by b and c, and one
// statement that no goal rests on. Built by hand: folding needs no state.
function chain() {
  const claim = (id, goal) => ({
    id: "claim:" + id,
    type: "claim",
    title: id,
    kind: "lemma",
    attrs: { status: "verified", is_goal: !!goal },
    facets: {},
    levels: {},
  });
  const edge = (from, to) => ({
    id: from + ">" + to,
    type: "depends_on",
    source: "claim:" + from,
    target: "claim:" + to,
    counts: true,
    authority: "harness",
  });
  return gm.model({
    rules: { facets: [], levels: {} },
    nodes: [claim("a"), claim("side"), claim("b"), claim("c"), claim("goal", true), claim("stray")],
    edges: [
      edge("goal", "c"),
      edge("c", "b"),
      edge("c", "side"),
      edge("b", "a"),
      edge("b", "side"),
      edge("stray", "a"),
    ],
  });
}
const ids = (set) => [...set].map((id) => id.slice(6)).sort();

test("reading starts at the goals, and what is off the route joins only when asked", () => {
  const g = chain();
  assert.deepEqual(gm.roots(g, false), ["claim:goal"]);
  assert.deepEqual(gm.roots(g, true), ["claim:goal", "claim:stray"]);
  assert.equal(gm.offRoute(g), 1);
  // Without a goal every statement that nothing uses is a place to start.
  for (const c of g.claims) c.attrs.is_goal = false;
  assert.deepEqual(gm.roots(g, false), ["claim:goal", "claim:stray"]);
  assert.equal(gm.offRoute(g), 0);
});

test("a statement is shown when an open shown statement uses it", () => {
  const g = chain();
  const open = new Set();
  assert.deepEqual(ids(gm.shown(g, open, false)), ["goal"]);
  open.add("claim:goal");
  assert.deepEqual(ids(gm.shown(g, open, false)), ["c", "goal"]);
  open.add("claim:c");
  assert.deepEqual(ids(gm.shown(g, open, false)), ["b", "c", "goal", "side"]);
  // b is open in memory but folded away with c: closing c hides what only c brought in.
  open.add("claim:b");
  open.delete("claim:c");
  assert.deepEqual(ids(gm.shown(g, open, false)), ["c", "goal"]);
  // Opening c again restores what was open below it.
  open.add("claim:c");
  assert.deepEqual(ids(gm.shown(g, open, false)), ["a", "b", "c", "goal", "side"]);
  assert.deepEqual(ids(gm.shown(g, open, true)), ["a", "b", "c", "goal", "side", "stray"]);
});

test("the opening stays within its budget and always opens the first statement", () => {
  const g = chain();
  assert.deepEqual(ids(gm.shown(g, gm.opening(g, 1, false), false)), ["c", "goal"]);
  assert.deepEqual(ids(gm.shown(g, gm.opening(g, 4, false), false)), ["b", "c", "goal", "side"]);
  assert.equal(gm.shown(g, gm.opening(g, 100, false), false).size, 5);
  assert.equal(gm.shown(g, gm.opening(g, 100, true), true).size, 6);
  // The server-derived fixture: everything fits.
  assert.equal(gm.shown(m, gm.opening(m, 100, true), true).size, m.claims.length);
});

test("a folded statement says how much lies below it", () => {
  const g = chain();
  const seen = gm.shown(g, new Set(["claim:goal"]), false);
  assert.equal(gm.folded(g, seen, "claim:c"), 3);
  // What lies below c is counted at c, not again at the goal.
  assert.equal(gm.folded(g, seen, "claim:goal"), 0);
  // side is shown through c, so only a is folded below b.
  const wider = gm.shown(g, new Set(["claim:goal", "claim:c"]), false);
  assert.equal(gm.folded(g, wider, "claim:b"), 1);
  assert.equal(gm.folded(g, wider, "claim:c"), 0);
  assert.equal(gm.folded(g, gm.shown(g, gm.opening(g, 100, false), false), "claim:c"), 0);
});

test("reveal opens the shortest chain down to a folded statement", () => {
  const g = chain();
  const open = new Set(["claim:goal"]);
  const wider = gm.reveal(g, open, false, "claim:side");
  // Through c directly, not through b.
  assert.deepEqual(ids(wider), ["c", "goal"]);
  assert.ok(gm.shown(g, wider, false).has("claim:side"));
  assert.deepEqual(ids(gm.reveal(g, open, false, "claim:a")), ["b", "c", "goal"]);
  // The set that was passed in is left as it was.
  assert.deepEqual(ids(open), ["goal"]);
  // Already shown: nothing more to open.
  assert.deepEqual(ids(gm.reveal(g, open, false, "claim:c")), ["goal"]);
  // Off the route: only reachable when those statements are asked for.
  assert.equal(gm.reveal(g, open, false, "claim:stray"), null);
  assert.ok(gm.shown(g, gm.reveal(g, open, true, "claim:stray"), true).has("claim:stray"));
});

test("layout input, reading order and keys keep to what is shown", () => {
  const g = chain();
  const seen = gm.shown(g, new Set(["claim:goal", "claim:c"]), false);
  const part = gm.layoutInput(g, seen);
  assert.deepEqual(part.nodes.map((n) => n.id.slice(6)).sort(), ["b", "c", "goal", "side"]);
  assert.ok(part.edges.every((e) => seen.has(e.from) && seen.has(e.to)));
  const drawn = layout(part.nodes, part.edges);
  assert.equal(gm.rows(g, drawn).length, 4);
  // b uses a and side, but a is folded away: the only way left leads to side.
  assert.equal(gm.step(g, drawn, "claim:b", "left"), "claim:side");
  assert.equal(gm.step(g, drawn, "claim:side", "left"), null);
  assert.equal(gm.step(g, drawn, "claim:c", "right"), "claim:goal");
  assert.equal(gm.layoutInput(g).nodes.length, 6);
});
