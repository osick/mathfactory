"use strict";
// Settings, the installation check, and Help with About (ADR 0019).
// Settings exist only in `mathfactory open`, where there is a data
// folder; Help everywhere.

// What each area is, in a sentence or two. Shown as "What is this?" under an
// area's title, and together in Help.
const HELP = {
  workbench:
    "Where the work stands, from the problem to publication: seven stages, each with its state, its items and at most one Next here. Choose an item to see where it stands, what it uses, its checks, your notes, and what to do with it. MathHarness decides every status; How is this decided? names the rule and its source.",
  graph:
    "The research graph: every statement with what it uses, and from it what is established for the goal and on which evidence. The route is what the goal depends on. A stage of the Workbench filters it.",
  files:
    "The project's own files, read-only: the blueprint, Lean, code, notes. Checks lists every check MathHarness recorded. In the window, Open in editor opens a file in your editor.",
  history:
    "What happened in the project and when: commits, checks, journal entries and your notes, newest first. What is not committed yet stands at the top, with the way to commit it.",
  dashboard:
    "The projects open now and those opened before, each with its seven stages as dots. Make a new one, or open another by its folder.",
  settings:
    "The model with which the Partner answers and works, your sign-ins, the editor, the appearance, and whether everything Math Factory needs is installed.",
  help: "The seven stages, the places in the menu, the keyboard shortcuts, and which versions run.",
  // Pages reached from the Workbench, not from the menu (ADR 0020, W4).
  workspace:
    "A statement in full: the mathematics, the proof, the evidence MathHarness recorded and the journal. The status beside each statement is MathHarness's, never Math Factory's.",
  work: "Your notes and decisions on the project's statements, with what MathHarness suggests. Each also appears beside its statement in the Workbench.",
  next: "What MathHarness suggests doing next: statements without a check, checks that are stale, open goals.",
};
// The places in the menu, in its order, for Help.
const AREA_NAMES = {
  workbench: "Workbench",
  graph: "Graph",
  files: "Files",
  history: "History",
  dashboard: "Projects",
  settings: "Settings",
};
// The seven stages in a sentence each (ADR 0020), for Help.
const STAGE_HELP = [
  ["Problem", "The question and what counts as an answer, in PROBLEM.md."],
  [
    "Goal",
    "The statement to reach, named in mh.toml, and the plan: the statements it uses.",
  ],
  [
    "Experiment",
    "Computations, open questions in the journal, computer runs and conversations with the Partner: evidence and ideas, never a proof.",
  ],
  ["Results", "Each statement, whether it is proved, and on what it rests."],
  [
    "Certificates",
    "Which statements a Lean proof checked, and whether each Lean definition was compared with the words.",
  ],
  [
    "Reviews",
    "Reviews by people, with their source. A check by a program or a model is not a review.",
  ],
  [
    "Publication",
    "A deposit or a venue's decision. Math Factory never submits anything by itself.",
  ],
];

function whatIsThis(id) {
  if (!HELP[id]) return null;
  const box = element("details", null, "what");
  box.append(element("summary", "What is this?"), element("p", HELP[id]));
  return box;
}

const EDITOR_NAMES = {
  auto: "VS Code if installed, else show the file in its folder",
  code: "VS Code",
  codium: "VSCodium",
  zed: "Zed",
  subl: "Sublime Text",
  folder: "Show the file in its folder",
};

// Text with `commands` shown as code.
function withCode(text, cls) {
  const p = element("p", null, cls);
  text.split("`").forEach((piece, i) => {
    if (piece) p.append(i % 2 ? element("code", piece) : piece);
  });
  return p;
}

function section(body, title, text) {
  const part = element("section", null, "settings-part");
  part.append(element("h2", title));
  if (text) part.append(withCode(text, "meta"));
  body.append(part);
  return part;
}

function field(labelText, input) {
  const label = element("label", null, "settings-field");
  label.append(element("span", labelText), input);
  return label;
}

// The models pi offers, as a choice. None is chosen beforehand, and none is
// put first: the order is pi's. Also used where a review asks for its model.
const piModels = {
  key: (m) => JSON.stringify([m.provider, m.id]),
  fill(select, models, saved) {
    const now = select.value || (saved ? this.key(saved) : "");
    const all =
      saved && !models.some((m) => this.key(m) === this.key(saved))
        ? [saved, ...models]
        : models;
    select.replaceChildren(new Option("Choose a model", ""));
    const groups = new Map();
    for (const m of all) {
      if (!groups.has(m.provider)) {
        const group = element("optgroup");
        group.label = m.provider;
        groups.set(m.provider, group);
        select.append(group);
      }
      groups
        .get(m.provider)
        .append(
          new Option(
            `${m.provider}/${m.id}` + (m.name === m.id ? "" : " · " + m.name),
            this.key(m),
          ),
        );
    }
    select.value = now;
    if (select.selectedIndex < 0) select.value = "";
  },
  read(select) {
    const [provider, model] = select.value ? JSON.parse(select.value) : [];
    return { provider: provider ?? null, model: model ?? null };
  },
};

// pi's own sign-in, as a form. What is entered goes to pi, which keeps it in
// its own file; the page forgets it at once.
function signIn(done) {
  const box = element("div");
  const said = element("div", null, "settings-signin");
  said.setAttribute("role", "status");
  const start = element("div");
  box.append(start, said);
  const at = "/api/settings/pi/signin";
  const words = { oauth: "With an account", api_key: "With an API key" };

  async function choose() {
    start.replaceChildren(element("p", "Asking pi…", "settings-result"));
    let providers;
    try {
      ({ providers } = await get("/api/settings/pi/providers"));
    } catch (e) {
      start.replaceChildren(element("p", e.message, "settings-result"));
      return;
    }
    const list = element("select");
    list.append(new Option("Choose a provider", ""));
    for (const p of providers)
      list.append(
        new Option(p.name === p.id ? p.id : `${p.name} (${p.id})`, p.id),
      );
    const ways = element("div", null, "settings-actions");
    list.onchange = () => {
      const p = providers.find((p) => p.id === list.value);
      ways.replaceChildren(
        ...(p?.ways ?? []).map((kind) =>
          button(words[kind], () => begin(p.id, kind)),
        ),
      );
    };
    start.replaceChildren(field("Provider", list), ways);
  }
  async function begin(provider, kind) {
    try {
      show(await post(at, { provider, kind }));
      follow();
    } catch (e) {
      said.replaceChildren(element("p", e.message, "settings-result"));
    }
  }
  let shownNow = "";
  function show(view) {
    const next = JSON.stringify(view);
    if (next === shownNow) return;
    shownNow = next;
    start.hidden = view.state === "running";
    said.replaceChildren();
    if (view.state === "none") return;
    const ends = {
      done: `Signed in to ${view.provider}. pi keeps the sign-in; Math Factory does not.`,
      failed: "Not signed in: " + view.reason,
      cancelled: "Cancelled. Nothing was saved.",
    };
    if (ends[view.state])
      return said.append(element("p", ends[view.state], "settings-result"));
    said.append(element("strong", "Signing in to " + view.provider));
    for (const event of view.said) {
      const line = element("p");
      if (event.text) line.append(event.text + " ");
      if (event.url) {
        const link = element("a", "Open the page of the provider");
        link.href = event.url;
        link.target = "_blank";
        link.rel = "noreferrer";
        line.append(link);
      }
      if (event.code)
        line.append(" Enter there: ", element("code", event.code));
      said.append(line);
    }
    if (view.question) ask(view.question);
    const stop = element("div", null, "settings-actions");
    stop.append(button("Cancel", () => post(at + "/cancel", {}).then(show)));
    said.append(stop);
  }
  function ask(question) {
    const send = async (value) => {
      try {
        show(await post(at + "/answer", { question: question.id, value }));
      } catch (e) {
        said.append(element("p", e.message, "settings-result"));
      }
    };
    if (question.type === "select") {
      said.append(element("p", question.message));
      const options = element("div", null, "settings-actions");
      for (const o of question.options)
        options.append(button(o, () => send(o)));
      said.append(options);
      return;
    }
    const form = element("form");
    const input = element("input");
    input.type = question.type === "secret" ? "password" : "text";
    input.placeholder = question.placeholder;
    input.autocomplete = "off";
    input.spellcheck = false;
    form.append(field(question.message, input), element("button", "Continue"));
    form.onsubmit = (event) => {
      event.preventDefault();
      const value = input.value;
      input.value = "";
      send(value);
    };
    said.append(form);
    input.focus();
  }
  async function follow() {
    while (box.isConnected) {
      let view;
      try {
        view = await get(at);
      } catch (e) {
        said.replaceChildren(element("p", e.message, "settings-result"));
        return;
      }
      show(view);
      if (view.state !== "running") {
        if (view.state === "done") done();
        return;
      }
      await new Promise((wait) => setTimeout(wait, 500));
    }
  }
  const first = element("div", null, "settings-actions");
  first.append(button("Sign in to a provider", choose));
  start.append(first);
  start.append(
    element(
      "p",
      "pi signs in and keeps your sign-ins, the same ones that pi in a terminal uses. Math Factory stores no key.",
      "settings-hint",
    ),
  );
  // A sign-in that was left running is shown again.
  get(at).then(
    (view) => {
      if (view.state !== "running") return;
      show(view);
      follow();
    },
    () => {},
  );
  return box;
}

// The server has no such address: it is the read-only one.
const noRoute = (e) => e.status === 404;

async function showSettings() {
  const body = area("settings", "Settings");
  let shown;
  try {
    shown = await get("/api/settings");
  } catch (e) {
    // The read-only server (`mathfactory dev`) keeps no settings.
    body.append(
      noRoute(e)
        ? withCode(
            "This server has no settings. Start Math Factory with `mathfactory open` to choose a model, an editor and the appearance.",
            "settings-note",
          )
        : element("p", e.message, "recent-error"),
    );
    return;
  }
  if ($("library").dataset.area !== "settings") return;
  const chosen = shown.settings;
  const status = element("p", "", "settings-status");
  status.setAttribute("role", "status");

  // --- The model ----------------------------------------------------------
  const agent = section(
    body,
    "The Partner and its model",
    "The Partner is pi, an agent program for any model. It answers your questions, works in a copy of your project and reviews. What you ask and what it reads goes to the provider of the model and may cost money. See or change, under a question, shows the exact text before you send it.",
  );
  if (!window.partnerUI)
    agent.append(
      withCode(
        "The Partner is off in this start. Turn it on with File → Research Partner in the window, or start with `mathfactory open --partner`.",
        "settings-note",
      ),
    );
  const pi = chosen.pi;
  if (!shown.pi.found && !pi.command)
    agent.append(
      withCode(
        "pi was not found. The package of the window brings it along. Without that package, install Node.js 22.19 or later and run `npm install -g @earendil-works/pi-coding-agent@1.11.0`.",
        "settings-note",
      ),
    );

  const signing = element("fieldset", null, "settings-provider");
  signing.append(element("legend", "Sign-ins"));
  signing.append(signIn(() => offered()));
  agent.append(signing);

  // No model is chosen beforehand, and none is put first.
  const model = element("select");
  const saved =
    pi.provider && pi.model
      ? { provider: pi.provider, id: pi.model, name: pi.model }
      : null;
  piModels.fill(model, saved ? [saved] : [], saved);
  const result = element("p", "", "settings-result");
  result.setAttribute("role", "status");
  const claude = element("input");
  claude.type = "checkbox";
  claude.checked = pi.claude;
  const command = element("input");
  command.value = pi.command || "";
  command.placeholder =
    (shown.pi.window ? "the one in the window" : shown.pi.found) ||
    "pi was not found";
  command.spellcheck = false;
  const minutes = element("input");
  Object.assign(minutes, {
    type: "number",
    min: 1,
    max: 60,
    value: pi.minutes,
  });

  async function offered() {
    result.textContent = "Asking pi…";
    try {
      const { models } = await post(
        "/api/settings/pi/models?claude=" + claude.checked,
        {},
      );
      piModels.fill(model, models, saved);
      result.textContent = models.length
        ? `pi offers ${models.length} ${models.length === 1 ? "model" : "models"} with your sign-ins. No model was asked anything.`
        : "pi offers no model yet. Sign in to a provider first.";
    } catch (e) {
      result.textContent = e.message;
    }
  }
  const say = (waiting, ask) => async () => {
    result.textContent = waiting;
    try {
      result.textContent = await ask();
    } catch (e) {
      result.textContent = e.message;
    }
  };
  const actions = element("div", null, "settings-actions");
  actions.append(
    button("Show the models", offered),
    button("Send a test message", () => {
      if (!saved)
        return void (result.textContent = "Choose a model and save first.");
      if (
        confirm(
          `This sends one short test message to ${saved.provider}/${saved.id}, the saved model. It may cost money. Send it?`,
        )
      )
        say("Waiting for the answer…", async () => {
          const r = await post("/api/settings/pi/test", { send: true });
          return "Answered: " + (r.reply || "(nothing)");
        })();
    }),
  );
  const choosing = element("fieldset", null, "settings-provider");
  choosing.append(
    element("legend", "Model"),
    field("The Partner uses", model),
    actions,
    result,
  );
  agent.append(choosing);

  const plan = element("fieldset", null, "settings-provider");
  const planLabel = element("label", null, "settings-check");
  planLabel.append(
    claude,
    element("span", "Offer the Claude models of my own Claude plan"),
  );
  claude.disabled = !shown.pi.bridge && !pi.claude;
  plan.append(
    element("legend", "Claude plan"),
    planLabel,
    withCode(
      (shown.pi.bridge
        ? "The extension pi-claude-bridge is installed. "
        : "For this you install Claude Code and sign in there, install Node.js and pi, and run `pi install npm:pi-claude-bridge`. ") +
        "pi then starts your Claude Code. The use counts against your plan, and a cost shown for it is calculated, not billed. Whether your use fits Anthropic's terms is yours to judge.",
      "settings-hint",
    ),
  );
  agent.append(plan);

  const rest = element("details", null, "what");
  rest.append(
    element("summary", "More"),
    field("Time for one order, in minutes", minutes),
    field(
      shown.pi.window
        ? "Another pi (empty: the one in the window)"
        : "Command (empty: found on the PATH)",
      command,
    ),
  );
  const which = element("p", "", "settings-result");
  const whichActions = element("div", null, "settings-actions");
  whichActions.append(
    button("Check", async () => {
      which.textContent = "Checking…";
      try {
        const r = await post("/api/settings/pi/check", {});
        which.textContent = `${r.version} · ${r.program}`;
      } catch (e) {
        which.textContent = e.message;
      }
    }),
  );
  rest.append(whichActions, which);
  agent.append(rest);

  // --- Editor ------------------------------------------------------------
  const editorPart = section(
    body,
    "Editor",
    "Open in editor, in the Files area of the window, opens a file here.",
  );
  const editor = element("select");
  for (const [key, label] of Object.entries(EDITOR_NAMES)) {
    const option = element(
      "option",
      label + (shown.editors[key] === false ? " (not found)" : ""),
    );
    option.value = key;
    editor.append(option);
  }
  editor.value = chosen.editor;
  editorPart.append(field("Open files with", editor));

  const save = button("Save", async () => {
    status.textContent = "Saving…";
    try {
      await post("/api/settings", {
        version: 1,
        pi: {
          command: command.value.trim() || null,
          ...piModels.read(model),
          minutes: minutes.valueAsNumber || 10,
          claude: claude.checked,
        },
        editor: editor.value,
      });
      window.partnerUI?.recheck();
      // Drawn again: the test message goes to the saved model.
      await showSettings();
      const now = document.querySelector("#library .settings-status");
      if (now) now.textContent = "Saved. The next message uses them.";
    } catch (e) {
      status.textContent = e.message;
    }
  });
  save.className = "primary";
  const saving = element("div", null, "settings-save");
  saving.append(save, status);
  body.append(saving);

  // --- Appearance and data -------------------------------------------------
  const look = section(body, "Appearance");
  const theme = $("theme").cloneNode(true);
  theme.removeAttribute("id");
  theme.value = $("theme").value;
  theme.onchange = () => {
    $("theme").value = theme.value;
    $("theme").dispatchEvent(new Event("change"));
  };
  look.append(field("Light or dark", theme));

  const data = section(
    body,
    "Data folder",
    "Your conversations, notes, decisions, the projects opened before and these settings. Keep it when you clean up. A project changes only when you run an action or keep what the Partner proposes.",
  );
  data.append(element("code", shown.data, "settings-path"));
  if (shown.data_from_environment)
    data.append(element("p", "Chosen with MF_DATA.", "settings-note"));
  else
    data.append(
      element(
        "p",
        "To keep it elsewhere, start Math Factory with MF_DATA=/another/folder.",
        "settings-note",
      ),
    );

  // --- Installation --------------------------------------------------------
  const check = section(
    body,
    "Installation",
    "What Math Factory needs, as `mathfactory doctor` reports it, for the project shown.",
  );
  const report = element("div", null, "doctor");
  const again = button("Check again", () => installation(report, true));
  check.append(again, report);
  installation(report);
}

const MARKS = { ok: "ok", missing: "missing", warning: "check", absent: "–" };
async function installation(report, fresh = false, note = "") {
  report.replaceChildren(element("p", "Checking…", "meta"));
  const project = snapshot ? $("projects").value : null;
  let found;
  try {
    found = await setupUI.doctor(fresh, project);
  } catch (e) {
    report.replaceChildren(element("p", e.message, "recent-error"));
    return;
  }
  report.replaceChildren();
  let group = null;
  let table;
  for (const c of found.checks) {
    if (c.group !== group) {
      group = c.group;
      report.append(element("h3", group));
      table = element("table", null, "doctor-checks");
      report.append(table);
    }
    const row = table.insertRow();
    row.className = "doctor-" + c.state;
    row.insertCell().append(element("span", MARKS[c.state] || c.state, "mark"));
    row.insertCell().textContent = c.name;
    const detail = row.insertCell();
    detail.append(element("span", c.detail));
    if (c.hint && c.state !== "ok") detail.append(element("small", c.hint));
  }
  // The server's own words, the same as `mathfactory doctor` prints.
  report.append(element("p", found.summary.join(" \u00b7 "), "doctor-summary"));
  // What can be done about it here, as on the first page.
  const rows = await setupUI.missing(found, (said) =>
    installation(report, true, said),
  );
  if (!report.isConnected) return;
  if (note) report.append(element("p", note, "setup-note"));
  if (rows.length)
    report.append(
      element("h3", "What you can still set up"),
      setupUI.list(rows),
    );
}

// Shortcuts that exist, by where they work.
const SHORTCUTS = [
  ["Graph", "← → ↑ ↓", "Move to the next statement in that direction"],
  ["Graph", "j  k", "Next and previous statement on the route"],
  ["Graph", "Enter", "Fold or unfold the statement"],
  ["Graph search", "Enter", "Next match"],
  ["Your notes", "/", "Search your notes"],
  ["Your notes", "j  k  or  ↓ ↑", "Next and previous item"],
  ["Files filter", "Enter", "Open the first file"],
  ["Files filter", "Esc", "Clear the filter"],
];
const WINDOW_SHORTCUTS = [
  ["Window", "Ctrl+O  (⌘O)", "Open a project folder"],
  ["Window", "Ctrl+1 2 3 4", "Workbench, Graph, Files, History"],
  ["Window", "Ctrl+,  (⌘,)", "Settings"],
  ["Window", "F1", "Help"],
];

async function showHelp() {
  const body = area("help", "Help");
  const stages = section(body, "From problem to publication");
  stages.append(
    element(
      "p",
      "A project opens in the Workbench. Its bar shows seven stages, each done, in progress or not yet. The state is read from the project's records; nothing is estimated, ranked or guessed by a model.",
    ),
  );
  const steps = element("dl", null, "help-stages");
  for (const [name, what] of STAGE_HELP)
    steps.append(element("dt", name), element("dd", what));
  stages.append(steps);
  const path = element("p");
  path.append(
    "Each statement has its own path: ",
    element(
      "strong",
      "Stated, Proved, Lean, Matches words, Reviewed, Published",
    ),
    ". A solid line in the Graph is a proof dependency; a dashed one is evidence, a source or a question, never a proof.",
  );
  stages.append(path);
  if (window.actionsUI?.available())
    stages.append(
      element(
        "p",
        "Each stage offers what MathHarness can do there: accept the problem, answer a question, record a dead end or a decision, sign or reject a statement, run the machine checks, make a review packet, write the paper skeleton. Every action shows its command and what it writes first, and runs only when you press Run. MathHarness writes the record, History shows it, and there you commit it.",
      ),
      element(
        "p",
        "Reviews and Publication also record what happened outside: a review you received, a publication, a journal's decision. Such a record is listed at once and counts once you commit it with your signature; the page shows the commands. Goal also takes in earlier work: statements from a LaTeX text, or a file kept as a source.",
      ),
    );

  const areas = section(body, "The menu");
  const list = element("dl", null, "help-areas");
  for (const [id, name] of Object.entries(AREA_NAMES)) {
    if ($(id)?.hidden) continue;
    list.append(element("dt", name), element("dd", HELP[id]));
  }
  if (window.partnerUI)
    list.append(
      element("dt", "Partner"),
      element(
        "dd",
        "A conversation beside all work: ask about the problem, a stage or a statement, or let it work: it writes in a copy, and you keep or discard the result. It never sets a state.",
      ),
    );
  areas.append(list);

  const keys = section(body, "Keyboard shortcuts");
  const table = element("table", null, "help-keys");
  const rows = window.mathfactoryDesktop
    ? [...SHORTCUTS, ...WINDOW_SHORTCUTS]
    : SHORTCUTS;
  for (const [where, key, what] of rows) {
    const row = table.insertRow();
    row.insertCell().textContent = where;
    row.insertCell().append(element("kbd", key));
    row.insertCell().textContent = what;
  }
  keys.append(table);

  const guides = section(body, "Guides");
  for (const [text, href] of [
    [
      "Your first project",
      "https://github.com/osick/mathfactory/blob/main/docs/guide/first-project.md",
    ],
    [
      "The Workbench",
      "https://github.com/osick/mathfactory/blob/main/docs/guide/first-steps.md",
    ],
    [
      "Words used in Math Factory",
      "https://github.com/osick/mathfactory/blob/main/docs/guide/glossary.md",
    ],
    [
      "Install",
      "https://github.com/osick/mathfactory/blob/main/docs/guide/install.md",
    ],
    [
      "When something does not work",
      "https://github.com/osick/mathfactory/blob/main/docs/guide/troubleshooting.md",
    ],
    ["MathHarness", "https://github.com/osick/mathharness"],
  ]) {
    const a = element("a", text);
    a.href = href;
    a.target = "_blank";
    a.rel = "noreferrer";
    const line = element("p");
    line.append(a);
    guides.append(line);
  }

  const about = section(body, "About");
  try {
    const v = await get("/api/about");
    const table = element("table", null, "help-about");
    for (const [name, value] of [
      ["Math Factory", v.mathfactory],
      ["MathHarness", v.mathharness || "not found"],
      ["Python", v.python],
      ["Platform", v.platform],
    ]) {
      const row = table.insertRow();
      row.insertCell().textContent = name;
      row.insertCell().textContent = value;
    }
    about.append(table);
  } catch (e) {
    about.append(
      noRoute(e)
        ? element("p", "Math Factory, read-only server.", "settings-note")
        : element("p", e.message, "recent-error"),
    );
  }
}

$("settings").onclick = showSettings;
$("help").onclick = showHelp;
