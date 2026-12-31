"use strict";
// Layered layout for the research graph. A pure function of its input: the same
// nodes and edges give the same coordinates, in the browser and in Node.
//
// Dependencies point left to right: what a statement uses is to its left.
//   1. Layers by longest path, then sources are pulled next to their first user.
//   2. Long edges get one routing point per layer they cross.
//   3. The order inside a layer is improved by barycenter sweeps and by swapping
//      neighbours, and the order with the fewest crossings is kept.
//      An edge that would cross more layers than `longSpan` gets no routing
//      points: it is returned as `long` and the view draws it on demand.
//   4. Vertical positions are the least-squares fit to the neighbours' positions
//      that keeps the order and the spacing.
const graphLayout = (() => {
  const SWEEPS = 24;

  function layers(ids, uses, users) {
    // Kahn's algorithm in id order. What is left afterwards lies on a cycle.
    const level = new Map(),
      pending = new Map(ids.map((id) => [id, uses.get(id).length])),
      order = [];
    const queue = ids.filter((id) => !pending.get(id));
    for (const id of queue) {
      order.push(id);
      level.set(id, Math.max(0, ...uses.get(id).map((u) => level.get(u) + 1)));
      for (const next of users.get(id)) {
        pending.set(next, pending.get(next) - 1);
        if (!pending.get(next)) queue.push(next);
      }
    }
    // Pull a statement right up to its first user, so shared definitions do not
    // all pile up in the first layer with long edges across the picture.
    // A statement that nothing uses does not hold the others back: it is placed
    // last, right after what it uses. Adding such a statement moves no other.
    const leaf = (id) => !users.get(id).length;
    for (const id of order.slice().reverse()) {
      const after = users.get(id).filter((u) => level.has(u) && !leaf(u));
      if (after.length && !leaf(id))
        level.set(id, Math.min(...after.map((u) => level.get(u))) - 1);
    }
    for (const id of order)
      if (leaf(id))
        level.set(id, Math.max(0, ...uses.get(id).map((u) => level.get(u) + 1)));
    const cyclic = ids.filter((id) => !level.has(id));
    const last = Math.max(-1, ...level.values()) + 1;
    for (const id of cyclic) level.set(id, last);
    return { level, cyclic };
  }

  // Crossings between two neighbouring layers: inversions of the right-hand
  // positions when the links are sorted by their left-hand position.
  function crossings(columns, links) {
    let total = 0;
    for (let i = 1; i < columns.length; i++) {
      const at = new Map(columns[i].map((n, k) => [n, k]));
      const ends = [];
      columns[i - 1].forEach((n) => {
        const targets = (links.right.get(n) || []).map((t) => at.get(t));
        targets.sort((a, b) => a - b);
        ends.push(...targets);
      });
      // Count inversions with a Fenwick tree.
      const tree = new Array(columns[i].length + 1).fill(0);
      for (let k = ends.length - 1; k >= 0; k--) {
        for (let j = ends[k]; j > 0; j -= j & -j) total += tree[j];
        for (let j = ends[k] + 1; j < tree.length; j += j & -j) tree[j]++;
      }
    }
    return total;
  }

  // Crossings among the links of two neighbours in one layer, a above b.
  function pair(a, b, links, at) {
    let total = 0;
    for (const side of [links.left, links.right]) {
      const first = side.get(a),
        second = side.get(b);
      if (!first || !second) continue;
      for (const m of first) for (const n of second) if (at.get(m) > at.get(n)) total++;
    }
    return total;
  }

  function improve(columns, links) {
    const at = new Map();
    const place = (column) => column.forEach((n, k) => at.set(n, k));
    columns.forEach(place);
    const sortBy = (column, neighbours) => {
      const key = new Map(
        column.map((n, k) => {
          const near = neighbours.get(n) || [];
          const mean = near.length
            ? near.reduce((s, m) => s + at.get(m), 0) / near.length
            : k;
          return [n, mean];
        }),
      );
      // Array.prototype.sort is stable: equal keys keep their order.
      column.sort((a, b) => key.get(a) - key.get(b));
      place(column);
    };
    let best = columns.map((c) => c.slice()),
      least = crossings(columns, links);
    for (let sweep = 0, idle = 0; sweep < SWEEPS && least && idle < 4; sweep++) {
      if (sweep % 2 === 0)
        for (let i = 1; i < columns.length; i++) sortBy(columns[i], links.left);
      else
        for (let i = columns.length - 2; i >= 0; i--)
          sortBy(columns[i], links.right);
      // Swap neighbours while that removes crossings.
      for (let again = true, rounds = 0; again && rounds < 8; rounds++) {
        again = false;
        for (const column of columns)
          for (let k = 0; k + 1 < column.length; k++) {
            const a = column[k],
              b = column[k + 1];
            if (pair(b, a, links, at) < pair(a, b, links, at)) {
              column[k] = b;
              column[k + 1] = a;
              at.set(b, k);
              at.set(a, k + 1);
              again = true;
            }
          }
      }
      const now = crossings(columns, links);
      idle++;
      if (now < least) {
        least = now;
        best = columns.map((c) => c.slice());
        idle = 0;
      }
    }
    return { columns: best, crossings: least };
  }

  // Two deterministic starting orders: by id, and by a walk from the first
  // layer that keeps the users of one statement together. The better one wins.
  function order(columns, links) {
    const byId = improve(
      columns.map((c) => c.slice()),
      links,
    );
    if (!byId.crossings) return byId;
    const rank = new Map();
    const walk = (n) => {
      if (rank.has(n)) return;
      rank.set(n, rank.size);
      for (const next of links.right.get(n) || []) walk(next);
    };
    for (const column of columns) for (const n of column) walk(n);
    const byWalk = improve(
      columns.map((c) => c.slice().sort((a, b) => rank.get(a) - rank.get(b))),
      links,
    );
    return byWalk.crossings < byId.crossings ? byWalk : byId;
  }

  // Positions closest to the wanted ones that keep the order and the spacing:
  // pool neighbouring items whenever one would overtake the other.
  function fit(wanted, sizes, gap) {
    const blocks = [];
    let offset = 0;
    wanted.forEach((want, i) => {
      const shift = offset + sizes[i] / 2;
      offset += sizes[i] + gap;
      blocks.push({ sum: want - shift, count: 1, first: i });
      while (blocks.length > 1) {
        const b = blocks[blocks.length - 1],
          a = blocks[blocks.length - 2];
        if (a.sum / a.count <= b.sum / b.count) break;
        a.sum += b.sum;
        a.count += b.count;
        blocks.pop();
      }
    });
    const out = new Array(wanted.length);
    offset = 0;
    let block = 0;
    wanted.forEach((_, i) => {
      if (block + 1 < blocks.length && blocks[block + 1].first === i) block++;
      out[i] = blocks[block].sum / blocks[block].count + offset + sizes[i] / 2;
      offset += sizes[i] + gap;
    });
    return out;
  }

  function layout(nodes, edges, options = {}) {
    const o = {
      width: 224,
      height: 90,
      layerGap: 96,
      rowGap: 20,
      bendHeight: 14,
      margin: 24,
      longSpan: Infinity,
      ...options,
    };
    const ids = nodes.map((n) => n.id).sort();
    const known = new Set(ids);
    const uses = new Map(ids.map((id) => [id, []])),
      users = new Map(ids.map((id) => [id, []]));
    const seen = new Set();
    const real = [];
    for (const e of edges
      .slice()
      .sort((a, b) => (a.from + ">" + a.to < b.from + ">" + b.to ? -1 : 1))) {
      const key = e.from + ">" + e.to;
      if (!known.has(e.from) || !known.has(e.to) || e.from === e.to) continue;
      if (seen.has(key)) continue;
      seen.add(key);
      uses.get(e.to).push(e.from);
      users.get(e.from).push(e.to);
      real.push(e);
    }
    const { level, cyclic } = layers(ids, uses, users);
    const depth = Math.max(0, ...level.values());
    const columns = Array.from({ length: depth + 1 }, () => []);
    for (const id of ids) columns[level.get(id)].push(id);
    // Links between neighbouring layers, through routing points where needed.
    const links = { left: new Map(), right: new Map() };
    const link = (a, b) => {
      if (!links.right.has(a)) links.right.set(a, []);
      if (!links.left.has(b)) links.left.set(b, []);
      links.right.get(a).push(b);
      links.left.get(b).push(a);
    };
    const routes = [];
    const bends = new Set();
    for (const e of real) {
      const a = level.get(e.from),
        b = level.get(e.to);
      const chain = [e.from];
      const long = b - a > o.longSpan;
      // An edge inside one layer or backwards only occurs on a cycle.
      if (b > a && !long) {
        for (let i = a + 1; i < b; i++) {
          const bend = `${e.from}>${e.to}@${i}`;
          bends.add(bend);
          columns[i].push(bend);
          link(chain[chain.length - 1], bend);
          chain.push(bend);
        }
        link(chain[chain.length - 1], e.to);
      }
      chain.push(e.to);
      routes.push({ from: e.from, to: e.to, chain, long });
    }
    const ordered = order(columns, links);
    const size = (n) => (bends.has(n) ? o.bendHeight : o.height);
    const y = new Map();
    for (const column of ordered.columns) {
      let top = 0;
      for (const n of column) {
        y.set(n, top + size(n) / 2);
        top += size(n) + o.rowGap;
      }
    }
    const pull = (column, near) => {
      const wanted = column.map((n) => {
        const around = near.flatMap((side) => side.get(n) || []);
        return around.length
          ? around.reduce((s, m) => s + y.get(m), 0) / around.length
          : y.get(n);
      });
      fit(wanted, column.map(size), o.rowGap).forEach((v, k) =>
        y.set(column[k], v),
      );
    };
    for (let pass = 0; pass < 6; pass++) {
      for (let i = 1; i < ordered.columns.length; i++)
        pull(ordered.columns[i], [links.left]);
      for (let i = ordered.columns.length - 2; i >= 0; i--)
        pull(ordered.columns[i], [links.right]);
    }
    for (const column of ordered.columns) pull(column, [links.left, links.right]);
    const top = Math.min(...[...y.entries()].map(([n, v]) => v - size(n) / 2));
    const x = (i) => o.margin + i * (o.width + o.layerGap) + o.width / 2;
    const round = (v) => Math.round(v * 10) / 10;
    const at = new Map(
      [...y.keys()].map((n) => [
        n,
        {
          x: x(level.has(n) ? level.get(n) : Number(n.slice(n.lastIndexOf("@") + 1))),
          y: round(y.get(n) - top + o.margin),
        },
      ]),
    );
    const bottom = Math.max(
      o.margin,
      ...[...at.entries()].map(([n, p]) => p.y + size(n) / 2),
    );
    return {
      width: x(depth) + o.width / 2 + o.margin,
      height: bottom + o.margin,
      crossings: ordered.crossings,
      cyclic,
      nodes: ids.map((id) => ({
        id,
        layer: level.get(id),
        row: ordered.columns[level.get(id)].filter((n) => !bends.has(n)).indexOf(id),
        ...at.get(id),
      })),
      edges: routes.map((r) => ({
        from: r.from,
        to: r.to,
        long: r.long,
        points: r.chain.map((n) => at.get(n)),
      })),
    };
  }

  return { layout, fit, crossings };
})();
if (typeof module !== "undefined") module.exports = graphLayout;
