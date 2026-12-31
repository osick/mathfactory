"use strict";
const $ = (id) => document.getElementById(id);
const main = document.querySelector("main"),
  footer = document.querySelector("footer");
let snapshot,
  nodes = new Map(),
  current,
  stack = [],
  request = 0,
  filter = 0,
  tab = 0;
function element(tag, text, cls) {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
// Local time for reading, with the exact recorded value kept in the tooltip.
function when(at) {
  const date = new Date(at);
  if (!at || isNaN(date)) return element("span", at || "Time unknown");
  const t = element(
    "time",
    date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }),
  );
  t.dateTime = date.toISOString();
  t.title = at;
  return t;
}
function button(text, action, cls) {
  const b = element("button", text, cls);
  b.onclick = action;
  return b;
}
function group(id, action) {
  const choices = [...$(id).children];
  function set(i) {
    choices.forEach((b, k) => b.setAttribute("aria-pressed", String(i === k)));
    action(i);
  }
  choices.forEach((b, i) => (b.onclick = () => set(i)));
  return set;
}
const pane = group("mobile", (i) => {
  main.dataset.pane = i;
  main.classList.remove("focus");
  $("expand").textContent = "Focus";
});
const scope = group("filters", (i) => {
  filter = i;
  list();
});
const inspector = group("tabs", (i) => {
  tab = i;
  panel();
});
function theme() {
  const choice = $("theme").value;
  document.documentElement.classList.toggle(
    "dark",
    choice === "dark" || (choice === "system" && dark.matches),
  );
}
// The menu stands at the side on a wide screen. The reader may move it to the top.
function menu(top) {
  document.documentElement.classList.toggle("topbar", top);
  $("menu").textContent = top ? "Menu at side" : "Menu at top";
  $("menu").setAttribute("aria-pressed", String(top));
}
$("menu").onclick = () => {
  const top = !document.documentElement.classList.contains("topbar");
  menu(top);
  try {
    localStorage.setItem("menu", top ? "top" : "side");
  } catch {}
  window.dispatchEvent(new Event("resize"));
};
try {
  menu(localStorage.getItem("menu") === "top");
} catch {
  menu(false);
}
const dark = matchMedia("(prefers-color-scheme: dark)");
dark.onchange = theme;
try {
  $("theme").value = localStorage.getItem("appearance") || "system";
} catch {}
$("theme").onchange = () => {
  theme();
  try {
    localStorage.setItem("appearance", $("theme").value);
  } catch {}
};
theme();
function link(id, label = id) {
  return nodes.has(id)
    ? button(label, () => select(id), "link")
    : element("span", id + " (unresolved)", "warn");
}
function badge(n) {
  return element(
    "small",
    (n.solid ? "✓ " : "○ ") + (n.status_text || n.status),
    n.solid ? "good" : "warn",
  );
}
function list() {
  const q = $("query").value.trim().toLowerCase();
  const out = $("list");
  out.replaceChildren();
  for (const n of nodes.values()) {
    if ((filter === 1 && !n.on_route) || (filter === 2 && !n.is_goal)) continue;
    if (
      ![n.title, n.id, n.status, n.status_text]
        .join(" ")
        .toLowerCase()
        .includes(q)
    )
      continue;
    const b = button(n.title || n.id, () => select(n.id), "item");
    b.append(badge(n));
    b.setAttribute("aria-current", String(n === current));
    out.append(b);
  }
  $("count").textContent = out.childElementCount;
  if (!out.childElementCount)
    out.append(
      element(
        "p",
        nodes.size ? "No matching statements." : "No statements yet.",
        "meta",
      ),
    );
}
$("query").oninput = list;
// What a project without statements needs next, in the Workspace and the Graph.
function firstSteps() {
  const box = element("section", null, "first-steps");
  const steps = element("ol");
  const step = (text, ...actions) => {
    const li = element("li");
    li.append(element("span", text));
    for (const a of actions) li.append(" ", a);
    steps.append(li);
  };
  step(
    "Describe the problem in PROBLEM.md, in your own words: the question, what would count as an answer, what is known.",
    button("Open PROBLEM.md", () => window.filesUI.open("PROBLEM.md"), "link"),
  );
  step(
    "Or let the Partner draft it: choose Let it work and tell it the question in your words. It writes PROBLEM.md in a copy, and you keep it or not.",
  );
  step(
    "The goal is blueprint/main.md, the statement that answers the problem. MathHarness keeps every statement in blueprint/.",
  );
  step(
    "After a change, read the project again.",
    button("Read the project again", () => $("refresh").click(), "link"),
  );
  box.append(
    element("h2", "No statements yet"),
    element(
      "p",
      "Math Factory shows what MathHarness records. This project has no statements so far. To begin:",
    ),
    steps,
  );
  return box;
}
const observer = new ResizeObserver(() =>
  document.querySelectorAll(".graph").forEach(draw),
);
function draw(g) {
  const svg = g.firstChild,
    box = g.getBoundingClientRect(),
    root = g.children[2].getBoundingClientRect();
  svg.replaceChildren();
  for (const b of g.querySelectorAll("button")) {
    const r = b.getBoundingClientRect(),
      x = r.right - box.left,
      y = r.top + r.height / 2 - box.top,
      u = root.left - box.left,
      v = root.top + root.height / 2 - box.top,
      m = (x + u) / 2;
    const path = document.createElementNS(svg.namespaceURI, "path");
    path.setAttribute("d", `M${x},${y} C${m},${y} ${m},${v} ${u},${v}`);
    svg.append(path);
    b.onmouseenter = b.onfocus = () => path.classList.add("active");
    b.onmouseleave = b.onblur = () => path.classList.remove("active");
  }
}
function graph(out, n) {
  out.append(element("h3", "Dependencies · " + n.uses.length));
  const g = element("div", null, "graph"),
    col = element("div");
  for (const id of n.uses) {
    const b = link(id);
    b.classList.remove("link");
    if (nodes.has(id)) b.append(element("br"), badge(nodes.get(id)));
    col.append(b);
  }
  const root = element("div", n.id, "root");
  root.append(element("br"), badge(n));
  g.append(
    document.createElementNS("http://www.w3.org/2000/svg", "svg"),
    col,
    root,
  );
  if (n.uses.length) {
    out.append(g);
    observer.observe(g);
  } else out.append(element("small", "No linked dependencies."));
  for (const id of n.missing_uses)
    out.append(element("p", "Missing dependency · " + id, "warn"));
  if (n.used_by.length)
    out.append(element("h3", "Used by"), ...n.used_by.map((id) => link(id)));
}
function select(id, remember = true) {
  if (!$("library").hidden) area("workspace");
  if (current && remember && current.id !== id)
    stack.push([current.id, $("reader").scrollTop]);
  current = nodes.get(id);
  $("overview").disabled = !nodes.size;
  $("back").disabled = !stack.length;
  $("path").textContent = snapshot.name + (current ? "  /  " + current.id : "");
  if (!main.classList.contains("focus")) pane(1);
  list();
  observer.disconnect();
  const out = element("div");
  $("reader").replaceChildren(out);
  $("reader").scrollTop = 0;
  if (!current) {
    out.append(firstSteps());
    inspector(2);
    // The Partner talks about a project without statements too.
    window.partnerUI?.selected(null);
    writeRoute();
    return;
  }
  const n = current;
  out.append(
    element(
      "div",
      n.kind + (n.is_goal ? "  /  Goal" : "") + "  ·  " + n.id,
      "eyebrow",
    ),
    element("h1", n.title || n.id),
    prose(n.statement),
  );
  if (n.error) out.append(element("p", n.error, "warn"));
  if (n.proof) out.append(element("h3", "Proof"), prose(n.proof));
  for (const [key, text] of Object.entries(n.sections))
    out.append(element("h3", key), prose(text));
  graph(out, n);
  window.workUI?.statement(n);
  const title = out.querySelector("h1");
  title.tabIndex = -1;
  title.focus({ preventScroll: true });
  inspector(0);
  window.partnerUI?.selected(id);
  writeRoute();
}
$("back").onclick = () => {
  const [id, y] = stack.pop();
  select(id, false);
  $("reader").scrollTop = y;
};
$("expand").onclick = () => {
  $("expand").textContent = main.classList.toggle("focus")
    ? "Exit focus"
    : "Focus";
};
function panel() {
  const p = $("panel"),
    n = current,
    s = snapshot;
  p.replaceChildren();
  p.scrollTop = 0;
  const head = (t) => p.append(element("h3", t));
  function field(title, value) {
    if (value) {
      head(title);
      p.append(element("p", value));
    }
  }
  function details(label, body) {
    const d = element("details");
    d.append(element("summary", label), prose(body));
    p.append(d);
    return d;
  }
  if (tab === 3 && n) {
    window.workUI?.related(p, n.id);
    return;
  }
  if (tab === 2) {
    head(s.title || s.name);
    p.append(prose(s.problem));
    field("Goals", s.goal_reached ? "Goal reached" : "Goal not reached");
    for (const id of s.goals) p.append(link(id));
    field("Problem", s.problem_frozen ? "Frozen" : "Not frozen");
    field(
      "Reported cost",
      typeof s.spent?.usd === "number" ? "$" + s.spent.usd : "Unknown",
    );
    return;
  }
  if (tab === 1) {
    head("Research journal · " + s.journal.length);
    if (!s.journal.length) p.append("No journal entries.");
    for (const j of s.journal) {
      const d = details(
        j.kind + " · " + (j.title || j.id),
        [j.body, j.why, j.reopen_if, j.answer].filter(Boolean).join("\n\n"),
      );
      for (const id of j.nodes) d.append(link(id));
    }
    return;
  }
  if (n) {
    head("MathHarness status");
    p.append(
      badge(n),
      element(
        "p",
        n.solid
          ? "Solid according to MathHarness"
          : "Not solid according to MathHarness",
      ),
    );
    field("Status notes", n.notes.join("\n"));
    if (n.weak.length) {
      head("Unsolid dependencies");
      for (const id of n.weak) p.append(link(id));
    }
    field("Source", n.source);
    field("Lean declarations", n.lean.join("\n"));
    field("Recorded command", n.check);
    field("Bounds", n.bounds);
    head("Recorded checks · " + n.checks.length);
    if (!n.checks.length)
      p.append(element("small", "No checks recorded for this statement."));
    for (const c of n.checks) {
      const d = details(c.kind + " · " + c.verdict, c.body);
      d.firstChild.append(
        element("small", c.current ? "Seal matches" : "Old seal", "seal"),
        element("small", c.by + " · " + c.at),
      );
    }
    if (n.checks.length)
      p.append(
        element(
          "p",
          "Seal match refers to statement text. It does not establish environment freshness.",
          "meta",
        ),
      );
  }
  head("Suggested next steps");
  if (!s.next.length) p.append("None reported.");
  for (const a of s.next)
    p.append(
      a.node
        ? link(a.node, a.action + " / " + a.node)
        : element("strong", a.action),
      element("small", a.why),
    );
}
// A private launch link carries its capability in the fragment. The Partner
// and `mathfactory open` print one. It is kept for this tab only and removed
// from the address. Without one, as in development, no header is sent.
const localHeaders = (() => {
  const key = "mathfactory-chat";
  const capability = address.capability(location.hash);
  if (capability) {
    sessionStorage.setItem(key, capability);
    history.replaceState(null, "", location.pathname);
  }
  // A link pasted into a tab that is already open only changes the fragment.
  // Start again so that it is read like a fresh launch.
  window.addEventListener("hashchange", () => {
    if (address.capability(location.hash)) location.reload();
  });
  const stored = sessionStorage.getItem(key);
  if (!stored) return () => ({});
  const authorization = "Bearer " + stored;
  return () => ({ Authorization: authorization });
})();
// A failed request, with the answer's status for a caller that must tell one
// failure from another.
function requestError(message, status) {
  const e = Error(message);
  e.status = status;
  return e;
}
async function get(path) {
  const r = await fetch(path, { cache: "no-store", headers: localHeaders() });
  if (r.status === 401)
    throw requestError("Open the current private launch link.", 401);
  if (!r.ok) throw requestError("Request failed (" + r.status + ")", r.status);
  return r.json();
}
async function post(path, data) {
  const r = await fetch(path, {
    method: "POST",
    cache: "no-store",
    headers: { ...localHeaders(), "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (r.status === 401)
    throw requestError("Open the current private launch link.", 401);
  const value = await r.json().catch(() => ({}));
  if (!r.ok)
    throw requestError(
      typeof value.detail === "string"
        ? value.detail
        : "Request failed (" + r.status + ")",
      r.status,
    );
  return value;
}
// Open a project by its folder and show it. Only an installed Math Factory
// offers this; the server checks the folder.
async function openFolder(path) {
  const { id } = await post("/api/open", { path });
  await showProject(id);
}
async function showProject(id) {
  if (![...$("projects").options].some((o) => o.value === id))
    $("projects").append(new Option(id, id));
  $("projects").value = id;
  current = null;
  landing = true;
  area("workspace");
  await refresh();
}
// Routes are formatted and parsed in address.js.
// A project opens in the Workbench (ADR 0020): at launch, when another project
// is chosen and when one is opened by its folder. An address wins.
let landing = true;
let pendingRoute = null,
  expectedRoute = null,
  routeQueued = false;
const routeHash = (areaId, statement) =>
  address.format($("projects").value, areaId, statement);
const readRoute = () => address.parse(location.hash);
function writeRoute() {
  if (routeQueued) return;
  routeQueued = true;
  // One update per turn, after every view involved has settled.
  queueMicrotask(() => {
    routeQueued = false;
    if (!snapshot) return;
    const shown = $("library").hidden ? "" : $("library").dataset.area;
    const areaId = address.area(shown);
    // The Workbench writes its address once its stages are read.
    if (areaId === "workbench" && window.benchUI?.loading) return;
    const reading = areaId === "workspace" && current;
    document.title = [
      reading ? current.title || current.id : $(areaId).textContent.trim(),
      snapshot.name,
      "Math Factory",
    ].join(" · ");
    const hash = routeHash(
      areaId,
      areaId === "graph"
        ? window.graphUI?.statement
        : areaId === "files"
          ? window.filesUI?.path
          : areaId === "workbench"
            ? window.benchUI?.address
            : current?.id,
    );
    if (expectedRoute) {
      // Arriving from history or a bookmark: wait for that view, then only tidy.
      if (hash !== expectedRoute) return;
      expectedRoute = null;
      if (hash !== location.hash) history.replaceState(null, "", hash);
    } else if (hash !== location.hash)
      history[location.hash.startsWith("#/") ? "pushState" : "replaceState"](
        null,
        "",
        hash,
      );
  });
}
function showRoute(r) {
  // An area that left the menu, or that is no area any more, opens the
  // matching stage of the Workbench (ADR 0020, W4).
  const replaced = Object.hasOwn(address.replaced, r.area);
  const offered = !$(address.area(r.area)).hidden;
  if (replaced && (!address.areas.includes(r.area) || !offered))
    r = { ...r, area: "workbench", statement: address.replaced[r.area] };
  else if (!offered) r = { ...r, area: "workbench", statement: "" };
  const areaId = address.area(r.area);
  const statement = nodes.has(r.statement) ? r.statement : current?.id;
  expectedRoute = routeHash(
    areaId,
    areaId === "files" || areaId === "workbench"
      ? r.statement || null
      : areaId === "graph" && !nodes.has(r.statement)
        ? null
        : statement,
  );
  if (areaId === "graph")
    window.graphUI.pending = nodes.has(r.statement) ? r.statement : "";
  if (areaId === "workbench") window.benchUI.pending = r.statement || "";
  if (areaId === "files") {
    // Back and Forward inside Files only change the file.
    if (
      r.statement &&
      $("library").dataset.area === "files" &&
      !$("library").hidden
    ) {
      if (r.statement !== window.filesUI.path)
        r.statement === CHECKS ? showChecks() : openFile(r.statement);
      writeRoute();
      return;
    }
    window.filesUI.pending = r.statement || null;
  }
  if (areaId !== "workspace") $(areaId).click();
  else {
    if (!$("library").hidden) area("workspace");
    if (statement && current?.id !== statement) select(statement, false);
  }
  writeRoute();
}
window.addEventListener("popstate", () => {
  const r = readRoute();
  if (!r || !snapshot) return;
  const known = [...$("projects").options].some((o) => o.value === r.project);
  if (known && r.project !== $("projects").value) {
    $("projects").value = r.project;
    current = null;
    pendingRoute = r;
    refresh();
  } else showRoute(r);
});
// A real click is a new intention and ends any wait for a history target.
document.addEventListener(
  "click",
  (e) => {
    if (e.isTrusted) expectedRoute = null;
  },
  true,
);
$("skip").onclick = () => {
  const title = document.querySelector(
    $("library").hidden ? "#reader h1" : "#library h1",
  );
  if (!title) return;
  title.tabIndex = -1;
  title.focus();
};
function clear() {
  window.workUI?.reset();
  window.partnerUI?.clear();
  $("library").replaceChildren();
  $("library").hidden = true;
  $("mobile").hidden = false;
  $("areas")
    .querySelectorAll("button")
    .forEach((b) =>
      b.setAttribute("aria-pressed", String(b.id === "workspace")),
    );
  main.hidden = true;
  observer.disconnect();
  nodes.clear();
  snapshot = current = null;
  stack = [];
  for (const id of ["path", "list", "reader", "panel"]) $(id).replaceChildren();
  footer.replaceChildren();
}
async function refresh() {
  const token = ++request,
    id = $("projects").value,
    prior =
      current?.id ?? pendingRoute?.statement ?? window.partnerUI?.prior(id);
  clear();
  $("state").textContent = "Reading MathHarness…";
  try {
    const s = await get(
      "/api/projects/" + encodeURIComponent(id) + "/snapshot",
    );
    if (token !== request) return;
    snapshot = s;
    nodes = new Map(s.nodes.map((n) => [n.id, n]));
    $("state").textContent = "";
    main.hidden = false;
    $("query").value = "";
    scope(0);
    select(
      nodes.has(prior)
        ? prior
        : (s.goals.find((k) => nodes.has(k)) ?? s.nodes[0]?.id),
    );
    const source = element("span", "MathHarness " + s.version + "  ·  ");
    source.append(when(s.generated_at));
    footer.append(
      source,
      element(
        "span",
        `Route ${s.progress.solid}/${s.progress.total} solid  ·  ${s.problem_frozen ? "Frozen" : "Not frozen"}  ·  ${s.goal_reached ? "Goal reached" : "Goal not reached"}`,
      ),
    );
    window.workUI?.loaded();
    const route = pendingRoute;
    pendingRoute = null;
    const land = landing && !$("workbench").hidden;
    landing = false;
    if (route) showRoute(route);
    else if (land) $("workbench").click();
    else writeRoute();
  } catch (e) {
    if (token === request) {
      clear();
      $("state").textContent = "Snapshot unavailable · " + e.message;
    }
  }
}
$("projects").onchange = () => {
  current = null;
  landing = true;
  refresh();
};
// Read the project again after a change, or because the person asks for it.
async function reread() {
  // Read again where one is: the Workbench stays open on its stage.
  if (!$("library").hidden && $("library").dataset.area === "workbench")
    pendingRoute = readRoute();
  await refresh();
}
$("refresh").onclick = reread;
function startWorkspace() {
  get("/api/projects")
    .then((projects) => {
      for (const p of projects) $("projects").append(new Option(p.id, p.id));
      const route = readRoute();
      if (route && projects.some((p) => p.id === route.project)) {
        $("projects").value = route.project;
        pendingRoute = route;
      }
      if (projects.length) return refresh();
      $("state").textContent = "No project open";
      // An installed Math Factory started outside a project: choose one.
      $("dashboard").click();
    })
    .catch((e) => {
      $("state").textContent = e.message;
    });
}
window.addEventListener("DOMContentLoaded", startWorkspace, { once: true });
$("overview").onclick = () => {
  // One history entry for the move: Back returns to this statement.
  const target = routeHash("graph", current?.id || null);
  history.pushState(null, "", target);
  expectedRoute = target;
  window.graphUI.pending = current?.id || "";
  $("graph").click();
};
