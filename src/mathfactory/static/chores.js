"use strict";
// What a terminal was needed for (ADR 0024): a new project, earlier work
// brought into one, and a commit. Each is a dialog: the form, then what will
// happen, then a click that does it. The server checks everything again and
// changes nothing when it refuses. Offered only where the Workbench's actions
// are, behind the private link of `mathfactory open`.
window.choresUI = (() => {
  const project = () => $("projects").value;
  const base = (id = project()) => "/api/projects/" + encodeURIComponent(id);
  const line = (text, cls = "bench-hint") => element("p", text, cls);

  function field(label, control) {
    const box = element("label", null, "action-field");
    box.append(element("span", label), control);
    return box;
  }
  function text(value = "", rows = 0) {
    const control = element(rows ? "textarea" : "input");
    if (rows) control.rows = rows;
    else control.type = "text";
    control.value = value;
    control.autocomplete = "off";
    return control;
  }
  function buttons(...all) {
    const row = element("div", null, "action-buttons");
    row.append(...all);
    return row;
  }
  function problem() {
    const said = element("p", null, "action-error");
    said.setAttribute("role", "alert");
    return said;
  }
  // One click, one request: the button waits, and a refusal is shown.
  function doing(label, said, call) {
    const go = button(
      label,
      async () => {
        go.disabled = true;
        said.textContent = "";
        try {
          await call();
        } catch (e) {
          said.textContent = e.message;
        }
        go.disabled = false;
      },
      "bench-primary",
    );
    return go;
  }
  // A path is typed. In the window, a button chooses it.
  function pathField(label, control, what) {
    const box = field(label, control);
    control.spellcheck = false;
    const choose = window.mathfactoryDesktop?.choose;
    if (!choose) return box;
    const row = element("div", null, "chore-path");
    const pick = button(
      what === "folder" ? "Choose a folder…" : "Choose a file…",
      async (e) => {
        e.preventDefault();
        const found = await choose(what);
        if (found) control.value = found;
      },
    );
    pick.type = "button";
    row.append(control, pick);
    box.append(row);
    return box;
  }
  function gitName() {
    const name = text(),
      email = text();
    const box = element("fieldset", null, "chore-name");
    box.append(
      element("legend", "Git does not know your name yet"),
      line(
        "Every commit carries a name and an address, and everyone with the repository can read them. They are kept for this project only.",
      ),
      field("Name", name),
      field("E-mail address", email),
    );
    return { box, value: () => ({ name: name.value, email: email.value }) };
  }

  // --- Commit --------------------------------------------------------------

  const SIGNS = { "+": "put-in", "-": "taken-out", "…": "gap" };
  function fileRow(file, chosen) {
    const row = element("div", null, "chore-file");
    const tick = element("input");
    tick.type = "checkbox";
    tick.checked = file.ticked;
    tick.disabled = !file.possible;
    const label = element("label");
    label.append(tick, element("span", file.title || file.path));
    const about = [file.title && file.path, file.kind, file.change, file.why];
    row.append(label, element("small", about.filter(Boolean).join(" · ")));
    if (file.lines?.length) {
      const more = element("details");
      const shown = element("pre", null, "change-lines");
      shown.tabIndex = 0;
      for (const [sign, words] of file.lines) {
        const part = element("span", sign + " " + words + "\n");
        if (SIGNS[sign]) part.className = SIGNS[sign];
        shown.append(part);
      }
      more.append(element("summary", "What changed"), shown);
      row.append(more);
    }
    chosen.push([tick, file]);
    return row;
  }

  // `then` is what follows a commit made for a purpose: a label and a call.
  async function commit(then = null, message = "") {
    const { dialog, body } = actionsUI.dialogFor("Commit");
    body.append(line("Reading what changed…"));
    const sentence = text(message);
    async function draw(refused = "") {
      const found = await get(base() + "/uncommitted");
      if (!dialog.open) return;
      body.replaceChildren();
      const said = problem();
      said.textContent = refused || found.problem;
      const close = button("Close", () => dialog.close());
      if (found.problem || !found.files.length) {
        if (!found.problem) body.append(line("Everything is committed."));
        body.append(said, buttons(close));
        return;
      }
      const chosen = [];
      const list = element("div", null, "chore-files");
      list.append(...found.files.map((file) => fileRow(file, chosen)));
      body.append(
        element(
          "p",
          "A commit keeps this state of the files in the project's history, on the branch " +
            found.branch +
            ".",
          "action-said",
        ),
        list,
      );
      if (found.more)
        body.append(
          line(found.more + " more files are not shown. Commit these first."),
        );
      let who = null;
      if (found.name)
        body.append(
          line(
            "In the name of " +
              found.name +
              ", " +
              (found.signs ? "signed with your key." : "not signed."),
          ),
        );
      else {
        who = gitName();
        body.append(who.box);
      }
      sentence.placeholder = "What is this change? As in: Prove the step lemma";
      const go = doing("Commit", said, async () => {
        const files = chosen
          .filter(([tick]) => tick.checked)
          .map(([, file]) => ({ path: file.path, seen: file.seen }));
        if (!files.length) throw Error("Tick at least one file.");
        if (!sentence.value.trim())
          throw Error("Write a sentence that says what this commit is.");
        if (who) {
          await post(base() + "/uncommitted/name", who.value());
          who = null;
        }
        let made;
        try {
          made = await post(base() + "/uncommitted/commit", {
            files,
            message: sentence.value,
            confirm: true,
          });
        } catch (e) {
          // What is shown may be old by now: it is read again.
          return draw(e.message);
        }
        finished(made.commit, files.length);
      });
      body.append(
        field("Your sentence", sentence),
        line(
          "MathHarness checks the record first. Git hooks do not run, and nothing is sent anywhere.",
        ),
        said,
        buttons(
          go,
          button("Cancel", () => dialog.close()),
        ),
      );
    }
    function finished(hash, count) {
      const head = element("p", null, "action-state done");
      head.append(
        element("strong", "Committed"),
        " · " +
          (count === 1 ? "1 file" : count + " files") +
          " as " +
          hash.slice(0, 10),
      );
      const next = then
        ? [
            button(
              then.label,
              () => {
                dialog.close();
                then.call();
              },
              "bench-primary",
            ),
          ]
        : [];
      body.replaceChildren(
        head,
        buttons(
          ...next,
          button("Close", () => dialog.close()),
        ),
      );
      if ($("library").dataset.area === "history") showHistory();
    }
    try {
      await draw();
    } catch (e) {
      body.replaceChildren(line(e.message, "action-error"));
    }
  }

  // For History: what is not committed yet, with the way to do it.
  async function uncommitted() {
    if (!(await actionsUI.check())) return null;
    let found;
    try {
      found = await get(base() + "/uncommitted");
    } catch {
      return null;
    }
    if (!found.problem && !found.files.length) return null;
    const box = element("section", null, "chore-open");
    box.setAttribute("aria-label", "Not committed yet");
    if (found.problem) {
      box.append(element("strong", "Commit"), line(found.problem));
      return box;
    }
    const count = found.files.length + found.more;
    const names = found.files.slice(0, 3).map((f) => f.title || f.path);
    box.append(
      element(
        "strong",
        "Not committed yet: " + (count === 1 ? "1 file" : count + " files"),
      ),
      line(
        names.join(", ") + (count > 3 ? " and " + (count - 3) + " more" : ""),
      ),
      button("Commit…", () => commit(), "bench-primary"),
    );
    return box;
  }

  // --- A new project -------------------------------------------------------

  // A folder name from a title: "Sums of odd numbers" → sums-of-odd-numbers.
  const slug = (title) =>
    title
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 60);

  async function newProject() {
    const { dialog, body } = actionsUI.dialogFor("New project");
    let known;
    try {
      known = await get("/api/new");
    } catch (e) {
      body.append(line(e.message, "action-error"));
      return;
    }
    const title = text(),
      folder = text(),
      parent = text(known.parent),
      question = text("", 4),
      answer = text("", 3);
    let own = false;
    folder.spellcheck = false;
    folder.oninput = () => (own = folder.value !== "");
    title.oninput = () => {
      if (!own) folder.value = slug(title.value);
    };
    const who = known.name ? null : gitName();
    const values = () => ({
      title: title.value,
      parent: parent.value,
      folder: folder.value,
      question: question.value,
      answer: answer.value,
      ...(who ? { name: who.value() } : {}),
    });
    function form() {
      const said = problem();
      body.replaceChildren(
        field("Title", title),
        field("Folder", folder),
        pathField("In", parent, "folder"),
        field("The question, in your words (you can write it later)", question),
        field("What would count as an answer", answer),
        ...(who ? [who.box] : []),
        said,
        buttons(
          doing("Continue", said, async () => {
            const asked = values();
            show(asked, await post("/api/new/preview", asked));
          }),
          button("Cancel", () => dialog.close()),
        ),
      );
      title.focus();
    }
    function show(asked, plan) {
      const said = problem();
      const command = element("p", null, "action-command");
      command.append(
        element("small", "The command "),
        element("code", plan.command),
      );
      body.replaceChildren(
        element("p", "Make the project “" + plan.title + "”.", "action-said"),
        command,
        line(
          "Writes: a new folder with MathHarness's files" +
            (plan.problem ? ", your question in PROBLEM.md" : "") +
            " and a first commit “Start” in the name of " +
            plan.name +
            (plan.signs ? ", signed with your key." : "."),
          "action-writes",
        ),
        ...(plan.problem
          ? [
              line(
                "The question can still be changed. It is fixed when you accept it.",
              ),
            ]
          : []),
        said,
        buttons(
          doing("Make the project", said, async () => {
            const made = await post("/api/new", { ...asked, confirm: true });
            dialog.close();
            await showProject(made.id);
          }),
          button("Back", form),
          button("Cancel", () => dialog.close()),
        ),
      );
    }
    form();
  }

  // --- Earlier work --------------------------------------------------------

  const order = (file) =>
    "Read " +
    file +
    ". Write its definitions and results as statements in blueprint/, each with its proof as far as the text gives one, and with what it uses. Keep the wording and the notation. Do not add results of your own. At the end, say what you left out and where a proof is incomplete.";

  function bring() {
    const { dialog, body } = actionsUI.dialogFor("Bring in earlier work");
    const path = text();
    path.placeholder = "~/papers/odd-numbers.tex";
    function form() {
      const said = problem();
      body.replaceChildren(
        element(
          "p",
          "A paper, a blueprint or notes. The file is copied and never changed.",
          "action-said",
        ),
        pathField("File", path, "file"),
        said,
        buttons(
          doing("Continue", said, async () => {
            show(await post(base() + "/bring/preview", { path: path.value }));
          }),
          button("Cancel", () => dialog.close()),
        ),
      );
      path.focus();
    }
    function show(plan) {
      const said = problem();
      const parts = [];
      if (plan.reads) {
        const command = element("p", null, "action-command");
        command.append(
          element("small", "The command "),
          element("code", plan.command),
        );
        parts.push(
          line(
            "MathHarness can read statements from this text.",
            "action-said",
          ),
          element("pre", plan.said, "action-output"),
          command,
        );
      } else {
        parts.push(
          line(
            "It comes in as a source. The Partner can turn it into statements afterwards, which you keep or discard.",
            "action-said",
          ),
        );
        if (plan.said) {
          const why = element("details", null, "action-more");
          why.append(
            element("summary", "Why MathHarness does not read it by itself"),
            element("pre", plan.said, "action-output"),
          );
          parts.push(why);
        }
      }
      body.replaceChildren(
        ...parts,
        line(
          "Writes: " +
            [
              plan.there ? "" : "a copy as " + plan.copy,
              plan.reads ? "new statement files in blueprint/" : "",
            ]
              .filter(Boolean)
              .join(" and ")
              .replace(/^$/, "nothing, the file is in the project already") +
            ". No file is replaced.",
          "action-writes",
        ),
        said,
        buttons(
          doing("Bring it in", said, async () => {
            const done = await post(base() + "/bring", {
              path: plan.path,
              seen: plan.seen,
              confirm: true,
            });
            await reread();
            if (dialog.open) finished(done);
          }),
          button("Back", form),
          button("Cancel", () => dialog.close()),
        ),
      );
    }
    function finished(done) {
      const said = problem();
      const head = element("p", null, "action-state done");
      head.append(element("strong", "Brought in"), " · " + done.copy);
      const close = button("Close", () => dialog.close());
      if (done.reads) {
        const goals = snapshot?.goals ?? [];
        const stated = goals.some((id) => nodes.has(id));
        body.replaceChildren(
          head,
          element("pre", done.said, "action-output"),
          line("A proof that came in is only claimed: nobody checked it here."),
        );
        if (!stated && nodes.size) body.append(...goal(said, close));
        else body.append(buttons(close));
        return;
      }
      const ask = window.partnerUI?.order;
      body.replaceChildren(
        head,
        ...(ask
          ? [
              line(
                "The Partner reads what is committed. Commit the file, then give it the order: you can change it before you send it.",
              ),
              buttons(
                button(
                  "Commit…",
                  () => {
                    dialog.close();
                    commit(
                      {
                        label: "Write the order for the Partner",
                        call: () => ask(order(done.copy)),
                      },
                      "Add " + done.copy,
                    );
                  },
                  "bench-primary",
                ),
                close,
              ),
            ]
          : [
              line(
                "Write its statements with New statement, or switch the Partner on to have them written for you.",
              ),
              buttons(close),
            ]),
      );
    }
    // Which statement answers the problem: only the person can say.
    function goal(said, close) {
      const select = element("select");
      select.append(new Option("Choose a statement", ""));
      for (const n of nodes.values())
        if (n.kind !== "definition")
          select.append(new Option((n.title || n.id) + " · " + n.id, n.id));
      return [
        field("Which statement answers the problem? It is the goal.", select),
        said,
        buttons(
          doing("Make it the goal", said, async () => {
            if (!select.value) throw Error("Choose a statement.");
            await post(base() + "/goal", {
              statement: select.value,
              confirm: true,
            });
            // Reading again redraws the page: until then the dialog stays.
            await reread();
            dialog.close();
          }),
          button("Later", () => dialog.close()),
        ),
      ];
    }
    form();
  }

  return { commit, uncommitted, newProject, bring };
})();
