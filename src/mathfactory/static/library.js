"use strict";
function area(id, title) {
  const root = $("library");
  root.dataset.area = id;
  // Pages reached from the Workbench keep its menu entry lit.
  const lit = BENCH_PAGES.includes(id) ? "workbench" : id;
  for (const b of $("areas").querySelectorAll("button"))
    b.setAttribute("aria-pressed", String(b.id === lit));
  const reader = id === "workspace";
  main.hidden = !reader || !snapshot;
  $("mobile").hidden = !reader;
  root.hidden = reader;
  window.partnerUI?.area(reader);
  writeRoute();
  root.replaceChildren();
  root.scrollTop = 0;
  if (reader) return;
  const body = element("div", null, "shelf");
  root.append(body);
  body.append(
    element(
      "p",
      id === "dashboard" ? "Math Factory" : snapshot?.name || "No project",
      "eyebrow",
    ),
    element("h1", title),
  );
  // A sentence on what the area is for (settings.js).
  const what = typeof whatIsThis === "function" ? whatIsThis(id) : null;
  if (what) body.append(what);
  return body;
}
const WORK_PARTS = ["next", "work"];
// Not in the menu since W4 (ADR 0020): each is reached from an item or a stage.
const BENCH_PAGES = [...WORK_PARTS, "workspace"];
// The tabs over Work.
function workParts(active) {
  const nav = element("nav", null, "work-parts");
  nav.setAttribute("aria-label", "Your notes and suggestions");
  for (const [id, label] of [
    ["next", "Suggested"],
    ["work", "Your notes"],
  ]) {
    const b = button(label, () => $(id).click(), "work-part");
    b.setAttribute("aria-pressed", String(id === active));
    nav.append(b);
  }
  return nav;
}
$("workspace").onclick = () => {
  if ($("library").dataset.area === "work" && window.workUI.openSelected())
    return;
  area("workspace");
  // Back in the reader, the Partner talks about what is read there, also when
  // another area detached it.
  if (current) window.partnerUI?.bind(current.id);
};
function readNode(id) {
  area("workspace");
  select(id);
}
$("dashboard").onclick = async () => {
  const body = area("dashboard", "Research projects");
  body.append(
    element(
      "p",
      "Read-only snapshots from configured MathHarness projects.",
      "meta",
    ),
  );
  for (const option of $("projects").options) {
    const id = option.value;
    const row = button(
      "",
      () => {
        $("projects").value = id;
        $("projects").onchange();
      },
      "project-row",
    );
    body.append(row);
    row.append(element("code", id), element("span", "Reading…"));
    try {
      const data = await get(
        "/api/projects/" + encodeURIComponent(id) + "/snapshot",
      );
      row.replaceChildren(
        element("code", id),
        element("strong", data.title || data.name),
        stageBar(id),
        element("span", data.nodes.length + " statements"),
        element(
          "span",
          data.progress.solid + " / " + data.progress.total + " route solid",
        ),
        (() => {
          const cell = element("small");
          cell.append(when(data.generated_at));
          return cell;
        })(),
        element("span", "→"),
      );
    } catch {
      row.lastChild.textContent = "Unavailable · Retry";
    }
  }
  await recentProjects(body);
  window.setupUI?.first(body);
};
// The Workbench's seven stages of a project as a row of dots (ADR 0020, W3).
// Filled when the stages are read; empty if they cannot be.
function stageBar(id) {
  const bar = element("span", null, "stage-bar");
  get("/api/projects/" + encodeURIComponent(id) + "/workbench")
    .then((w) => {
      const said = [];
      for (const s of w.stages) {
        const words = s.name + ": " + benchModel.STATE_WORDS[s.state];
        const dot = element("span", null, "stage-bar-dot " + s.state);
        dot.title = words + " · " + s.count;
        said.push(words);
        bar.append(dot);
      }
      bar.setAttribute("role", "img");
      bar.setAttribute("aria-label", "Workbench: " + said.join(", "));
    })
    .catch(() => bar.replaceChildren());
  return bar;
}
// Projects opened before, and a field for another folder. Only an installed
// Math Factory (`mathfactory open`) answers /api/recent.
async function recentProjects(body) {
  let entries;
  try {
    entries = await get("/api/recent");
  } catch {
    return;
  }
  if (!body.isConnected) return;
  const intro = body.querySelector(".meta");
  if (intro)
    intro.textContent = $("projects").options.length
      ? "The projects open now, and those opened before."
      : "No project is open yet. Choose one opened before, or open a folder.";
  const error = element("p", "", "meta recent-error");
  error.setAttribute("role", "alert");
  const open = async (path, control) => {
    control.disabled = true;
    error.textContent = "";
    try {
      await openFolder(path);
    } catch (e) {
      error.textContent = e.message;
      control.disabled = false;
    }
  };
  // Only `mathfactory open` can make one; the read-only server has no such route.
  if (window.choresUI)
    body
      .querySelector("h1")
      ?.after(
        button(
          "New project…",
          () => choresUI.newProject(),
          "bench-act new-project",
        ),
      );
  const others = entries.filter((e) => !e.open);
  const section = element("section", null, "recent");
  section.append(element("h2", "Opened before"));
  if (!others.length)
    section.append(
      element(
        "p",
        entries.length
          ? "Every project opened before is open."
          : "No project opened before.",
        "meta",
      ),
    );
  for (const entry of others) {
    const row = button("", () => open(entry.path, row), "project-row");
    const time = element("small");
    time.append(when(entry.opened));
    row.append(
      element("strong", entry.name),
      element("code", entry.path),
      time,
      element("span", "→"),
    );
    section.append(row);
  }
  const form = element("form", null, "recent-open");
  const label = element("label", "Open a project folder");
  const field = element("input");
  field.id = "recent-path";
  field.placeholder = "/path/to/project";
  field.autocomplete = "off";
  field.spellcheck = false;
  label.htmlFor = field.id;
  const go = element("button", "Open");
  go.type = "submit";
  form.append(label, field, go);
  form.onsubmit = (e) => {
    e.preventDefault();
    if (field.value.trim()) open(field.value.trim(), go);
  };
  section.append(form, error);
  body.append(section);
}
// History: the project's timeline, newest first (decided on 17 December 2026).
const historyState = { by: {}, shown: 150 };
$("history").onclick = () => showHistory();
async function showHistory() {
  const body = area("history", "History");
  if (!snapshot) return;
  const id = $("projects").value;
  body.append(
    element(
      "p",
      "What happened in this project, and when: the journal, the checks, reviews and publication, the commits and your own notes and decisions. The Graph shows where the project stands; this shows how it got there.",
      "meta",
    ),
  );
  const status = element("p", "Reading the history…", "meta");
  status.setAttribute("role", "status");
  body.append(status);
  let commits = [],
    note = "";
  try {
    const answer = await get(
      "/api/projects/" + encodeURIComponent(id) + "/commits",
    );
    commits = answer.commits;
    if (!answer.git) note = "The project is not a Git repository: no commits.";
    else if (answer.truncated)
      note = "Only the latest " + commits.length + " commits are shown.";
  } catch (e) {
    note = "The commits cannot be read: " + e.message;
  }
  const records = (await window.actionsUI?.recorded()) ?? [];
  const open = await window.choresUI?.uncommitted();
  if (!body.isConnected || $("projects").value !== id) return;
  const all = historyModel.timeline({
    records,
    nodes: [...nodes.values()],
    journal: snapshot.journal,
    commits,
    work: window.workUI?.items() || [],
  });
  status.remove();
  const by = historyState.by.project === id ? historyState.by : { project: id };
  historyState.by = by;
  const bar = element("div", null, "history-bar");
  const kinds = element("div", null, "work-parts");
  kinds.setAttribute("aria-label", "Show");
  const kindButtons = [];
  for (const [kind, label] of [
    ["", "All"],
    ...Object.entries(historyModel.KINDS),
  ]) {
    const count = kind ? all.filter((e) => e.kind === kind).length : all.length;
    const b = button(
      label + " · " + count,
      () => {
        by.kind = kind;
        draw();
      },
      "work-part",
    );
    b.dataset.kind = kind;
    kindButtons.push(b);
    kinds.append(b);
  }
  const statement = element("select");
  statement.setAttribute("aria-label", "Statement");
  statement.add(new Option("All statements", ""));
  for (const n of nodes.values())
    statement.add(new Option(n.title || n.id, n.id));
  statement.value = by.statement || "";
  statement.onchange = () => {
    by.statement = statement.value;
    draw();
  };
  const search = element("input");
  search.type = "search";
  search.placeholder = "Find in the history";
  search.setAttribute("aria-label", "Find in the history");
  search.value = by.query || "";
  search.oninput = () => {
    by.query = search.value;
    draw();
  };
  bar.append(kinds, statement, search);
  const list = element("div", null, "history-list");
  if (open) body.append(open);
  body.append(bar);
  if (note) body.append(element("p", note, "meta"));
  body.append(list);
  function draw() {
    for (const b of kindButtons)
      b.setAttribute(
        "aria-pressed",
        String(b.dataset.kind === (by.kind || "")),
      );
    const shown = historyModel.filter(all, by);
    list.replaceChildren();
    if (!shown.length) {
      list.append(
        element(
          "p",
          all.length
            ? "Nothing matches."
            : "Nothing recorded yet. Journal entries (mh journal), checks, reviews, commits and your own decisions appear here.",
          "meta",
        ),
      );
      return;
    }
    for (const [day, entries] of historyModel.days(
      shown.slice(0, historyState.shown),
    )) {
      list.append(element("h3", day, "history-day"));
      for (const e of entries) list.append(historyEntry(e));
    }
    if (shown.length > historyState.shown)
      list.append(
        button(
          "Show older · " + (shown.length - historyState.shown) + " more",
          () => {
            historyState.shown += 150;
            draw();
          },
          "link",
        ),
      );
  }
  draw();
}
function historyEntry(e) {
  const row = element("details", null, "history-entry " + e.kind);
  const summary = element("summary");
  const time = element(
    "time",
    new Date(e.at).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    }),
  );
  time.dateTime = e.at;
  summary.append(
    time,
    element("span", historyModel.KINDS[e.kind], "history-kind"),
    element(
      "span",
      e.label + (e.verdict ? " · " + e.verdict : ""),
      "history-label",
    ),
    element("span", e.title, "history-title"),
    element("span", e.by || "", "history-by"),
  );
  if (e.kind === "check" && !e.current)
    summary.append(element("span", "Old seal", "history-old"));
  row.append(summary);
  const detail = element("div", null, "history-detail");
  // The line above may cut a long title; opened, it is shown whole.
  if (e.title && e.title.length > 60)
    detail.append(element("p", e.title, "history-full"));
  if (e.text) detail.append(prose(e.text));
  if (e.files?.length) {
    const files = element("ul", null, "history-files");
    for (const f of e.files.slice(0, 30)) {
      const li = element("li");
      li.append(button(f, () => window.filesUI.open(f), "link"));
      files.append(li);
    }
    if (e.files.length > 30)
      files.append(element("li", "… " + (e.files.length - 30) + " more"));
    detail.append(files);
  }
  const links = element("div", null, "history-links");
  for (const id of e.statements)
    if (nodes.has(id))
      links.append(
        button(nodes.get(id).title || id, () => readNode(id), "link"),
      );
  if (e.kind === "check" && e.file)
    links.append(
      button("Read the record", () => window.filesUI.open(e.file), "link"),
    );
  if (e.kind === "mine" && e.item)
    links.append(
      button("Open in Work", () => window.workUI.item(e.item), "link"),
    );
  if (links.childElementCount) detail.append(links);
  if (detail.childElementCount) row.append(detail);
  else row.classList.add("bare");
  return row;
}
$("next").onclick = () => {
  const body = area("next", "What MathHarness suggests");
  if (!snapshot) return;
  body.append(
    workParts("next"),
    element(
      "p",
      "What MathHarness suggests for the current route. Nothing here runs by itself.",
      "meta",
    ),
  );
  suggestions(body);
};
function suggestions(body) {
  for (const a of snapshot.next) {
    const row = element("div", null, "suggestion");
    row.append(element("strong", a.action), element("span", a.why));
    if (nodes.has(a.node))
      row.append(button(a.node, () => readNode(a.node), "link"));
    body.append(row);
  }
  if (!snapshot.next.length)
    body.append(element("p", "No actions suggested for the current route."));
}
