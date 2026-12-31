"use strict";
// The Workbench (ADR 0020, step W2): one bar from problem to publication, one
// stage open, one item in detail with its path. Every state, count and "Next
// here" is the server's (GET /api/projects/{id}/workbench, rule table
// mf/workbench-rules/4); this page only shows them. The tools are those that
// exist elsewhere in the product: Files, the editor in the window, the
// Partner, the Graph and the reader. Since W4 the Workbench is where the old
// areas are reached from: the reader by Read in full, and your notes and
// decisions beside their statement.

window.benchUI = {
  // "results" or "results/<ref>": the part of the address after the area.
  address: null,
  pending: null,
  loading: false,
  // The Partner's conversations changed: show them if Experiment is open.
  turnsChanged() {
    if (bench.stage === "experiment" && benchReady()) drawBench();
  },
  // Your notes changed: show them if they are on the item in detail.
  workChanged() {
    if (!benchReady()) return;
    if (notesKey(bench.item) !== bench.notes) drawBench();
  },
  // A MathHarness command started, ended or was closed (W5a).
  actionsChanged() {
    if (benchReady()) drawBench();
  },
};
const bench = {
  data: null,
  snapshot: null,
  stage: null,
  item: null,
  notes: "",
};
const notesKey = (ref) =>
  JSON.stringify(
    (window.workUI?.about(ref) ?? []).map((t) => [t.id, t.events?.length]),
  );
const benchShown = () =>
  !$("library").hidden && $("library").dataset.area === "workbench";
// Its stages are those of the project as last read. While it is read again, or
// when that failed, the old ones are not drawn over the message that says so.
const benchReady = () =>
  bench.data && bench.snapshot === snapshot && benchShown();

$("workbench").onclick = () => showBench();

async function showBench() {
  const body = area("workbench", "Workbench");
  if (!body) return;
  body.classList.add("bench");
  if (!snapshot) {
    body.append(element("p", "No project open.", "bench-hint"));
    return;
  }
  if (bench.snapshot !== snapshot) {
    const status = element("p", "Reading the stages…", "bench-hint");
    body.append(status);
    const asked = snapshot;
    let data;
    let failed = null;
    window.benchUI.loading = true;
    window.actionsUI?.projectChanged();
    try {
      [data] = await Promise.all([
        get(
          "/api/projects/" +
            encodeURIComponent($("projects").value) +
            "/workbench",
        ),
        window.actionsUI?.check(),
      ]);
    } catch (e) {
      failed = e;
    }
    window.benchUI.loading = false;
    if (asked !== snapshot || !benchShown()) return;
    if (failed) {
      status.textContent = "The Workbench is unavailable · " + failed.message;
      writeRoute();
      return;
    }
    bench.data = data;
    bench.snapshot = asked;
    bench.stage = bench.item = null;
  }
  const routed = window.benchUI.pending;
  const wanted = benchModel.parse(
    routed ?? window.benchUI.address ?? "",
    bench.data.stages,
  );
  window.benchUI.pending = null;
  if (wanted) {
    bench.stage = wanted.stage;
    bench.item = wanted.item;
  }
  if (!bench.stage) bench.stage = benchModel.opening(bench.data.stages);
  const stage = currentStage();
  if (
    !stage.items.some((i) => i.ref === bench.item) &&
    !conversation(bench.item)
  )
    bench.item = benchModel.firstItem(stage);
  // Arriving from an address that names only a stage, or something gone:
  // the history entry is tidied to what is shown, not added to.
  if (routed != null && expectedRoute)
    expectedRoute = routeHash(
      "workbench",
      benchModel.format(bench.stage, bench.item),
    );
  drawBench();
}

const currentStage = () =>
  bench.data.stages.find((s) => s.id === bench.stage) ?? bench.data.stages[0];

function conversation(ref) {
  if (!ref?.startsWith("thread:")) return null;
  return stageItems(currentStage()).find((i) => i.ref === ref) ?? null;
}

// A stage's items, and in Experiment the Partner's conversations.
function stageItems(stage) {
  if (stage.id !== "experiment") return stage.items;
  const turns = window.partnerUI?.turns?.() ?? [];
  return stage.items.concat(benchModel.conversations(turns));
}

function openStage(id) {
  bench.stage = id;
  bench.item = benchModel.firstItem(currentStage());
  drawBench();
}

function openItem(ref) {
  bench.item = ref;
  drawBench();
}

function drawBench() {
  const body = $("library").querySelector(".shelf");
  if (!body || !bench.data) return;
  body.querySelector(".bench-view")?.remove();
  body.querySelector(".bench-hint")?.remove();
  const view = element("div", null, "bench-view");
  const stage = currentStage();
  view.append(problemLine(), rail(), stagePanel(stage));
  body.append(view);
  window.benchUI.address = benchModel.format(bench.stage, bench.item);
  writeRoute();
}

// A title with its formulas: inline Markdown, no HTML, KaTeX for math.
function mathText(tag, text, cls) {
  const e = element(tag, null, cls);
  e.innerHTML = markdown.renderInline(text || "");
  for (const r of e.querySelectorAll(".statement-ref"))
    r.replaceWith(r.textContent);
  for (const f of e.querySelectorAll(".formula")) {
    const source = f.textContent;
    try {
      katex.render(source, f, {
        trust: false,
        throwOnError: false,
        maxExpand: 500,
        maxSize: 10,
      });
    } catch {
      f.textContent = source;
    }
  }
  return e;
}

function problemLine() {
  const head = element("div", null, "bench-problem");
  head.append(element("small", "Problem"));
  head.append(mathText("p", bench.data.title || snapshot.title || ""));
  return head;
}

// The seven stages, left to right.
function rail() {
  const list = element("ol", null, "bench-rail");
  list.setAttribute("aria-label", "The research process");
  bench.data.stages.forEach((s, i) => {
    const li = element(
      "li",
      null,
      "bench-step " + s.state + (s.id === bench.stage ? " open" : ""),
    );
    const b = element("button");
    b.dataset.stage = s.id;
    if (s.id === bench.stage) b.setAttribute("aria-current", "step");
    b.title = s.name + ": " + benchModel.STATE_WORDS[s.state];
    b.append(
      element("span", s.state === "done" ? "✓" : String(i + 1), "bench-dot"),
      element("strong", s.name),
      element("span", s.count, "bench-count"),
    );
    if (s.line) b.append(element("span", s.line, "bench-line"));
    b.onclick = () => openStage(s.id);
    li.append(b);
    list.append(li);
  });
  // Arrow keys move along the bar.
  list.onkeydown = (e) => {
    if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
    const ids = bench.data.stages.map((s) => s.id);
    const i = ids.indexOf(bench.stage) + (e.key === "ArrowLeft" ? -1 : 1);
    if (i < 0 || i >= ids.length) return;
    e.preventDefault();
    openStage(ids[i]);
    $("library").querySelector(`[data-stage="${ids[i]}"]`)?.focus();
  };
  return list;
}

function stagePanel(stage) {
  const panel = element("section", null, "bench-stage");
  panel.setAttribute("aria-label", stage.name);
  const head = element("div", null, "bench-stage-head");
  head.append(
    element("h2", stage.name),
    element(
      "span",
      benchModel.STATE_WORDS[stage.state],
      "bench-badge " + stage.state,
    ),
    element("span", stage.count, "bench-stage-count"),
  );
  // The Graph filtered by this stage, its statements coloured by their group.
  if (stage.items.some((i) => i.path))
    head.append(
      button("Show in Graph", () => showItemInGraph(null), "bench-graph link"),
    );
  for (const o of stageActions(stage))
    head.append(button(o.label, () => actionsUI.open(o), "bench-act"));
  if (stage.id === "goal" && window.actionsUI?.available())
    head.append(
      button("Bring in earlier work", () => choresUI.bring(), "bench-act"),
    );
  if (stage.next) head.append(nextHere(stage));
  panel.append(head);
  const running = window.actionsUI?.bar();
  if (running) panel.append(running);
  if (stage.line) panel.append(element("p", stage.line, "bench-stage-line"));
  const items = stageItems(stage);
  if (stage.id === "problem") panel.append(problemView(stage));
  else if (!items.length) panel.append(emptyView(stage));
  else {
    const split = element("div", null, "bench-split");
    split.append(itemList(stage, items), detail(stage, items));
    panel.append(split);
  }
  panel.append(howDecided(stage));
  return panel;
}

// What MathHarness can do here, on a click (W5a): only where the server offers
// actions, that is behind the private link of `mathfactory open`.
function stageActions(stage) {
  if (!window.actionsUI?.available()) return [];
  return actionsModel.forStage(stage.id, snapshot);
}

function itemActions(item, node) {
  if (!window.actionsUI?.available()) return [];
  return actionsModel.forItem(bench.stage, item, node);
}

function nextHere(stage) {
  const n = stage.next;
  const b = element("button", null, "bench-next");
  b.append(element("small", "Next here"), mathText("span", n.text));
  b.title = n.reason + "\nRule " + n.rule + " · from " + n.source;
  const accept = stageActions(stage).find((o) => o.action === "accept_problem");
  if (stage.id === "problem" && accept && n.text.startsWith("Accept"))
    b.onclick = () => actionsUI.open(accept);
  else if (stage.items.some((i) => i.ref === n.ref))
    b.onclick = () => openItem(n.ref);
  else if (n.ref === "problem" || n.source.startsWith("PROBLEM.md"))
    b.onclick = () => window.filesUI.open("PROBLEM.md");
  else b.disabled = !n.source;
  return b;
}

function howDecided(stage) {
  const box = element("details", null, "bench-how");
  box.append(element("summary", "How is this decided?"));
  box.append(element("p", stage.rule));
  if (stage.next) {
    const rule = bench.data.rules.next[stage.next.rule];
    const p = element("p");
    p.append(
      element("strong", "Next here (" + stage.next.rule + "): "),
      rule || "",
      " Source: ",
      element("code", stage.next.source),
      ".",
    );
    p.append(element("br"), "Why: " + stage.next.reason);
    box.append(p);
  }
  box.append(
    element(
      "p",
      "Rules " +
        bench.data.rules.version +
        " over the research graph " +
        bench.data.graph_rules +
        ". MathHarness decides every status; the Workbench only arranges it.",
      "bench-source",
    ),
  );
  return box;
}

function problemView() {
  const wrap = element("div", null, "bench-doc");
  const text = bench.data.problem || snapshot.problem || "";
  wrap.append(
    text ? prose(text) : element("p", "PROBLEM.md is empty.", "bench-hint"),
  );
  const actions = element("div", null, "bench-actions");
  actions.append(
    button("Open PROBLEM.md", () => window.filesUI.open("PROBLEM.md")),
  );
  editorButton(actions, "PROBLEM.md");
  partnerButton(actions, null);
  wrap.append(actions);
  return wrap;
}

function emptyView(stage) {
  const box = element("div", null, "bench-empty");
  const texts = {
    reviews:
      "No review by a person is recorded. Record a review you received with the button above. Lean proofs and agent reviews are checks; they are under Results and Certificates.",
    publication:
      "Nothing is published. Once you make the work public or submit it yourself, record it with the buttons above. Math Factory never submits anything by itself.",
  };
  box.append(
    element("strong", "Nothing here yet."),
    element("p", texts[stage.id] ?? stage.rule),
  );
  return box;
}

function itemList(stage, items) {
  const list = element("div", null, "bench-list");
  list.setAttribute("role", "list");
  if (stage.id === "goal") {
    list.append(
      element(
        "p",
        "The goal, and the statements it uses, by their distance from it.",
        "bench-hint",
      ),
    );
    for (const item of items)
      list.append(row(item, Math.max(0, item.distance ?? 0)));
    return list;
  }
  for (const g of benchModel.groups(items)) {
    const h = element("h4", g.label);
    h.append(element("span", String(g.items.length)));
    list.append(h);
    for (const item of g.items) list.append(row(item, 0));
  }
  return list;
}

function row(item, depth) {
  const tone = benchModel.tone(item);
  const b = element(
    "button",
    null,
    "bench-row " + tone + (item.ref === bench.item ? " sel" : ""),
  );
  b.setAttribute("role", "listitem");
  b.dataset.ref = item.ref;
  b.style.setProperty("--depth", depth);
  if (item.path) b.append(element("span", null, "bench-mark"));
  b.append(mathText("span", item.title || item.ref));
  const tags = [];
  if (item.path && !item.on_plan) tags.push("not on the plan");
  else if (depth || item.group === "plan") tags.push(benchModel.toneWord(item));
  if (item.kind === "conversation")
    tags.push(item.turns + (item.turns === 1 ? " turn" : " turns"));
  const tag = tags.filter(Boolean).join(" · ");
  if (tag) b.append(element("small", tag));
  b.onclick = () => openItem(item.ref);
  return b;
}

function detail(stage, items) {
  const item = items.find((i) => i.ref === bench.item);
  const box = element("article", null, "bench-detail");
  // Shown only while the Partner beside it has folded the list away.
  box.append(
    button(
      "‹ Show the list",
      () => box.parentNode?.classList.add("listed"),
      "link bench-unfold",
    ),
  );
  if (item) box.dataset.ref = item.ref;
  if (!item) {
    box.append(element("p", "Choose an item on the left.", "bench-hint"));
    return box;
  }
  const node = nodes.get(item.ref);
  const eyebrow = item.kind + (node ? "  ·  " + item.ref : "");
  box.append(element("small", eyebrow, "bench-kind"));
  box.append(mathText("h3", item.title || item.ref));
  if (node?.statement) box.append(prose(node.statement));
  if (item.path) {
    box.append(path(item));
    const reason = benchModel.why(stage.id, item);
    if (reason) box.append(element("p", reason, "bench-why"));
  }
  if (item.note)
    box.append(
      item.kind === "question"
        ? prose(item.note)
        : element("p", item.note, "bench-note"),
    );
  if (item.record) box.append(recordView(item.record));
  if (item.kind === "conversation") {
    box.append(element("p", "", "bench-note"));
    box.lastChild.append("Started ", when(item.created));
    if (item.about && nodes.has(item.about))
      box.append(
        element(
          "p",
          "About " + (nodes.get(item.about).title || item.about),
          "bench-note",
        ),
      );
  }
  if (node) box.append(relations(node));
  if (node?.checks?.length) box.append(checks(node));
  if (node) box.append(...notes(node.id));
  bench.notes = notesKey(item.ref);
  box.append(actions(item, node));
  return box;
}

// A review or a publication as its author recorded it (W5b).
function recordView(r) {
  const box = element("div", null, "bench-rel");
  const line = (label, ...what) => {
    const p = element("p");
    p.append(element("small", label + " "), ...what);
    box.append(p);
  };
  for (const ref of r.statements)
    line(
      "About",
      nodes.has(ref)
        ? button(nodes.get(ref).title || ref, () => homeOf(ref), "bench-link")
        : ref,
    );
  line("What", r.scope);
  if (r.source) line("Source", r.source);
  line("Recorded by", r.by + ", " + r.role + ", ", when(r.at));
  return box;
}

// The statement itself, not its line among the records.
function homeOf(ref) {
  const home = benchModel.stageOf(bench.data.stages, ref, null);
  if (home) bench.stage = home;
  openItem(ref);
}

// What the mathematician wrote or decided on the statement (formerly Work).
function notes(ref) {
  const work = window.workUI;
  if (!work) return [];
  const mine = work.about(ref);
  const box = element("div", null, "bench-notes");
  box.append(element("h4", "Your notes and decisions"));
  for (const t of mine) {
    const last = t.events?.at(-1);
    const b = button("", () => work.item(t.id), "bench-link");
    b.append(
      element("span", work.kindWord(t.kind) + " · " + t.title),
      element(
        "small",
        " · " +
          (last ? historyModel.ACTIONS[last.action] || last.action : t.status) +
          (t.note ? ": " + t.note : ""),
      ),
    );
    box.append(b);
  }
  if (work.canKeep(ref))
    box.append(button("Keep a note on this", () => work.keep(ref), "link"));
  return mine.length || work.canKeep(ref) ? [box] : [];
}

// Stated → Proved → Lean → Matches words → Reviewed → Published.
function path(item) {
  const list = element("ol", null, "bench-path");
  list.setAttribute("aria-label", "Where this statement stands");
  for (const s of item.path) {
    const look = benchModel.step(s);
    const li = element("li", null, look.cls);
    li.title = s.reason;
    li.append(element("span", look.mark), s.label);
    list.append(li);
  }
  return list;
}

function relations(node) {
  const box = element("div", null, "bench-rel");
  const names = (refs) => {
    const p = element("span");
    refs.forEach((r, i) => {
      if (i) p.append(", ");
      if (nodes.has(r) && bench.data) {
        const b = button(
          nodes.get(r).title || r,
          () => findItem(r),
          "bench-link",
        );
        p.append(b);
      } else p.append(r);
    });
    return p;
  };
  const uses = node.uses || [];
  const by = benchModel.usedBy(snapshot.nodes, node.id);
  if (uses.length) {
    const p = element("p");
    p.append(element("small", "Uses "), names(uses));
    box.append(p);
  }
  if (by.length) {
    const p = element("p");
    p.append(element("small", "Used by "), names(by));
    box.append(p);
  }
  return box;
}

// A statement named in the detail: in this stage if it is here, else where
// it lives (Results first, as Open in the Workbench does), else in the first
// stage that lists it, such as Experiment for a computer run.
function findItem(ref) {
  if (!currentStage().items.some((i) => i.ref === ref)) {
    const home =
      benchModel.stageOf(bench.data.stages, ref, null) ??
      bench.data.stages.find((s) => s.items.some((i) => i.ref === ref))?.id;
    if (home) bench.stage = home;
  }
  openItem(ref);
}

function checks(node) {
  const box = element("div", null, "bench-checks");
  box.append(element("h4", "Checks MathHarness recorded"));
  const list = element("ul");
  for (const c of node.checks) {
    const li = element("li");
    li.append(
      element("strong", c.kind + " · " + c.verdict),
      " · " + (c.by || "") + " · ",
      when(c.at),
    );
    if (c.current === false)
      li.append(element("small", " · for an earlier text"));
    list.append(li);
  }
  box.append(list);
  return box;
}

function actions(item, node) {
  const box = element("div", null, "bench-actions");
  const file =
    node?.file ||
    item.record?.file ||
    (item.kind === "question" ? "journal/" + item.ref + ".md" : null);
  if (item.kind === "conversation") {
    box.append(
      button("Open the conversation", () =>
        window.partnerUI?.open(item.ref.slice("thread:".length)),
      ),
    );
    return box;
  }
  if (item.record && !item.record.committed && window.actionsUI?.available())
    box.append(
      button(
        "Make it count",
        () => actionsUI.committing(item.record.id),
        "bench-primary",
      ),
    );
  for (const o of itemActions(item, node))
    box.append(button(o.label, () => actionsUI.open(o), "bench-act"));
  partnerButton(box, node ? item.ref : null);
  if (node) {
    box.append(
      button("Read in full", () => select(item.ref)),
      button("Show in Graph", () => showItemInGraph(item.ref)),
    );
  }
  if (file)
    box.append(button("Open in Files", () => window.filesUI.open(file)));
  if (file) editorButton(box, file);
  return box;
}

function partnerButton(box, ref) {
  if (!window.partnerUI) return;
  box.append(
    button(
      ref ? "Ask the Partner about this" : "Ask the Partner",
      () => window.partnerUI.discuss(ref),
      "bench-primary",
    ),
  );
}

function editorButton(box, file) {
  const desktop = window.mathfactoryDesktop;
  if (!desktop?.openInEditor) return;
  const b = button("Open in editor", async () => {
    try {
      await desktop.openInEditor($("projects").value, file);
    } catch (e) {
      b.textContent = "Could not open: " + e.message;
    }
  });
  box.append(b);
}

// The Graph, filtered by the open stage, with the item selected if it is a
// statement. One history entry: Back returns here.
function showItemInGraph(ref) {
  const known = ref && nodes.has(ref);
  const target = routeHash("graph", known ? ref : null);
  history.pushState(null, "", target);
  expectedRoute = target;
  window.graphUI.pending = known ? ref : "";
  window.graphUI.pendingStage = bench.stage === "problem" ? null : bench.stage;
  $("graph").click();
}
