"use strict";
// The graph cockpit: one research graph, several lenses. It only reads.
// Layout and view model are pure and live in graph-layout.js and graph-model.js.
// Cytoscape.js draws the picture and moves the viewport.
// selected is a graph node id, statement the MathHarness id for the address.
// pendingStage: a stage of the Workbench to filter by when the Graph opens.
window.graphUI = {
  selected: null,
  statement: null,
  pending: null,
  pendingStage: null,
};
$("graph").onclick = () => showCockpit();

async function showCockpit() {
  window.graphUI.stop?.();
  const body = area("graph", "Research graph");
  if (!snapshot) return;
  body.classList.add("cockpit");
  const project = $("projects").value;
  const status = element("p", "Deriving state…", "meta");
  status.setAttribute("role", "status");
  body.append(status);
  let data;
  // The Workbench's stages filter the graph (ADR 0020, W3). Without them the
  // graph still works, only without the stage filters.
  const asked = snapshot;
  const staged =
    window.benchUI && bench.snapshot === asked
      ? Promise.resolve(bench.data)
      : get(
          "/api/projects/" + encodeURIComponent(project) + "/workbench",
        ).catch(() => null);
  let stages = null;
  try {
    data = await get("/api/projects/" + encodeURIComponent(project) + "/graph");
    stages = (await staged)?.stages ?? null;
  } catch (e) {
    status.textContent = "Graph unavailable · " + e.message;
    return;
  }
  // The reader may have moved on while the graph was derived.
  if (!body.isConnected || $("projects").value !== project) return;
  status.remove();
  // Nothing to draw: say what to do instead of a panel of zeros.
  if (!nodes.size) {
    body.append(firstSteps());
    return;
  }

  const m = graphModel.model(data);
  const box = { width: 224, height: 106 };
  // A graph up to this size is shown whole. A larger one opens from its goals
  // and unfolds where the reader goes.
  const WHOLE = 150,
    BUDGET = 70;
  const large = m.claims.length > WHOLE;
  const saved = JSON.parse(sessionStorage.getItem("mathfactory-graph") || "{}");
  const wantedStage = window.graphUI.pendingStage ?? saved.stage;
  window.graphUI.pendingStage = null;
  const ui = {
    lens: saved.lens || "proved",
    stage: stages?.some((s) => s.id === wantedStage) ? wantedStage : null,
    list: !!saved.list,
    far: !!saved.far,
    off: !large,
    hits: [],
    moved: false,
  };
  const keep = () =>
    sessionStorage.setItem(
      "mathfactory-graph",
      JSON.stringify({
        lens: ui.lens,
        stage: ui.stage,
        list: ui.list,
        far: ui.far,
      }),
    );
  let open = large
    ? graphModel.opening(m, BUDGET, false)
    : new Set(m.claims.map((c) => c.id));
  // What is in the picture now, where it stands, and in which reading order.
  let seen = new Set(),
    placed = { nodes: [], edges: [], width: 1, height: 1, crossings: 0 },
    at = new Map(),
    order = [],
    farLinks = new Map();
  const word = (value) => graphModel.WORDS[value];
  const short = (id) => id.slice(id.indexOf(":") + 1);
  const plural = (n, what) => n + " " + what + (n === 1 ? "" : "s");

  // --- The problem: one line of levels, one line of facets -----------------
  const head = element("section", null, "cg-problem");
  if (m.problem) {
    const ladder = element("ol", null, "cg-ladder");
    ladder.setAttribute("aria-label", "Levels");
    for (const level of m.levels) {
      const rung = m.problem.levels[level];
      const step = button(null, () => setLens("level:" + level), "cg-rung");
      step.classList.toggle("reached", rung.holds);
      step.append(
        element("strong", level),
        element(
          "span",
          rung.holds
            ? "reached"
            : "not reached · needs " + rung.missing.join(", "),
        ),
      );
      step.title = "Show what blocks this level";
      const item = element("li");
      item.append(step);
      ladder.append(item);
    }
    const title = element("div", null, "cg-title");
    title.append(element("h2", m.problem.title), ladder);
    const facets = element("dl", null, "cg-facets");
    for (const f of m.facets) {
      const d = graphModel.describe(m, m.problem, f.id);
      const cell = element("div", null, "v-" + d.value);
      cell.append(
        element("dt", f.label),
        element("dd", graphModel.MARKS[d.value] + " " + d.word),
        // The value is the problem's; the count is the route's statements
        // that have the facet. Said so, "missing · 262 of 288" is not read
        // as 262 missing.
        element("dd", d.count && d.count + " on the route", "meta"),
      );
      cell.title =
        "The problem: " +
        d.word +
        (d.count ? " · " + d.count + " statements on the route have it" : "") +
        " · " +
        d.reason;
      facets.append(cell);
    }
    head.append(title, facets);
  }
  body.append(head);
  if (data.errors.length) {
    const errors = element("details", null, "cg-errors");
    errors.append(
      element(
        "summary",
        data.errors.length +
          " disagreement(s) between the graph and its sources. MathHarness is authoritative.",
      ),
    );
    for (const e of data.errors)
      errors.append(
        element("p", (e.node ? short(e.node) + ": " : "") + e.message),
      );
    body.append(errors);
  }

  // --- Toolbar ------------------------------------------------------------
  const bar = element("div", null, "cg-bar");
  const lens = element("select");
  lens.id = "cg-lens";
  lens.setAttribute("aria-label", "Lens");
  const option = (value, label, parent = lens) => {
    const o = element("option", label);
    o.value = value;
    parent.append(o);
  };
  option("status", "MathHarness status");
  const byFacet = element("optgroup");
  byFacet.label = "One facet";
  for (const f of m.facets) option(f.id, f.label, byFacet);
  const byLevel = element("optgroup");
  byLevel.label = "What blocks a level";
  for (const level of m.levels)
    option("level:" + level, level[0].toUpperCase() + level.slice(1), byLevel);
  lens.append(byFacet, byLevel);
  option("stale", "Stale evidence");
  lens.onchange = () => setLens(lens.value);
  const views = element("span", null, "cg-views");
  const asGraph = button("Graph", () => setView(false)),
    asList = button("List", () => setView(true));
  views.append(asGraph, asList);
  const search = element("input");
  search.type = "search";
  search.id = "cg-search";
  search.placeholder = "Find a statement";
  search.setAttribute("aria-label", "Find a statement in the graph");
  const found = element("small", null, "meta");
  found.setAttribute("role", "status");
  const count = element("small", null, "meta cg-count");
  count.setAttribute("role", "status");
  const foldAll = button("Fold", () => fold(null)),
    unfoldAll = button("Unfold all", () => unfold(null)),
    off = button("Off route", () => setOff(!ui.off)),
    far = button("Far links", () => setFar(!ui.far)),
    zoomOut = button("−", () => setZoom(cy.zoom() / 1.3)),
    zoomIn = button("+", () => setZoom(cy.zoom() * 1.3)),
    fit = button("Fit", () => fitAll());
  foldAll.title = "Show only the goals and what they use directly";
  unfoldAll.title = "Show every statement";
  off.title = "Also show statements that no goal rests on";
  far.title = "Also draw dependencies across more than two layers";
  zoomOut.setAttribute("aria-label", "Zoom out");
  zoomIn.setAttribute("aria-label", "Zoom in");
  off.hidden = !large || !graphModel.offRoute(m);
  foldAll.hidden = unfoldAll.hidden = !large;
  const lensLabel = element("label", "Lens ");
  lensLabel.append(lens);
  const folding = element("span", null, "cg-views");
  folding.append(foldAll, unfoldAll, off, far);
  const zooming = element("span", null, "cg-views");
  zooming.append(zoomOut, zoomIn, fit);
  bar.append(lensLabel, views, search, found, element("span", null, "spacer"));
  bar.append(count, folding, zooming);
  // One filter per stage of the Workbench, and Everything (ADR 0020, W3).
  const filters = element("div", null, "cg-stages");
  filters.setAttribute("role", "group");
  filters.setAttribute("aria-label", "Filter by stage");
  const chips = new Map();
  const stageLegend = element("p", null, "cg-stage-legend");
  stageLegend.setAttribute("role", "status");
  if (stages) {
    const everything = button("Everything", () => setStage(null));
    chips.set(null, everything);
    filters.append(everything);
    for (const s of stages) {
      const chip = button(null, () => setStage(s.id));
      chip.dataset.stage = s.id;
      chip.title = s.name + ": " + benchModel.STATE_WORDS[s.state];
      chip.append(element("span", null, "cg-stage-dot " + s.state), s.name);
      chips.set(s.id, chip);
      filters.append(chip);
    }
    body.append(filters, bar, stageLegend);
  } else body.append(bar);
  const stageOn = () => stages?.find((s) => s.id === ui.stage) ?? null;
  let stageFill = new Map();
  function drawStageLegend() {
    for (const [id, chip] of chips)
      chip.setAttribute("aria-pressed", String(id === ui.stage));
    lens.disabled = !!ui.stage;
    stageLegend.replaceChildren();
    const s = stageOn();
    stageFill = benchModel.stageValues(s);
    stageLegend.hidden = !s;
    if (!s) return;
    stageLegend.append(element("strong", s.name + " · " + s.count));
    const parts = benchModel.legend(s);
    if (!parts.length) stageLegend.append(element("span", "Nothing here yet."));
    for (const part of parts) {
      const item = element("span", null, "cg-key");
      item.append(
        element("span", null, "cg-swatch v-" + (part.value || "none")),
        part.label + " " + part.count,
      );
      stageLegend.append(item);
    }
    stageLegend.append(
      element("span", "Dimmed: not part of this stage.", "meta"),
      button(
        "Open the stage in the Workbench",
        () => openInBench(null),
        "link",
      ),
    );
  }
  // A statement, or a whole stage, in the Workbench.
  function openInBench(id) {
    const ref = id ? short(id) : null;
    const target = ref ? benchModel.stageOf(stages, ref, ui.stage) : ui.stage;
    window.benchUI.pending = benchModel.format(target, ref);
    $("workbench").click();
  }

  // --- Stage: board, list twin and inspector ------------------------------
  const stage = element("div", null, "cg-stage");
  const view = element("div", null, "cg-view");
  view.tabIndex = 0;
  view.setAttribute("role", "group");
  view.setAttribute(
    "aria-label",
    "Research graph. Drag to move, wheel to zoom. Arrow keys follow dependencies. " +
      "Enter folds or unfolds what a statement uses. J and K move through the statements. " +
      "The List view holds the same content as a table.",
  );
  // The picture is a canvas. This line names the selection for screen readers.
  const said = element("p", null, "cg-said");
  said.setAttribute("role", "status");
  const svgNS = "http://www.w3.org/2000/svg";

  // Cytoscape draws and moves the picture. Our layout says where things stand.
  const palette = () => {
    const css = getComputedStyle(document.documentElement);
    const names = [
      "bg",
      "paper",
      "ink",
      "dim",
      "line",
      "accent",
      "tint",
      "warn",
    ];
    return Object.fromEntries(
      names.map((n) => [n, css.getPropertyValue("--" + n).trim()]),
    );
  };
  let c = palette();
  const font = getComputedStyle(document.body).fontFamily;
  // How a lens value fills a card. Border style repeats what the fill says.
  const look = (value) => {
    const plain = {
      fill: c.paper,
      ink: c.ink,
      soft: c.dim,
      edge: c.line,
      bw: 1,
      bs: "solid",
      op: 1,
    };
    if (value === "established")
      return {
        ...plain,
        fill: c.ink,
        ink: c.paper,
        soft: c.paper,
        edge: c.ink,
      };
    if (value === "partial") return { ...plain, fill: c.tint, edge: c.dim };
    if (value === "missing")
      return { ...plain, edge: c.dim, bw: 1.5, bs: "dashed" };
    if (value === "unknown")
      return { ...plain, edge: c.dim, bw: 1.5, bs: "dotted" };
    if (value === "stale")
      return { ...plain, edge: c.warn, bw: 2.5, bs: "dotted" };
    if (value === "failed" || value === "disputed")
      return { ...plain, edge: c.warn, bw: 2.5 };
    if (value === "not_applicable") return { ...plain, op: 0.5 };
    return plain;
  };
  const clip = (text, length) =>
    text.length > length ? text.slice(0, length - 1).trimEnd() + "…" : text;
  // What a card says below its title. Worked out when a statement is first shown.
  const known = new Map();
  const facts = (id) => {
    if (!known.has(id)) {
      const node = m.nodes.get(id);
      const docked = graphModel.satellites(m, id);
      const strip = graphModel.strip(m, node);
      known.set(id, {
        status:
          (node.attrs.is_goal ? "Goal · " : "") +
          (node.attrs.status_text || node.attrs.status),
        strip,
        docked: [
          [docked.evidence.length, "record"],
          [docked.artifact.length, "file"],
        ],
        said:
          node.title +
          ". " +
          node.attrs.status +
          ". " +
          strip
            .filter((s) => s.value !== "not_applicable")
            .map((s) => s.label + " " + word(s.value))
            .join(", ") +
          ".",
      });
    }
    return known.get(id);
  };
  // How many statements are folded away below a shown statement.
  const below = new Map();
  const dock = (id) => {
    const parts = [...facts(id).docked, [farLinks.get(id) || 0, "far link"]]
      .filter(([n]) => n)
      .map(([n, what]) => plural(n, what));
    if (below.get(id)) parts.unshift(below.get(id) + " folded");
    return parts.join(" · ") || "nothing docked";
  };
  const card = (id) => {
    const value =
      (ui.stage
        ? (stageFill.get(id) ?? "not_applicable")
        : graphModel.lensValue(m, m.nodes.get(id), ui.lens)) || "";
    const l = look(value);
    return {
      value,
      fill: l.fill,
      ink: l.ink,
      edge: l.edge,
      bw: l.bw,
      bs: l.bs,
      op: l.op,
      soft: l.soft,
    };
  };
  // An edge follows the routing points of the layout as a smooth line.
  // Cytoscape wants each point as a weight along and a distance from the
  // straight line between the two statements.
  const route = (e) => {
    const s = at.get(e.from),
      t = at.get(e.to);
    const points = e.points.map((p, i) =>
      i === 0
        ? { x: p.x + box.width / 2, y: p.y }
        : i === e.points.length - 1
          ? { x: p.x - box.width / 2, y: p.y }
          : p,
    );
    const samples = [];
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1],
        b = points[i],
        mid = (a.x + b.x) / 2;
      for (let k = 1; k <= 8; k++) {
        if (k === 8 && i === points.length - 1) break;
        const u = k / 8,
          v = 1 - u;
        samples.push({
          x:
            v * v * v * a.x +
            3 * v * v * u * mid +
            3 * v * u * u * mid +
            u * u * u * b.x,
          y:
            v * v * v * a.y +
            3 * v * v * u * a.y +
            3 * v * u * u * b.y +
            u * u * u * b.y,
        });
      }
    }
    const dx = t.x - s.x,
      dy = t.y - s.y,
      length = Math.hypot(dx, dy);
    return {
      sw: samples
        .map((p) =>
          (((p.x - s.x) * dx + (p.y - s.y) * dy) / (length * length)).toFixed(
            4,
          ),
        )
        .join(" "),
      sd: samples
        .map((p) =>
          ((-(p.x - s.x) * dy + (p.y - s.y) * dx) / length).toFixed(1),
        )
        .join(" "),
    };
  };
  const sheet = () => [
    {
      selector: "node",
      style: {
        shape: "round-rectangle",
        width: box.width,
        height: box.height,
        "background-color": "data(fill)",
        "border-color": "data(edge)",
        "border-width": "data(bw)",
        "border-style": "data(bs)",
        opacity: "data(op)",
        color: "data(ink)",
        label: "data(label)",
        "font-family": font,
        "font-size": 13,
        "font-weight": 600,
        "line-height": 1.18,
        "text-wrap": "wrap",
        "text-max-width": box.width - 24,
        "text-justification": "left",
        "text-halign": "right",
        "text-valign": "top",
        "text-margin-x": 12 - box.width,
        "text-margin-y": 46,
        "min-zoomed-font-size": 6,
      },
    },
    // Semantic zoom. Middle distance: the title alone, large. Far: the fill alone.
    {
      selector: "node.mid",
      style: {
        label: "data(brief)",
        "font-size": 25,
        "text-max-width": box.width - 20,
        "text-margin-y": 92,
        "text-margin-x": 10 - box.width,
      },
    },
    { selector: "node.far", style: { label: "" } },
    // From far away a border cannot be seen, so the fill has to say it.
    {
      selector:
        "node.far[value = 'stale'], node.far[value = 'failed'], node.far[value = 'disputed']",
      style: { "background-color": c.warn },
    },
    {
      selector: "node.goal",
      style: { "border-width": 3, "border-color": c.ink },
    },
    // A double border: more is folded away below this statement.
    {
      selector: "node.folded",
      style: {
        "border-width": 5,
        "border-style": "double",
        "border-color": c.dim,
      },
    },
    { selector: "node.dim", style: { opacity: 0.42 } },
    {
      selector: "node.block",
      style: {
        "border-width": 3,
        "border-style": "dashed",
        "border-color": c.warn,
      },
    },
    {
      selector: "node.hit",
      style: {
        "underlay-color": c.warn,
        "underlay-opacity": 0.35,
        "underlay-padding": 7,
      },
    },
    {
      selector: "node.sel",
      style: {
        "border-width": 3,
        "border-style": "solid",
        "border-color": c.accent,
        "underlay-color": c.accent,
        "underlay-opacity": 0.3,
        "underlay-padding": 6,
        opacity: 1,
      },
    },
    {
      selector: "edge",
      style: {
        width: 1.5,
        "line-color": c.dim,
        opacity: 0.6,
        "target-arrow-shape": "none",
      },
    },
    {
      selector: "edge.near",
      style: {
        "curve-style": "segments",
        "segment-weights": "data(sw)",
        "segment-distances": "data(sd)",
        "edge-distances": "node-position",
        "source-endpoint": "50% 0%",
        "target-endpoint": "-50% 0%",
      },
    },
    // A dependency across more than two layers stays hidden until asked for.
    {
      selector: "edge.long",
      style: {
        display: "none",
        "curve-style": "unbundled-bezier",
        "control-point-distances": "data(bow)",
        "control-point-weights": 0.5,
        "line-style": "dashed",
        "line-dash-pattern": [9, 4],
      },
    },
    { selector: "edge.long.all", style: { display: "element", opacity: 0.3 } },
    { selector: "edge.dim", style: { opacity: 0.2 } },
    {
      selector: "edge.on",
      style: {
        display: "element",
        "line-color": c.accent,
        width: 2.6,
        opacity: 1,
        "z-index": 9,
      },
    },
  ];
  const drawn = typeof cytoscape === "function";
  const cy = drawn
    ? cytoscape({
        container: view,
        style: sheet(),
        layout: { name: "preset" },
        minZoom: 0.02,
        maxZoom: 2,
        boxSelectionEnabled: false,
        autoungrabify: true,
        autounselectify: true,
      })
    : null;
  window.graphUI.cy = cy;
  const themed = new MutationObserver(() => {
    c = palette();
    cy?.style(sheet());
    ui.filled = null;
    paint();
  });
  themed.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["class"],
  });
  // Cytoscape measures its frame again only 100 ms after it changed, and until
  // then takes a click for one at the old place. So it is told at once.
  const framed = new ResizeObserver(() => cy?.resize());
  framed.observe(view);
  // Ends this picture once. It never ends a newer one that took its place.
  const end = () => {
    themed.disconnect();
    framed.disconnect();
    if (cy && !cy.destroyed()) cy.destroy();
    if (window.graphUI.stop === end) {
      window.graphUI.cy = null;
      window.graphUI.stop = null;
    }
  };
  window.graphUI.stop = end;

  const mini = document.createElementNS(svgNS, "svg");
  mini.classList.add("cg-mini");
  mini.setAttribute("aria-hidden", "true");
  const frame = document.createElementNS(svgNS, "rect");
  frame.setAttribute("class", "frame");
  let dots = new Map();
  const centreOn = (x, y) =>
    cy.pan({
      x: cy.width() / 2 - x * cy.zoom(),
      y: cy.height() / 2 - y * cy.zoom(),
    });
  mini.onclick = (e) => {
    const r = mini.getBoundingClientRect();
    ui.moved = true;
    centreOn(
      ((e.clientX - r.left) / r.width) * placed.width,
      ((e.clientY - r.top) / r.height) * placed.height,
    );
  };
  // The lower half of a card: status, one mark per facet at a fixed place, and
  // what is docked. Drawn on a canvas of our own that follows the viewport,
  // because each mark needs its own place and colour. Seen from close only.
  const over = element("canvas", null, "cg-over");
  over.setAttribute("aria-hidden", "true");
  const pen = over.getContext("2d");
  const mark = (value, x, y, ink, soft) => {
    const odd = ["stale", "disputed", "failed"].includes(value);
    pen.fillStyle = pen.strokeStyle = odd
      ? c.warn
      : ["established", "partial", "missing"].includes(value)
        ? ink
        : soft;
    pen.lineWidth = 1.2;
    pen.setLineDash([]);
    if (value === "established") pen.fillRect(x, y, 10, 10);
    else if (value === "partial") {
      pen.strokeRect(x + 0.6, y + 0.6, 8.8, 8.8);
      pen.fillRect(x, y, 5, 10);
    } else if (value === "missing") pen.strokeRect(x + 0.6, y + 0.6, 8.8, 8.8);
    else if (value === "stale") {
      pen.setLineDash([2, 2]);
      pen.beginPath();
      pen.arc(x + 5, y + 5, 4.4, 0, 2 * Math.PI);
      pen.stroke();
    } else if (value === "failed") {
      pen.lineWidth = 1.8;
      pen.beginPath();
      pen.moveTo(x + 1, y + 1);
      pen.lineTo(x + 9, y + 9);
      pen.moveTo(x + 9, y + 1);
      pen.lineTo(x + 1, y + 9);
      pen.stroke();
    } else if (value === "disputed") {
      pen.font = `600 12px ${font}`;
      pen.fillText("?", x + 2, y + 10);
    } else if (value === "not_applicable")
      pen.fillRect(x + 1.5, y + 4.4, 7, 1.2);
    else pen.fillRect(x + 4, y + 4, 2, 2);
  };
  // The handle on the left edge of a card folds or unfolds what it uses.
  const HANDLE = 11;
  const handle = (x, y, id) => {
    pen.setLineDash([]);
    pen.beginPath();
    pen.arc(x, y, HANDLE, 0, 2 * Math.PI);
    pen.fillStyle = c.paper;
    pen.fill();
    pen.lineWidth = 1.5;
    pen.strokeStyle = pen.fillStyle =
      id === window.graphUI.selected ? c.accent : c.ink;
    pen.stroke();
    pen.fillRect(x - 5, y - 1, 10, 2);
    if (below.get(id)) pen.fillRect(x - 1, y - 5, 2, 10);
  };
  let band = "";
  view.dataset.distance = "near";
  const draw = () => {
    const ratio = window.devicePixelRatio || 1,
      width = Math.round(view.clientWidth * ratio),
      height = Math.round(view.clientHeight * ratio);
    if (over.width !== width || over.height !== height) {
      over.width = width;
      over.height = height;
    }
    pen.setTransform(1, 0, 0, 1, 0, 0);
    pen.clearRect(0, 0, width, height);
    if (band === "far" || ui.list) return;
    const z = cy.zoom(),
      pan = cy.pan(),
      inView = cy.extent();
    pen.setTransform(ratio * z, 0, 0, ratio * z, ratio * pan.x, ratio * pan.y);
    cy.nodes().forEach((node) => {
      const id = node.id(),
        p = node.position(),
        left = p.x - box.width / 2,
        top = p.y - box.height / 2;
      if (
        left - HANDLE > inView.x2 ||
        left + box.width < inView.x1 ||
        top > inView.y2 ||
        top + box.height < inView.y1
      )
        return;
      const d = node.data();
      pen.globalAlpha = node.hasClass("dim") ? 0.42 : d.op;
      if (!band) {
        const f = facts(id);
        pen.fillStyle = d.soft;
        pen.font = `11px ${font}`;
        pen.fillText(clip(f.status, 38), left + 12, top + 62);
        pen.font = `10.5px ${font}`;
        pen.fillText(clip(dock(id), 40), left + 12, top + 96);
        f.strip.forEach((s, i) =>
          mark(s.value, left + 12 + i * 17, top + 70, d.ink, d.soft),
        );
      }
      if (large && m.uses.get(id).length) handle(left, p.y, id);
    });
    pen.globalAlpha = 1;
  };
  // Three distances: cards in full, titles alone, fills alone.
  const moved = () => {
    if (!cy) return;
    // The reader left the graph: the picture is gone with its page.
    // Cytoscape is inside its own event here, so it is ended right after.
    if (!view.isConnected) return void setTimeout(end);
    if (!cy.width() || !cy.height()) return;
    const z = cy.zoom(),
      inView = cy.extent();
    frame.setAttribute("x", inView.x1);
    frame.setAttribute("y", inView.y1);
    frame.setAttribute("width", inView.w);
    frame.setAttribute("height", inView.h);
    // The map helps only while a part of the picture is outside the view.
    mini.classList.toggle(
      "whole",
      inView.x1 <= 0 &&
        inView.y1 <= 0 &&
        inView.x2 >= placed.width &&
        inView.y2 >= placed.height,
    );
    const next = z < 0.22 ? "far" : z < 0.55 ? "mid" : "";
    if (next === band) return;
    band = next;
    view.dataset.distance = band || "near";
    cy.batch(() => {
      cy.nodes().toggleClass("far", band === "far");
      cy.nodes().toggleClass("mid", band === "mid");
    });
  };

  // --- Arranging: which statements are shown, and where --------------------
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  // `anchor` keeps its place on the screen. New cards unfold out of `origin`.
  function arrange(anchor, origin) {
    seen = graphModel.shown(m, open, ui.off);
    const input = graphModel.layoutInput(m, seen);
    const before = anchor && at.get(anchor);
    placed = graphLayout.layout(input.nodes, input.edges, {
      ...box,
      longSpan: 2,
    });
    at = new Map(placed.nodes.map((n) => [n.id, n]));
    order = graphModel.rows(m, placed).map((n) => n.id);
    farLinks = new Map();
    for (const e of placed.edges)
      if (e.long)
        for (const end of [e.from, e.to])
          farLinks.set(end, (farLinks.get(end) || 0) + 1);
    below.clear();
    for (const id of order)
      if (m.uses.get(id).length) below.set(id, graphModel.folded(m, seen, id));
    count.textContent =
      seen.size === m.claims.length
        ? plural(seen.size, "statement")
        : seen.size + " of " + plural(m.claims.length, "statement") + " shown";
    for (const b of [foldAll, unfoldAll]) b.disabled = ui.list || !large;
    off.setAttribute("aria-pressed", String(ui.off));

    mini.replaceChildren();
    mini.setAttribute("viewBox", `0 0 ${placed.width} ${placed.height}`);
    const ratio = Math.min(170 / placed.width, 110 / placed.height);
    mini.style.width = placed.width * ratio + "px";
    mini.style.height = placed.height * ratio + "px";
    dots = new Map();
    for (const n of placed.nodes) {
      const r = document.createElementNS(svgNS, "rect");
      r.setAttribute("x", n.x - box.width / 2);
      r.setAttribute("y", n.y - box.height / 2);
      r.setAttribute("width", box.width);
      r.setAttribute("height", box.height);
      mini.append(r);
      dots.set(n.id, r);
    }
    mini.append(frame);
    if (!cy) return;

    const from =
      origin && cy.$id(origin).nonempty()
        ? { ...cy.$id(origin).position() }
        : null;
    const moving = !still && !!before && seen.size < 600;
    cy.stop(true);
    cy.batch(() => {
      cy.nodes().forEach((n) => {
        n.stop(true);
        if (!seen.has(n.id())) n.remove();
      });
      cy.edges().remove();
      const fresh = [];
      for (const id of order) {
        const p = at.get(id),
          node = m.nodes.get(id);
        const have = cy.$id(id);
        if (have.nonempty()) {
          if (!moving) have.position({ x: p.x, y: p.y });
          continue;
        }
        fresh.push({
          group: "nodes",
          data: {
            id,
            label: clip(node.title, 58),
            brief: clip(node.title, 32),
            ...card(id),
          },
          position: moving && from ? { ...from } : { x: p.x, y: p.y },
          classes: [node.attrs.is_goal ? "goal" : "", band]
            .filter(Boolean)
            .join(" "),
        });
      }
      cy.add(fresh);
      const edges = placed.edges.map((e) => ({
        group: "edges",
        data: {
          id: e.from + ">" + e.to,
          source: e.from,
          target: e.to,
          ...(e.long
            ? {
                bow: Math.min(
                  160,
                  30 + Math.hypot(at.get(e.to).x - at.get(e.from).x) / 9,
                ),
              }
            : route(e)),
        },
        classes: e.long ? "long" : "near",
      }));
      cy.add(edges);
      cy.nodes().forEach(
        (n) => void n.toggleClass("folded", !!below.get(n.id())),
      );
    });
    if (before) {
      // The statement that was acted on stays where the reader is looking.
      const after = at.get(anchor),
        pan = cy.pan(),
        z = cy.zoom();
      const to = {
        x: pan.x - (after.x - before.x) * z,
        y: pan.y - (after.y - before.y) * z,
      };
      if (moving) {
        cy.nodes().forEach((n) => {
          const p = at.get(n.id());
          n.animate(
            { position: { x: p.x, y: p.y } },
            { duration: 260, easing: "ease-out" },
          );
        });
        cy.animate({ pan: to }, { duration: 260, easing: "ease-out" });
      } else cy.pan(to);
    }
    ui.filled = null;
    paint();
    moved();
  }
  // Folding and unfolding. With no statement, the whole graph.
  function unfold(id) {
    if (id) open.add(id);
    else open = new Set(m.claims.map((c) => c.id));
    arrange(id, id);
    if (!id) fitAll();
    else inspect(window.graphUI.selected);
  }
  function fold(id) {
    if (id) open.delete(id);
    else open = new Set(graphModel.roots(m, ui.off));
    // The selection never points at something that is no longer shown.
    const now = window.graphUI.selected;
    if (now && !graphModel.shown(m, open, ui.off).has(now))
      select(id, false, true);
    arrange(id, null);
    if (!id) fitAll();
    inspect(window.graphUI.selected);
  }
  const toggle = (id) => {
    if (!large || !m.uses.get(id).length) return;
    // Folded is what the reader sees: something it uses is not in the picture.
    if (below.get(id)) unfold(id);
    else fold(id);
  };
  // Brings a statement into the picture, wherever it is folded away.
  function ensure(id) {
    if (seen.has(id)) return true;
    let wider = graphModel.reveal(m, open, ui.off, id);
    if (!wider && !ui.off) {
      ui.off = true;
      wider = graphModel.reveal(m, open, true, id);
    }
    if (!wider) return false;
    open = wider;
    arrange(null, null);
    return true;
  }
  if (cy) {
    cy.on("viewport resize", moved);
    cy.on("render", draw);
    // The handle sits half outside its card, so the place decides, not the target.
    const handleAt = (p) => {
      if (!large || band) return null;
      for (const id of order) {
        const n = at.get(id);
        if (
          m.uses.get(id).length &&
          Math.hypot(p.x - (n.x - box.width / 2), p.y - n.y) <= HANDLE + 3
        )
          return id;
      }
      return null;
    };
    cy.on("tap", (e) => {
      const grip = handleAt(e.position);
      if (grip) toggle(grip);
      else if (e.target === cy) select(null, false);
      else if (e.target.isNode()) select(e.target.id(), false);
      view.focus({ preventScroll: true });
    });
    cy.on("dbltap", "node", (e) => toggle(e.target.id()));
    cy.on("mouseover", "node", () => (view.style.cursor = "pointer"));
    cy.on("mouseout", "node", () => (view.style.cursor = ""));
  }

  // The list twin: the same statements and the same state as a table. It holds
  // every statement, folded or not, and is built when it is first opened.
  const table = element("table", null, "cg-list");
  const lines = new Map();
  let listed = null;
  function list() {
    if (lines.size) return;
    const headRow = element("tr");
    for (const label of [
      "Statement",
      "Status",
      ...(stages ? ["Stage"] : []),
      ...m.facets.map((f) => f.label),
    ]) {
      const th = element("th", label);
      th.scope = "col";
      headRow.append(th);
    }
    const thead = element("thead"),
      tbody = element("tbody");
    thead.append(headRow);
    table.append(
      element("caption", "Every statement with its derived state"),
      thead,
      tbody,
    );
    for (const node of large ? m.claims : order.map((id) => m.nodes.get(id))) {
      const tr = element("tr");
      tr.dataset.id = node.id;
      tr.setAttribute("aria-selected", "false");
      const name = element("th");
      name.scope = "row";
      name.append(button(node.title, () => select(node.id), "link"));
      tr.append(
        name,
        element("td", node.attrs.status_text || node.attrs.status),
      );
      if (stages) tr.append(element("td", "", "cg-stage-cell"));
      for (const s of graphModel.strip(m, node))
        tr.append(element("td", s.mark + " " + word(s.value), "v-" + s.value));
      tbody.append(tr);
      lines.set(node.id, tr);
    }
  }

  const inspector = element("aside", null, "cg-inspector");
  inspector.setAttribute("aria-label", "Selected statement");
  inspector.tabIndex = -1;
  const canvas = element("div", null, "cg-canvas");
  canvas.append(view, over, mini, table, said);
  if (!drawn)
    canvas.append(
      element(
        "p",
        "The picture could not be loaded. The List view holds the same content.",
        "meta",
      ),
    );
  stage.append(canvas, inspector);
  body.append(stage);

  const legend = () => {
    const about = element("details", null, "cg-legend");
    about.append(element("summary", "Legend"));
    const marks = element("p");
    for (const [value, sign] of Object.entries(graphModel.MARKS))
      marks.append(element("span", sign + " " + word(value)));
    about.append(
      marks,
      element(
        "p",
        "Each card shows one mark per facet, in this order: " +
          m.facets.map((f) => f.label).join(", ") +
          ". Lines are proof dependencies: a statement uses what stands to its left. " +
          "In a large graph the handle on the left edge of a card folds or unfolds what it uses, and a double border says that more is folded away below. " +
          "A dependency across more than two layers is hidden until one of its ends is selected or Far links is on. " +
          "From a distance the cards show their title alone, and from far away only the fill of the lens.",
      ),
      element(
        "p",
        "Rules " +
          data.rules.version +
          " · " +
          data.nodes.length +
          " nodes · " +
          data.edges.length +
          " edges",
        "meta",
      ),
    );
    return about;
  };

  // --- Inspector ----------------------------------------------------------
  function facetBlock(node, f) {
    const d = graphModel.describe(m, node, f.id);
    const block = element("div", null, "cg-facet v-" + d.value);
    const title = element("h4");
    title.append(
      element("i", graphModel.MARKS[d.value]),
      element("span", f.label),
      element("b", d.word),
    );
    block.append(title);
    if (d.count)
      block.append(element("p", d.count + " statements on the route", "meta"));
    if (d.own)
      block.append(
        element(
          "p",
          "Over everything it uses: " + d.word + ". On its own: " + d.own + ".",
        ),
      );
    block.append(element("p", d.reason, d.own ? "meta" : ""));
    if (d.scope) block.append(element("p", "Scope: " + d.scope, "meta"));
    for (const s of d.support.filter((s) => s.node.type !== "claim"))
      block.append(
        element(
          "p",
          "Supported by " +
            s.node.title +
            " · " +
            s.edge.type.replaceAll("_", " ") +
            " · " +
            s.edge.authority,
          "cg-support",
        ),
      );
    if (d.blocked.length) {
      const blockers = element("ul", null, "cg-blocked");
      for (const b of d.blocked) {
        const li = element("li");
        if (b.node !== node.id && m.uses.has(b.node))
          li.append(button(b.title, () => select(b.node), "link"));
        li.append(element("span", b.reason));
        blockers.append(li);
      }
      block.append(element("p", "Blocked by", "meta"), blockers);
    }
    return block;
  }
  function inspect(id) {
    const node = id ? m.nodes.get(id) : m.problem;
    const scroll = inspector.scrollTop,
      same = inspector.dataset.id === (id || "");
    inspector.dataset.id = id || "";
    inspector.replaceChildren();
    if (!node) return;
    inspector.append(
      element(
        "p",
        id ? (node.kind || "statement") + " · " + short(id) : "Problem",
        "eyebrow",
      ),
      element("h3", node.title),
    );
    if (id) {
      inspector.append(
        element(
          "p",
          "MathHarness: " + (node.attrs.status_text || node.attrs.status),
          "meta",
        ),
      );
      const actions = element("p", null, "cg-actions");
      actions.append(
        button("Read in full", () => readNode(short(id)), "primary"),
      );
      if (stages && benchModel.stageOf(stages, short(id), ui.stage))
        actions.append(button("Open in the Workbench", () => openInBench(id)));
      if (large && m.uses.get(id).length && seen.has(id))
        actions.append(
          button(
            below.get(id)
              ? "Unfold what it uses · " + below.get(id) + " folded"
              : "Fold what it uses",
            () => toggle(id),
            "cg-fold",
          ),
        );
      inspector.append(actions);
      for (const note of node.attrs.notes || [])
        inspector.append(element("p", note, "meta"));
    }
    const rungs = element("p", null, "cg-rungs");
    for (const level of m.levels) {
      const rung = node.levels[level];
      rungs.append(
        element(
          "span",
          (rung.holds ? "■ " : "□ ") + level,
          rung.holds ? "reached" : "",
        ),
      );
    }
    inspector.append(rungs);
    for (const f of m.facets) inspector.append(facetBlock(node, f));
    if (id) {
      const docked = graphModel.satellites(m, id);
      for (const [kind, title] of [
        ["evidence", "Records"],
        ["artifact", "Files and declarations"],
      ]) {
        if (!docked[kind].length) continue;
        const group = element("details", null, "cg-docked");
        group.append(element("summary", title + " · " + docked[kind].length));
        for (const item of docked[kind]) {
          const a = item.node.attrs;
          const about = [
            item.edge.type.replaceAll("_", " "),
            item.edge.authority,
            item.edge.counts ? null : "does not count",
            a.current === false ? "not current" : null,
            a.at || null,
          ].filter(Boolean);
          const row = element("p");
          row.append(
            element("span", item.node.title),
            element("small", about.join(" · ")),
          );
          group.append(row);
        }
        inspector.append(group);
      }
    }
    inspector.append(legend());
    inspector.scrollTop = same ? scroll : 0;
  }

  // --- State changes ------------------------------------------------------
  function paint() {
    const id = window.graphUI.selected;
    const traced = id
      ? graphModel.trace(m, id)
      : { upstream: new Set(), frontier: new Set() };
    const blocks = ui.lens.startsWith("level:")
      ? graphModel.blocking(m, ui.lens.slice(6))
      : new Map();
    if (lines.size) {
      if (listed) lines.get(listed)?.setAttribute("aria-selected", "false");
      if (id) lines.get(id)?.setAttribute("aria-selected", "true");
      listed = id;
      if (ui.painted !== ui.lens + ui.stage) {
        const groups = new Map(
          (stageOn()?.items ?? []).map((i) => ["claim:" + i.ref, i.group]),
        );
        for (const [key, tr] of lines) {
          tr.classList.toggle("block", blocks.has(key));
          const cell = tr.querySelector(".cg-stage-cell");
          if (cell)
            cell.textContent = groups.has(key)
              ? benchModel.groupLabel(groups.get(key))
              : ui.stage
                ? "–"
                : "";
        }
      }
      ui.painted = ui.lens + ui.stage;
    }
    for (const [key, dot] of dots)
      dot.setAttribute(
        "class",
        key === id
          ? "here"
          : blocks.has(key) || traced.frontier.has(key)
            ? "block"
            : "",
      );
    if (!cy) return;
    // The fills change with the lens and the theme, not with the selection.
    const filled = ui.lens + ui.stage + c.paper;
    cy.batch(() => {
      cy.nodes().forEach((node) => {
        const key = node.id();
        if (filled !== ui.filled) node.data(card(key));
        const rests = traced.upstream.has(key),
          blocking = traced.frontier.has(key) || blocks.has(key);
        node
          .toggleClass("sel", key === id)
          .toggleClass("up", rests)
          .toggleClass("block", blocking)
          .toggleClass("hit", ui.hits.includes(key))
          .toggleClass("dim", !!id && key !== id && !rests && !blocking);
      });
      cy.edges().forEach((e) => {
        const from = e.data("source"),
          to = e.data("target");
        const on =
          !!id &&
          (to === id || traced.upstream.has(to)) &&
          (traced.upstream.has(from) || from === id);
        e.toggleClass("on", on)
          .toggleClass("dim", !!id && !on)
          .toggleClass("all", ui.far);
      });
    });
    ui.filled = filled;
  }
  function show(id) {
    if (!cy || ui.list) return;
    ui.moved = true;
    const inView = cy.extent(),
      p = at.get(id);
    const inside =
      p.x > inView.x1 + box.width / 2 &&
      p.x < inView.x2 - box.width / 2 &&
      p.y > inView.y1 + box.height / 2 &&
      p.y < inView.y2 - box.height / 2;
    // From a distance a single statement cannot be read: come closer.
    const zoom = cy.zoom() < 0.55 ? 0.8 : cy.zoom();
    if (inside && zoom === cy.zoom()) return;
    const to = {
      zoom,
      pan: { x: cy.width() / 2 - p.x * zoom, y: cy.height() / 2 - p.y * zoom },
    };
    cy.stop();
    if (still) cy.viewport(to);
    else cy.animate(to, { duration: 200, easing: "ease-out" });
  }
  // `quiet` leaves the picture alone: the caller arranges it next.
  function select(id, reveal = true, quiet = false) {
    if (id && !quiet && !ensure(id)) id = null;
    window.graphUI.selected = id;
    window.graphUI.statement = id ? short(id) : null;
    if (!quiet) {
      inspect(id);
      paint();
    }
    said.textContent = id ? facts(id).said : "";
    if (id && reveal && !quiet) {
      show(id);
      lines.get(id)?.scrollIntoView({ block: "nearest" });
    }
    writeRoute();
  }
  function setLens(value) {
    ui.lens = value;
    lens.value = value;
    keep();
    paint();
  }
  // A stage colours the graph instead of the lens; Everything gives it back.
  function setStage(id) {
    ui.stage = id;
    drawStageLegend();
    keep();
    paint();
  }
  function setFar(on) {
    ui.far = on;
    far.setAttribute("aria-pressed", String(on));
    keep();
    paint();
  }
  function setOff(on) {
    ui.off = on;
    const now = window.graphUI.selected;
    if (now && !graphModel.shown(m, open, on).has(now))
      select(null, false, true);
    arrange(null, null);
    inspect(window.graphUI.selected);
    fitAll();
  }
  function setView(asTable) {
    ui.list = asTable || !cy;
    if (ui.list) {
      list();
      ui.painted = null;
      paint();
    }
    asGraph.setAttribute("aria-pressed", String(!ui.list));
    asList.setAttribute("aria-pressed", String(ui.list));
    asGraph.disabled = !cy;
    view.hidden = mini.hidden = over.hidden = ui.list;
    table.hidden = !ui.list;
    for (const b of [zoomOut, zoomIn, fit, far, off]) b.disabled = ui.list;
    for (const b of [foldAll, unfoldAll]) b.disabled = ui.list || !large;
    keep();
    if (!ui.list) cy.resize();
    moved();
  }
  function setZoom(value) {
    ui.moved = true;
    cy.zoom({
      level: Math.min(cy.maxZoom(), Math.max(cy.minZoom(), value)),
      renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 },
    });
  }
  // Fits the final places, also while cards are still moving there.
  function fitAll() {
    ui.moved = true;
    // A hidden or detached frame has no size to fit into.
    if (!cy.width() || !cy.height()) return;
    const zoom = Math.min(
      1,
      (cy.width() - 48) / placed.width,
      (cy.height() - 48) / placed.height,
    );
    cy.stop();
    cy.viewport({
      zoom,
      pan: {
        x: (cy.width() - placed.width * zoom) / 2,
        y: (cy.height() - placed.height * zoom) / 2,
      },
    });
  }
  function move(direction) {
    const id = window.graphUI.selected || order[0];
    if (direction === "toggle") return void (seen.has(id) && toggle(id));
    let next;
    if (direction === "next" || direction === "previous") {
      const walk = ui.list && lines.size ? [...lines.keys()] : order;
      next = walk[walk.indexOf(id) + (direction === "next" ? 1 : -1)];
    } else {
      // Walking left into a folded statement unfolds it first.
      if (direction === "left" && large && below.get(id)) unfold(id);
      next = graphModel.step(m, placed, id, direction);
    }
    if (!next) return;
    select(next);
    (ui.list ? lines.get(next).querySelector("button") : view).focus({
      preventScroll: true,
    });
  }
  const keys = {
    ArrowLeft: "left",
    ArrowRight: "right",
    ArrowUp: "up",
    ArrowDown: "down",
    j: "next",
    k: "previous",
    Enter: "toggle",
  };
  stage.onkeydown = (e) => {
    if (
      e.target.matches("input, select, textarea") ||
      e.ctrlKey ||
      e.metaKey ||
      e.altKey
    )
      return;
    const direction = keys[e.key];
    if (!direction) return;
    if (ui.list && (e.key.startsWith("Arrow") || e.key === "Enter")) return;
    if (e.key === "Enter" && e.target !== view) return;
    e.preventDefault();
    move(direction);
  };
  search.oninput = () => {
    ui.hits = graphModel.find(m, search.value);
    found.textContent = search.value.trim()
      ? ui.hits.length + (ui.hits.length === 1 ? " match" : " matches")
      : "";
    paint();
  };
  search.onkeydown = (e) => {
    if (e.key !== "Enter" || !ui.hits.length) return;
    const now = ui.hits.indexOf(window.graphUI.selected);
    select(ui.hits[(now + 1) % ui.hits.length]);
  };

  // --- First view ---------------------------------------------------------
  // Overview first: the whole picture, then the statement that was being read.
  const wanted = window.graphUI.pending ?? current?.id;
  window.graphUI.pending = null;
  const first =
    wanted && m.uses.has("claim:" + wanted) ? "claim:" + wanted : null;
  lens.value = ui.lens;
  if (lens.value !== ui.lens) ui.lens = lens.value = "proved";
  drawStageLegend();
  far.setAttribute("aria-pressed", String(ui.far));
  arrange(null, null);
  setView(ui.list);
  select(first, false);
  // Until the reader moves the picture, it follows the size of its frame.
  const opening = () => {
    if (!cy || ui.moved || ui.list || !view.isConnected) return;
    fitAll();
    ui.moved = false;
    if (first && cy.zoom() < 0.55) {
      const p = at.get(first);
      cy.zoom(0.8);
      centreOn(p.x, p.y);
    }
  };
  if (cy) {
    cy.on("scrollzoom pinchzoom dragpan", () => (ui.moved = true));
    cy.on("resize", opening);
  }
  opening();
  moved();
}
