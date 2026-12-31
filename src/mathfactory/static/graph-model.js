"use strict";
// What the cockpit shows, computed from the research graph. Pure: no page, no
// requests. The browser and the Node unit tests load the same file.
const graphModel = (() => {
  const WORDS = {
    established: "established",
    partial: "partial",
    missing: "missing",
    stale: "stale",
    disputed: "disputed",
    failed: "failed",
    unknown: "unknown",
    not_applicable: "not applicable",
  };
  // One character per value for the facet strip. The position in the strip
  // names the facet, so the strip reads without colour.
  const MARKS = {
    established: "■",
    partial: "◧",
    missing: "□",
    stale: "◌",
    disputed: "?",
    failed: "✕",
    unknown: "·",
    not_applicable: "–",
  };

  // The value that counts: closed over dependencies where the facet closes.
  const effective = (facet) => facet.closed || facet.value;

  function model(graph) {
    const nodes = new Map(graph.nodes.map((n) => [n.id, n]));
    const claims = graph.nodes.filter((n) => n.type === "claim");
    const problem = graph.nodes.find((n) => n.type === "problem") || null;
    const uses = new Map(claims.map((c) => [c.id, []])),
      users = new Map(claims.map((c) => [c.id, []])),
      around = new Map(claims.map((c) => [c.id, []]));
    for (const edge of graph.edges) {
      const from = nodes.get(edge.source),
        to = nodes.get(edge.target);
      if (!from || !to) continue;
      if (from.type === "claim" && to.type === "claim") {
        // Between two statements only a dependency that counts is drawn.
        if (edge.type === "depends_on" && edge.counts) {
          uses.get(from.id).push(to.id);
          users.get(to.id).push(from.id);
        }
      } else if (from.type === "claim") around.get(from.id).push({ edge, node: to });
    }
    return {
      graph,
      nodes,
      claims,
      problem,
      uses,
      users,
      around,
      facets: graph.rules.facets,
      levels: Object.keys(graph.rules.levels),
      edges: new Map(graph.edges.map((e) => [e.id, e])),
    };
  }

  // Input for the layout: what a statement uses stands to its left.
  // With `only`, the picture holds just those statements.
  function layoutInput(m, only) {
    const edges = [];
    for (const [id, used] of m.uses)
      if (!only || only.has(id))
        for (const from of used)
          if (!only || only.has(from)) edges.push({ from, to: id });
    return {
      nodes: m.claims.filter((c) => !only || only.has(c.id)).map((c) => ({ id: c.id })),
      edges,
    };
  }

  // Folding. A large graph is read from its goals: a statement is shown when
  // it is a root, or when an open statement that is shown uses it. Closing a
  // statement folds away what only it brought into the picture. Its closed
  // facet values already speak for everything folded below it.

  // Where reading starts: the goals. Statements that no goal rests on and
  // that nothing uses are off the route and join only when asked for.
  function roots(m, offRoute) {
    const goals = [],
      loose = [];
    for (const c of m.claims)
      if (c.attrs.is_goal) goals.push(c.id);
      else if (!m.users.get(c.id).length) loose.push(c.id);
    return goals.length && !offRoute ? goals : [...goals, ...loose];
  }
  function offRoute(m) {
    return m.claims.some((c) => c.attrs.is_goal) ? roots(m, true).length - roots(m, false).length : 0;
  }
  function shown(m, open, off) {
    const seen = new Set(roots(m, off)),
      todo = [...seen];
    while (todo.length) {
      const id = todo.pop();
      if (!open.has(id)) continue;
      for (const used of m.uses.get(id))
        if (!seen.has(used)) {
          seen.add(used);
          todo.push(used);
        }
    }
    return seen;
  }
  // Opens statements breadth-first from the roots while the picture stays
  // within the budget. The first statement is opened whatever its size.
  function opening(m, budget, off) {
    const open = new Set(),
      seen = new Set(roots(m, off)),
      queue = [...seen];
    while (queue.length) {
      const id = queue.shift();
      const fresh = m.uses.get(id).filter((used) => !seen.has(used));
      if (open.size && seen.size + fresh.length > budget) continue;
      open.add(id);
      for (const used of fresh) {
        seen.add(used);
        queue.push(used);
      }
    }
    return open;
  }
  // How many statements are folded away below a shown statement: what it
  // reaches through statements that are not shown. What lies below another
  // shown statement is counted there. Zero means unfolding would show nothing.
  function folded(m, seen, id) {
    let count = 0;
    const done = new Set([id]),
      todo = [...m.uses.get(id)];
    while (todo.length) {
      const next = todo.pop();
      if (done.has(next)) continue;
      done.add(next);
      if (seen.has(next)) continue;
      count++;
      todo.push(...m.uses.get(next));
    }
    return count;
  }
  // What must be opened so that a statement comes into the picture: the
  // shortest chain of users up to something shown. Null when no shown
  // statement rests on it, which means it is off the route.
  function reveal(m, open, off, id) {
    const seen = shown(m, open, off);
    if (seen.has(id)) return new Set(open);
    const from = new Map([[id, null]]),
      queue = [id];
    while (queue.length) {
      const next = queue.shift();
      for (const user of m.users.get(next)) {
        if (from.has(user)) continue;
        from.set(user, next);
        if (seen.has(user)) {
          const wider = new Set(open);
          for (let step = user; step !== id; step = from.get(step)) wider.add(step);
          return wider;
        }
        queue.push(user);
      }
    }
    return null;
  }

  function strip(m, node) {
    return m.facets.map((f) => {
      const value = effective(node.facets[f.id]);
      return { id: f.id, label: f.label, value, mark: MARKS[value] };
    });
  }

  // What is docked to a statement, grouped for the node card and the inspector.
  function satellites(m, id) {
    const groups = { evidence: [], artifact: [] };
    for (const item of m.around.get(id) || [])
      if (groups[item.node.type]) groups[item.node.type].push(item);
    for (const list of Object.values(groups))
      list.sort((a, b) => (a.node.id < b.node.id ? -1 : 1));
    return groups;
  }

  // Everything a statement rests on, and what blocks it.
  function trace(m, id) {
    const upstream = new Set(),
      todo = [...(m.uses.get(id) || [])];
    while (todo.length) {
      const next = todo.pop();
      if (upstream.has(next)) continue;
      upstream.add(next);
      todo.push(...m.uses.get(next));
    }
    const frontier = new Set();
    const node = m.nodes.get(id);
    for (const facet of Object.values(node?.facets || {}))
      for (const block of facet.frontier) frontier.add(block.node);
    return { upstream, frontier };
  }

  // The statements that keep the problem from a level, with the reasons.
  function blocking(m, level) {
    const found = new Map();
    if (!m.problem) return found;
    for (const facet of m.problem.levels[level]?.missing || [])
      for (const block of m.problem.facets[facet].frontier) {
        if (!found.has(block.node)) found.set(block.node, []);
        found.get(block.node).push(block);
      }
    return found;
  }

  // How a lens fills a statement: one value, or null when the lens does not apply.
  function lensValue(m, node, lens) {
    if (lens === "status") return null;
    if (lens === "stale")
      return Object.values(node.facets).some((f) => effective(f) === "stale")
        ? "stale"
        : "not_applicable";
    if (lens.startsWith("level:")) {
      const rung = node.levels[lens.slice(6)];
      return rung ? (rung.holds ? "established" : "missing") : null;
    }
    return node.facets[lens] ? effective(node.facets[lens]) : null;
  }

  // Reading order for the list twin: by layer, then by row.
  function rows(m, placed) {
    const at = new Map(placed.nodes.map((n) => [n.id, n]));
    return m.claims
      .filter((c) => at.has(c.id))
      .sort(
        (a, b) =>
          at.get(a.id).layer - at.get(b.id).layer ||
          at.get(a.id).y - at.get(b.id).y,
      );
  }

  // Arrow keys follow edges: left to what it uses, right to what uses it,
  // up and down inside the layer. The nearest candidate by height wins.
  function step(m, placed, id, direction) {
    const at = new Map(placed.nodes.map((n) => [n.id, n]));
    const here = at.get(id);
    if (!here) return null;
    let candidates;
    if (direction === "left") candidates = m.uses.get(id).filter((c) => at.has(c));
    else if (direction === "right")
      candidates = m.users.get(id).filter((c) => at.has(c));
    else {
      const column = placed.nodes
        .filter((n) => n.layer === here.layer)
        .sort((a, b) => a.y - b.y);
      const next = column[column.indexOf(here) + (direction === "down" ? 1 : -1)];
      return next ? next.id : null;
    }
    return (
      candidates
        .slice()
        .sort(
          (a, b) =>
            Math.abs(at.get(a).y - here.y) - Math.abs(at.get(b).y - here.y) ||
            (a < b ? -1 : 1),
        )[0] || null
    );
  }

  function find(m, query) {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    return m.claims
      .filter((c) =>
        [c.id.slice(6), c.title, c.kind, c.attrs.status]
          .join(" ")
          .toLowerCase()
          .includes(q),
      )
      .map((c) => c.id);
  }

  // Plain words for one facet of one node, for the inspector and the list.
  function describe(m, node, facetId) {
    const facet = node.facets[facetId];
    const value = effective(facet);
    return {
      value,
      word: WORDS[value],
      own: facet.closed && facet.closed !== facet.value ? WORDS[facet.value] : null,
      reason: facet.reason,
      scope: facet.scope || null,
      count:
        facet.applicable === null || facet.applicable === undefined
          ? null
          : facet.established + " of " + facet.applicable,
      support: facet.path.map((key) => {
        const edge = m.edges.get(key);
        return { edge, node: m.nodes.get(edge.target) };
      }),
      blocked: facet.frontier.map((b) => ({ ...b, title: m.nodes.get(b.node)?.title })),
    };
  }

  return {
    WORDS,
    MARKS,
    effective,
    model,
    layoutInput,
    roots,
    offRoute,
    shown,
    opening,
    folded,
    reveal,
    strip,
    satellites,
    trace,
    blocking,
    lensValue,
    rows,
    step,
    find,
    describe,
  };
})();
if (typeof module !== "undefined") module.exports = graphModel;
