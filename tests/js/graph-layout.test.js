"use strict";
const assert = require("node:assert/strict");
const { test } = require("node:test");
const { layout, fit } = require("../../src/mathfactory/static/graph-layout.js");

const ids = (n) => Array.from({ length: n }, (_, i) => ({ id: "s" + String(i).padStart(3, "0") }));
// A seeded generator: every statement uses up to `fan` earlier ones.
function random(n, fan, seed = 1) {
  let s = seed;
  const next = () => (s = (s * 1103515245 + 12345) % 2147483648) / 2147483648;
  const nodes = ids(n),
    edges = [];
  for (let i = 1; i < n; i++)
    for (let k = 0; k < fan; k++)
      edges.push({ from: nodes[Math.max(0, i - 1 - Math.floor(next() * 12))].id, to: nodes[i].id });
  return { nodes, edges };
}
const diamond = {
  nodes: ["a", "b", "c", "d"].map((id) => ({ id })),
  edges: [
    { from: "a", to: "b" },
    { from: "a", to: "c" },
    { from: "b", to: "d" },
    { from: "c", to: "d" },
  ],
};
const byId = (placed) => new Map(placed.nodes.map((n) => [n.id, n]));

test("what a statement uses stands to its left and nothing overlaps", () => {
  for (const g of [diamond, random(60, 3), random(120, 2, 7)]) {
    const placed = layout(g.nodes, g.edges);
    const at = byId(placed);
    for (const e of g.edges)
      if (e.from !== e.to) assert.ok(at.get(e.from).layer < at.get(e.to).layer);
    const columns = new Map();
    for (const n of placed.nodes) {
      assert.ok(n.x > 0 && n.y > 0 && n.x < placed.width && n.y < placed.height);
      if (!columns.has(n.layer)) columns.set(n.layer, []);
      columns.get(n.layer).push(n.y);
    }
    for (const ys of columns.values()) {
      ys.sort((a, b) => a - b);
      for (let i = 1; i < ys.length; i++) assert.ok(ys[i] - ys[i - 1] >= 90 + 20 - 0.2);
    }
  }
  assert.equal(layout(diamond.nodes, diamond.edges).crossings, 0);
});

test("the same input gives identical coordinates, in any order", () => {
  const g = random(80, 3, 3);
  const first = JSON.stringify(layout(g.nodes, g.edges));
  assert.equal(JSON.stringify(layout(g.nodes, g.edges)), first);
  const shuffled = layout(g.nodes.slice().reverse(), g.edges.slice().reverse());
  assert.equal(JSON.stringify(shuffled), first);
  // Duplicate and dangling edges change nothing.
  const noisy = [...g.edges, g.edges[0], { from: "nowhere", to: "s001" }, { from: "s002", to: "s002" }];
  assert.equal(JSON.stringify(layout(g.nodes, noisy)), first);
});

test("adding a statement that nothing uses moves no other statement to another layer", () => {
  for (const seed of [1, 2, 3, 4, 5]) {
    const g = random(50, 3, seed);
    const before = byId(layout(g.nodes, g.edges));
    // The new statement hangs on one that is already used. Hanging it on a
    // statement that nothing used before changes that statement's role, and
    // then what it uses may move.
    const used = new Set(g.edges.map((e) => e.from));
    for (const anchor of ["s000", "s010", "s020", "s035"].filter((id) => used.has(id))) {
      const after = byId(
        layout([...g.nodes, { id: "zz-new" }], [...g.edges, { from: anchor, to: "zz-new" }]),
      );
      for (const [id, n] of before) {
        assert.equal(after.get(id).layer, n.layer, id);
        assert.equal(after.get(id).x, n.x, id);
      }
      assert.ok(after.get("zz-new").layer > after.get(anchor).layer);
    }
  }
  // In a small picture the others also keep their order.
  const more = layout(
    [...diamond.nodes, { id: "e" }],
    [...diamond.edges, { from: "b", to: "e" }],
  );
  const order = (placed, layer) =>
    placed.nodes.filter((n) => n.layer === layer).sort((a, b) => a.y - b.y).map((n) => n.id);
  assert.deepEqual(order(more, 1), order(layout(diamond.nodes, diamond.edges), 1));
});

test("a circular argument is laid out and named, not looped over", () => {
  const placed = layout(
    ["a", "b", "c"].map((id) => ({ id })),
    [
      { from: "a", to: "b" },
      { from: "b", to: "a" },
      { from: "a", to: "c" },
    ],
  );
  assert.deepEqual(placed.cyclic, ["a", "b", "c"]);
  assert.equal(placed.nodes.length, 3);
});

test("long dependencies get routing points, or none when the view asks for stubs", () => {
  const chain = {
    nodes: ["a", "b", "c", "d", "e"].map((id) => ({ id })),
    edges: [
      { from: "a", to: "b" },
      { from: "b", to: "c" },
      { from: "c", to: "d" },
      { from: "d", to: "e" },
      { from: "a", to: "e" },
    ],
  };
  const routed = layout(chain.nodes, chain.edges).edges.find((e) => e.from === "a" && e.to === "e");
  assert.equal(routed.points.length, 5);
  assert.equal(routed.long, false);
  const stubbed = layout(chain.nodes, chain.edges, { longSpan: 2 });
  const long = stubbed.edges.find((e) => e.from === "a" && e.to === "e");
  assert.equal(long.long, true);
  assert.equal(long.points.length, 2);
  assert.ok(stubbed.height <= layout(chain.nodes, chain.edges).height);
});

test("fit keeps order and spacing and stays close to what was wanted", () => {
  assert.deepEqual(fit([100, 300], [50, 50], 10), [100, 300]);
  const packed = fit([100, 100, 100], [50, 50, 50], 10);
  assert.deepEqual(packed, [40, 100, 160]);
  const pushed = fit([0, 500, 10], [20, 20, 20], 0);
  for (let i = 1; i < pushed.length; i++) assert.ok(pushed[i] - pushed[i - 1] >= 20);
});

test("five hundred statements are laid out quickly", () => {
  const g = random(500, 4);
  const started = performance.now();
  const placed = layout(g.nodes, g.edges, { longSpan: 2 });
  assert.equal(placed.nodes.length, 500);
  assert.ok(performance.now() - started < 3000);
});
