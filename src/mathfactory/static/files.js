"use strict";
// The Files area (ADR 0018): the project's own files, read-only. Markdown is
// read rendered; every file can be seen as source and, when Git has changed
// it, against its last commit. CodeMirror shows source and changes. It runs
// read-only here, so that a later editor is the same view made writable.

window.filesUI = {
  path: null,
  pending: null,
  // Open a file of the project from another area.
  open(path) {
    window.filesUI.pending = path;
    $("files").click();
  },
};
const filesState = {
  listing: null,
  project: null,
  file: null,
  mode: null,
  view: null,
};

$("files").onclick = () => showFiles();

// Colours from the page's own variables, so light and dark both work.
const codeHighlight = CM.HighlightStyle.define([
  {
    tag: [CM.tags.keyword, CM.tags.modifier],
    color: "var(--code-keyword)",
    fontWeight: "600",
  },
  {
    tag: [CM.tags.comment, CM.tags.meta],
    color: "var(--code-comment)",
    fontStyle: "italic",
  },
  {
    tag: [CM.tags.string, CM.tags.special(CM.tags.string)],
    color: "var(--code-string)",
  },
  {
    tag: [CM.tags.number, CM.tags.bool, CM.tags.atom],
    color: "var(--code-number)",
  },
  { tag: [CM.tags.heading], color: "var(--accent)", fontWeight: "700" },
  {
    tag: [
      CM.tags.definition(CM.tags.variableName),
      CM.tags.function(CM.tags.variableName),
      CM.tags.typeName,
      CM.tags.className,
    ],
    color: "var(--code-name)",
  },
  { tag: [CM.tags.emphasis], fontStyle: "italic" },
  { tag: [CM.tags.strong], fontWeight: "700" },
  {
    tag: [CM.tags.link, CM.tags.url],
    color: "var(--accent)",
    textDecoration: "underline",
  },
  {
    tag: [CM.tags.processingInstruction, CM.tags.monospace],
    color: "var(--code-string)",
  },
]);
const codeTheme = CM.EditorView.theme({
  "&": {
    height: "100%",
    backgroundColor: "var(--paper)",
    color: "var(--ink)",
    fontSize: "13px",
  },
  ".cm-scroller": {
    fontFamily: "var(--mono, ui-monospace, monospace)",
    lineHeight: "1.55",
  },
  ".cm-gutters": {
    backgroundColor: "var(--bg)",
    color: "var(--dim)",
    borderRight: "1px solid var(--line)",
  },
  ".cm-activeLine, .cm-activeLineGutter": {
    backgroundColor: "color-mix(in srgb, var(--accent) 8%, transparent)",
  },
  "&.cm-focused": { outline: "none" },
  ".cm-panels": { backgroundColor: "var(--bg)", color: "var(--ink)" },
  ".cm-searchMatch": {
    backgroundColor: "color-mix(in srgb, var(--warn) 30%, transparent)",
  },
  ".cm-changedLine": {
    backgroundColor:
      "color-mix(in srgb, var(--good) 14%, transparent) !important",
  },
  ".cm-deletedChunk": {
    backgroundColor: "color-mix(in srgb, var(--warn) 14%, transparent)",
  },
});

// Lean 4: comments (nested), strings, keywords, numbers. Enough to read.
const LEAN_KEYWORDS = new Set(
  "theorem lemma def abbrev example structure class instance inductive where extends namespace section end open import variable universe noncomputable private protected partial unsafe mutual deriving macro syntax macro_rules elab notation infix infixl infixr prefix postfix set_option attribute local scoped by have show from fun let in if then else match with do return at calc suffices obtain intro intros exact apply refine rfl simp simp_all omega decide norm_num ring linarith nlinarith positivity aesop grind constructor cases induction rcases rintro use exists left right first repeat try all_goals any_goals sorry admit Type Prop Sort".split(
    " ",
  ),
);
const leanLanguage = CM.StreamLanguage.define({
  name: "lean",
  startState: () => ({ depth: 0 }),
  token(stream, state) {
    if (state.depth > 0) {
      while (!stream.eol()) {
        if (stream.match("/-")) state.depth++;
        else if (stream.match("-/")) {
          state.depth--;
          if (!state.depth) break;
        } else stream.next();
      }
      return "comment";
    }
    if (stream.eatSpace()) return null;
    if (stream.match("--")) {
      stream.skipToEnd();
      return "comment";
    }
    if (stream.match("/-")) {
      state.depth = 1;
      return "comment";
    }
    if (stream.match(/^"(?:[^"\\]|\\.)*"?/)) return "string";
    if (stream.match(/^\d+(?:\.\d+)?/)) return "number";
    if (stream.match(/^[A-Za-z_Ͱ-Ͽἀ-῿][\w'.!?Ͱ-Ͽ₀-ₜ]*/)) {
      const word = stream.current();
      return LEAN_KEYWORDS.has(word)
        ? "keyword"
        : /^[A-Z]/.test(word)
          ? "typeName"
          : null;
    }
    stream.next();
    return null;
  },
  languageData: {
    commentTokens: { line: "--", block: { open: "/-", close: "-/" } },
  },
});

function codeLanguage(path) {
  const id = filesModel.language(path);
  if (id === "markdown") return new CM.LanguageSupport(CM.markdownLanguage);
  if (id === "python") return CM.python();
  if (id === "json") return CM.json();
  if (id === "lean") return leanLanguage;
  if (id && CM.modes[id]) return CM.StreamLanguage.define(CM.modes[id]);
  return [];
}

function codeExtensions(path) {
  // Read-only now. A later editor drops readOnly and adds history and keys.
  return [
    CM.lineNumbers(),
    CM.highlightActiveLineGutter(),
    CM.highlightSpecialChars(),
    CM.drawSelection(),
    CM.highlightActiveLine(),
    CM.highlightSelectionMatches(),
    CM.bracketMatching(),
    CM.search({ top: true }),
    CM.keymap.of([...CM.searchKeymap, ...CM.defaultKeymap]),
    CM.syntaxHighlighting(codeHighlight),
    CM.EditorState.readOnly.of(true),
    CM.EditorView.editable.of(false),
    CM.EditorView.contentAttributes.of({
      tabindex: "0",
      "aria-label": "Source of " + path,
    }),
    codeTheme,
    codeLanguage(path),
    // Prose wraps; code keeps its lines.
    ["markdown", "stex"].includes(filesModel.language(path))
      ? CM.EditorView.lineWrapping
      : [],
  ];
}

const filesApi = (suffix) =>
  "/api/projects/" + encodeURIComponent($("projects").value) + suffix;

async function showFiles(path) {
  const body = area("files", "Files");
  body.classList.add("files-area");
  if (!snapshot) return;
  const project = $("projects").value;
  const wanted =
    path ??
    window.filesUI.pending ??
    (filesState.project === project ? window.filesUI.path : null);
  window.filesUI.pending = null;
  const layout = element("div", null, "fa-layout");
  const side = element("aside", null, "fa-tree");
  const doc = element("section", null, "fa-doc");
  const info = element("aside", null, "fa-info");
  layout.append(side, doc, info);
  body.append(layout);
  const status = element("p", "Reading the project's files…", "meta");
  status.setAttribute("role", "status");
  side.append(status);
  try {
    filesState.listing = await get(filesApi("/files"));
    filesState.project = project;
  } catch (e) {
    status.textContent = "The files cannot be read: " + e.message;
    return;
  }
  if (!body.isConnected) return;
  drawTree(side);
  if (wanted === CHECKS) return showChecks();
  const start =
    (wanted &&
      filesState.listing.files.some((f) => f.path === wanted) &&
      wanted) ||
    (snapshot.problem &&
    filesState.listing.files.some((f) => f.path === "PROBLEM.md")
      ? "PROBLEM.md"
      : null) ||
    filesState.listing.files.find((f) => f.path === "README.md")?.path;
  if (start) openFile(start);
  else {
    window.filesUI.path = null;
    doc.append(element("p", "Choose a file on the left.", "meta fa-empty"));
    writeRoute();
  }
}

// The Checks view lives in Files: its address takes the place of a path.
const CHECKS = ":checks";
function openChecks(statement) {
  filesState.checks = { statement: statement || "" };
  window.filesUI.pending = CHECKS;
  showFiles();
}

function showChecks() {
  const doc = document.querySelector(".fa-doc"),
    info = document.querySelector(".fa-info");
  if (!doc) return;
  filesState.view?.destroy();
  filesState.view = null;
  window.filesUI.path = CHECKS;
  for (const r of document.querySelectorAll(".fa-file"))
    r.removeAttribute("aria-current");
  writeRoute();
  const by = (filesState.checks ??= { statement: "" });
  const all = filesModel.checks([...nodes.values()]);
  doc.replaceChildren();
  const bar = element("div", null, "fa-bar fa-check-bar");
  const choose = (label, key, values, names = {}) => {
    const select = element("select");
    select.setAttribute("aria-label", label);
    select.add(new Option(label, ""));
    for (const v of values) select.add(new Option(names[v] ?? v, v));
    select.value = by[key] || "";
    select.onchange = () => {
      by[key] = select.value;
      draw();
    };
    return select;
  };
  const unique = (key) => [...new Set(all.map((c) => c[key]))].sort();
  const search = element("input");
  search.type = "search";
  search.placeholder = "Find a check";
  search.setAttribute("aria-label", "Find a check");
  search.value = by.query || "";
  search.oninput = () => {
    by.query = search.value;
    draw();
  };
  bar.append(
    element("strong", "Checks"),
    choose("All kinds", "kind", unique("kind")),
    choose("All verdicts", "verdict", unique("verdict")),
    choose("Any seal", "seal", ["current", "old"], {
      current: "Seal matches",
      old: "Old seal",
    }),
    choose(
      "All statements",
      "statement",
      unique("statement"),
      Object.fromEntries(all.map((c) => [c.statement, c.title])),
    ),
    search,
  );
  const count = element("p", null, "fa-note");
  const list = element("div", null, "fa-body fa-checks");
  list.setAttribute("role", "list");
  doc.append(bar, count, list);
  const listed = new Set(filesState.listing.files.map((f) => f.path));
  function draw() {
    const shown = filesModel.filterChecks(all, by);
    count.textContent =
      shown.length +
      " of " +
      all.length +
      " checks, as MathHarness recorded them. Newest first.";
    list.replaceChildren();
    for (const c of shown) {
      const row = button(
        "",
        () => (listed.has(c.file) ? openFile(c.file) : null),
        "fa-check",
      );
      row.setAttribute("role", "listitem");
      row.disabled = !listed.has(c.file);
      row.title = c.file || "No file recorded";
      row.append(
        element("span", c.verdict, "fa-verdict " + c.verdict),
        element("span", c.kind, "fa-kind"),
        element("span", c.title, "fa-name"),
        element("span", c.by, "fa-sub"),
        element("span", String(c.at).slice(0, 10), "fa-sub"),
        element(
          "span",
          c.current ? "Seal matches" : "Old seal",
          "fa-seal " + (c.current ? "current" : "old"),
        ),
      );
      list.append(row);
    }
    if (!shown.length)
      list.append(
        element(
          "p",
          all.length ? "No check matches." : "MathHarness has no checks yet.",
          "meta fa-empty",
        ),
      );
  }
  draw();
  info.replaceChildren(
    element("h2", "Checks"),
    element(
      "p",
      "MathHarness writes these records: Lean checks, reviews and computations. Math Factory shows them and never writes them.",
      "fa-hint",
    ),
    element(
      "p",
      "Seal matches: the check was made on the statement as it is now. An old seal means the statement or what it uses changed since.",
      "fa-hint",
    ),
    element("p", "Choose a check to read its record.", "fa-hint"),
  );
}

const filesOpen = new Set();
function drawTree(side) {
  const listing = filesState.listing;
  side.replaceChildren();
  const head = element("div", null, "fa-tree-head");
  const filter = element("input");
  filter.type = "search";
  filter.placeholder = "Find a file";
  filter.setAttribute("aria-label", "Find a file by name");
  const checks = button(
    "All checks · " + filesModel.checks([...nodes.values()]).length,
    () => {
      filesState.checks = { statement: "" };
      showChecks();
    },
    "fa-link fa-all-checks",
  );
  head.append(filter, checks);
  const list = element("div", null, "fa-list");
  list.setAttribute("role", "tree");
  list.setAttribute("aria-label", "Files of the project");
  side.append(head, list);
  const counts = listing.files.filter((f) => f.state);
  const foot = element(
    "p",
    listing.files.length +
      " files" +
      (listing.git
        ? " in Git · " +
          counts.filter((f) => f.state === "M").length +
          " changed · " +
          counts.filter((f) => f.state === "U").length +
          " new"
        : " · not a Git repository") +
      (listing.truncated ? " · list cut short" : ""),
    "fa-count",
  );
  side.append(foot);
  const draw = () => {
    list.replaceChildren();
    const q = filter.value.trim();
    if (q) {
      const found = filesModel.search(q, listing.files);
      for (const f of found) list.append(fileRow(f, 0, true));
      if (!found.length) list.append(element("p", "No file matches.", "meta"));
      return;
    }
    const walk = (folder, depth) => {
      for (const sub of folder.folders) {
        const open = filesOpen.has(sub.path);
        const row = button(
          "",
          () => {
            open ? filesOpen.delete(sub.path) : filesOpen.add(sub.path);
            draw();
          },
          "fa-row fa-folder",
        );
        row.style.paddingLeft = 8 + depth * 14 + "px";
        row.setAttribute("aria-expanded", String(open));
        row.append(
          element("span", open ? "▾" : "▸", "fa-twisty"),
          element("span", sub.name, "fa-name"),
        );
        if (filesModel.changed(sub))
          row.append(element("span", "●", "fa-badge M"));
        list.append(row);
        if (open) walk(sub, depth + 1);
      }
      for (const f of folder.files) list.append(fileRow(f, depth, false));
    };
    walk(filesModel.tree(listing.files), 0);
  };
  filter.oninput = draw;
  filter.onkeydown = (e) => {
    if (e.key === "Enter") list.querySelector(".fa-file")?.click();
    if (e.key === "Escape") {
      filter.value = "";
      draw();
    }
  };
  // Folders of the open file stay open.
  const path = window.filesUI.path;
  if (path)
    path
      .split("/")
      .slice(0, -1)
      .forEach((_, i, a) => filesOpen.add(a.slice(0, i + 1).join("/")));
  filesState.drawTree = draw;
  draw();
}

function fileRow(f, depth, full) {
  const row = button("", () => openFile(f.path), "fa-row fa-file");
  row.style.paddingLeft = 8 + depth * 14 + 14 + "px";
  row.title = f.path;
  row.dataset.path = f.path;
  if (f.path === window.filesUI.path) row.setAttribute("aria-current", "true");
  row.append(
    element(
      "span",
      full ? f.path : (f.name ?? f.path.split("/").pop()),
      "fa-name",
    ),
  );
  if (f.state) {
    const badge = element("span", f.state, "fa-badge " + f.state);
    badge.title =
      f.state === "M" ? "Changed since the last commit" : "New, not in Git yet";
    row.append(badge);
  }
  return row;
}

async function openFile(path, line) {
  const doc = document.querySelector(".fa-doc"),
    info = document.querySelector(".fa-info");
  if (!doc) return;
  window.filesUI.path = path;
  for (const r of document.querySelectorAll(".fa-file"))
    r.toggleAttribute("aria-current", r.dataset.path === path);
  path
    .split("/")
    .slice(0, -1)
    .forEach((_, i, a) => filesOpen.add(a.slice(0, i + 1).join("/")));
  if (!document.querySelector('.fa-file[data-path="' + CSS.escape(path) + '"]'))
    filesState.drawTree?.();
  document
    .querySelector('.fa-file[data-path="' + CSS.escape(path) + '"]')
    ?.scrollIntoView({ block: "nearest" });
  writeRoute();
  doc.replaceChildren(element("p", "Reading " + path + "…", "meta fa-empty"));
  let file;
  try {
    file = await get(filesApi("/file?path=" + encodeURIComponent(path)));
  } catch (e) {
    doc.replaceChildren(
      element("p", "This file cannot be read: " + e.message, "meta fa-empty"),
    );
    return;
  }
  if (window.filesUI.path !== path || !doc.isConnected) return;
  filesState.file = file;
  filesState.mode = line
    ? "source"
    : filesModel.readable(path)
      ? "read"
      : "source";
  drawDoc(doc, line);
  drawInfo(info);
}

function drawDoc(doc, line) {
  const file = filesState.file;
  filesState.view?.destroy();
  filesState.view = null;
  doc.replaceChildren();
  const bar = element("div", null, "fa-bar");
  const parts = file.path.split("/");
  const crumbs = element("span", null, "fa-crumbs");
  crumbs.append(
    parts
      .slice(0, -1)
      .map((p) => p + " / ")
      .join(""),
    element("b", parts.at(-1)),
  );
  crumbs.title = file.path;
  bar.append(crumbs);
  const modes = element("div", null, "fa-modes");
  modes.setAttribute("role", "group");
  modes.setAttribute("aria-label", "View");
  const list = [];
  if (file.text !== null && filesModel.readable(file.path))
    list.push(["read", "Read"]);
  if (file.text !== null) list.push(["source", "Source"]);
  if (
    file.text !== null &&
    (file.state === "U" || (file.state === "M" && file.head !== null))
  )
    list.push(["changes", "Changes"]);
  for (const [mode, label] of list) {
    const b = button(label, () => {
      filesState.mode = mode;
      drawDoc(doc);
    });
    b.setAttribute("aria-pressed", String(filesState.mode === mode));
    modes.append(b);
  }
  if (list.length > 1) bar.append(modes);
  doc.append(bar);
  const body = element("div", null, "fa-body");
  doc.append(body);
  if (file.text === null) {
    body.append(
      element(
        "p",
        file.reason + ": not shown here. " + kindLine(file),
        "meta fa-empty",
      ),
    );
    return;
  }
  if (filesState.mode === "changes") {
    const note = element(
      "p",
      file.state === "U"
        ? "A new file, not in Git yet."
        : "Against the last commit. Removed lines are shown above the lines that replace them.",
      "fa-note",
    );
    doc.insertBefore(note, body);
    filesState.view = new CM.EditorView({
      parent: body,
      doc: file.text,
      extensions: [
        ...codeExtensions(file.path),
        CM.unifiedMergeView({
          original: file.state === "U" ? "" : file.head,
          mergeControls: false,
          gutter: true,
          highlightChanges: true,
        }),
      ],
    });
    return;
  }
  if (filesState.mode === "read") return readFile(body, file.text);
  filesState.view = new CM.EditorView({
    parent: body,
    doc: file.text,
    extensions: codeExtensions(file.path),
  });
  if (line) {
    const at = filesState.view.state.doc.line(
      Math.min(line, filesState.view.state.doc.lines),
    );
    filesState.view.dispatch({
      selection: { anchor: at.from },
      effects: CM.EditorView.scrollIntoView(at.from, { y: "center" }),
    });
  }
}

const kindLine = (file) =>
  filesModel.kind(file.path) + " · " + Math.ceil(file.size / 1024) + " KB";

function readFile(body, text) {
  const [meta, rest] = filesModel.frontMatter(text);
  const page = element("div", null, "prose fa-read");
  const keys = Object.keys(meta);
  if (keys.length) {
    const front = element("dl", null, "fa-front");
    for (const k of keys)
      front.append(element("dt", k), element("dd", meta[k]));
    page.append(front);
  }
  const content = element("div");
  content.innerHTML = markdown.render(rest);
  for (const a of content.querySelectorAll("a")) {
    a.target = "_blank";
    a.rel = "noopener noreferrer";
  }
  // A statement reference opens that statement's file, when there is one.
  for (const ref of content.querySelectorAll(".statement-ref")) {
    const id = ref.textContent;
    const target = nodes.get(id)?.file;
    if (!target) continue;
    const a = element("a", id);
    a.href = "#";
    a.title = target;
    a.onclick = (e) => {
      e.preventDefault();
      openFile(target);
    };
    ref.replaceWith(a);
  }
  for (const f of content.querySelectorAll(".formula")) {
    const source = f.textContent;
    try {
      katex.render(source, f, {
        displayMode: f.classList.contains("display"),
        trust: false,
        throwOnError: false,
        maxExpand: 500,
        maxSize: 10,
      });
    } catch {
      f.textContent = source;
    }
  }
  page.append(content);
  body.append(page);
}

function drawInfo(info) {
  const file = filesState.file;
  info.replaceChildren();
  const section = (title) => {
    info.append(element("h2", title));
  };
  section("File");
  const facts = element("dl", null, "fa-facts");
  const fact = (k, v, cls) =>
    facts.append(element("dt", k), element("dd", v, cls));
  fact("Type", filesModel.kind(file.path));
  fact(
    "Size",
    file.size < 1024
      ? file.size + " bytes"
      : Math.ceil(file.size / 1024) + " KB",
  );
  if (file.text !== null) fact("Lines", String(file.text.split("\n").length));
  if (filesState.listing.git)
    fact(
      "Git",
      file.state === "M"
        ? "Changed since the last commit"
        : file.state === "U"
          ? "New, not in Git yet"
          : "As committed",
      "fa-git " + file.state,
    );
  info.append(facts);

  const list = [...nodes.values()];
  const statement = filesModel.statementOf(list, file.path);
  if (statement) {
    section("Statement");
    const card = element("div", null, "fa-card");
    card.append(
      element("strong", statement.title || statement.id),
      element(
        "span",
        (statement.kind || "statement") + " · " + statement.id,
        "fa-sub",
      ),
    );
    const state = element(
      "span",
      statement.status_text || statement.status,
      "fa-status",
    );
    state.title = "From MathHarness";
    card.append(state);
    const actions = element("div", null, "fa-actions");
    actions.append(
      button("Read in full", () => readNode(statement.id)),
      button("Its checks", () => {
        filesState.checks = { statement: statement.id };
        showChecks();
      }),
      button("Show in Graph", () => {
        window.graphUI.pending = statement.id;
        $("graph").click();
      }),
    );
    card.append(actions);
    info.append(card);
  }
  if (filesModel.language(file.path) === "lean" && file.text !== null) {
    const found = filesModel.declarations(file.text);
    if (found.length) {
      section("Declarations");
      const decls = element("div", null, "fa-decls");
      for (const d of found) {
        decls.append(
          button(
            d.name,
            () => {
              filesState.mode = "source";
              drawDoc(document.querySelector(".fa-doc"), d.line);
            },
            "fa-link",
          ),
        );
        for (const s of filesModel.statementsFor(list, d.name))
          if (s.file)
            decls.append(
              button(
                "↳ statement " + s.id,
                () => openFile(s.file),
                "fa-link fa-back",
              ),
            );
      }
      info.append(decls);
    }
  }

  section("Actions");
  const actions = element("div", null, "fa-actions fa-column");
  const absolute = filesState.listing.root + "/" + file.path;
  const desktop = window.mathfactoryDesktop;
  if (desktop?.openInEditor)
    actions.append(
      button("Open in editor", () =>
        desktop.openInEditor($("projects").value, file.path),
      ),
    );
  const copy = button("Copy path", async () => {
    try {
      await navigator.clipboard.writeText(absolute);
      copy.textContent = "Path copied";
    } catch {
      copy.textContent = absolute;
    }
  });
  actions.append(copy);
  info.append(actions);
  info.append(
    element(
      "p",
      "Read-only. Edit files in your editor; this view follows when you open the file again.",
      "fa-hint",
    ),
  );
}
