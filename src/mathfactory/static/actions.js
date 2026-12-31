"use strict";
// The Workbench's actions (ADR 0020, steps W5a and W5b). One dialog per action: the
// form, then the sentence and the exact MathHarness command with what it
// writes, then, on confirmation, the command runs and its output shows. The
// project is read again when it ends, so the Workbench and History show the
// new record. A review or a publication is written by Math Factory itself, as
// a shared record: the preview shows its exact text, and the result says how
// it comes to count. Offered only behind the private link of `mathfactory open`.
window.actionsUI = (() => {
  // Per project: whether actions are offered there.
  const known = new Map();
  // The last command of the open project, as the server reports it.
  let job = null;
  let timer = null;
  // The open dialog's status view, redrawn while the command runs.
  let shown = null;

  const project = () => $("projects").value;
  const base = () =>
    "/api/projects/" + encodeURIComponent(project()) + "/actions";

  const records = () =>
    "/api/projects/" + encodeURIComponent(project()) + "/records";

  async function check() {
    const p = project();
    if (!p) return false;
    if (known.has(p)) return known.get(p);
    let found = false;
    try {
      const r = await get(base());
      found = r.available === true;
      if (p === project()) {
        job = r.current ?? null;
        if (job?.state === "running") follow();
      }
    } catch {
      found = false;
    }
    known.set(p, found);
    return found;
  }

  const isKnown = () => known.has(project());
  const available = () => known.get(project()) === true;
  const running = () => job?.state === "running";

  function follow() {
    clearTimeout(timer);
    const p = project();
    timer = setTimeout(async () => {
      if (p !== project()) return;
      let r;
      try {
        r = await get(base());
      } catch {
        follow();
        return;
      }
      if (p !== project()) return;
      job = r.current;
      shown?.();
      if (job?.state === "running") follow();
      else ended();
    }, 600);
  }

  // A command ended: read the project again where it may have changed it.
  function ended() {
    if (!job || actionsModel.READS.has(job.action)) {
      window.benchUI?.actionsChanged?.();
      return;
    }
    $("refresh").click();
  }

  function dialogFor(label) {
    const dialog = element("dialog", null, "action-dialog");
    dialog.setAttribute("aria-label", label);
    const bar = element("div", null, "toolbar");
    bar.append(element("strong", label), element("span", null, "spacer"));
    const close = button("Close", () => dialog.close());
    close.className = "action-close";
    bar.append(close);
    const body = element("div", null, "action-body");
    dialog.append(bar, body);
    document.body.append(dialog);
    dialog.onclose = () => {
      shown = null;
      dialog.remove();
      window.benchUI?.actionsChanged?.();
    };
    dialog.showModal();
    return { dialog, body };
  }

  async function open(o) {
    const { dialog, body } = dialogFor(o.label);
    if (o.record && !o.preset.by) {
      // Who signs here: from the project's signers or the Git name.
      try {
        const { by } = await get(records());
        o = { ...o, preset: { ...o.preset, by } };
      } catch {
        // The form asks for it.
      }
      if (!dialog.open) return;
    }
    if (o.fields.length) form(o, body, dialog, {});
    else preview(o, body, dialog, {});
  }

  function statementChoice(f, value) {
    const select = element("select");
    if (!f.need) select.append(new Option("—", ""));
    for (const n of snapshot?.nodes ?? [])
      select.append(new Option(n.title ? n.title + " · " + n.id : n.id, n.id));
    select.value = value ?? "";
    return select;
  }

  // The answers of a field shown as radio buttons.
  const choices = (f) =>
    f.type === "verdict"
      ? actionsModel.VERDICTS
      : f.type === "choice"
        ? f.choices
        : null;

  function control(f, value) {
    if (f.type === "area") {
      const t = element("textarea");
      t.rows = 5;
      t.value = value ?? "";
      return t;
    }
    if (f.type === "statement") return statementChoice(f, value);
    if (f.type === "kind") {
      const select = element("select");
      for (const k of actionsModel.KINDS) select.append(new Option(k, k));
      select.value = value ?? actionsModel.KINDS[0];
      return select;
    }
    if (f.type === "model") {
      // The models of pi, asked when the form opens. None is preselected.
      const select = element("select");
      const [provider, id] = value ? JSON.parse(value) : [];
      const saved = value ? { provider, id, name: id } : null;
      piModels.fill(select, saved ? [saved] : [], saved);
      const waiting = new Option("Asking pi for its models…", "");
      waiting.disabled = true;
      select.append(waiting);
      post("/api/settings/pi/models", {}).then(
        ({ models }) => piModels.fill(select, models, saved),
        (e) => (waiting.textContent = e.message),
      );
      return select;
    }
    if (f.type === "select") {
      const select = element("select");
      for (const [v, words] of f.choices) select.append(new Option(words, v));
      select.value = value ?? "";
      return select;
    }
    if (choices(f)) {
      const box = element("fieldset", null, "action-verdict");
      // A record is not filled in with an answer nobody gave.
      const chosen = value ?? (f.type === "verdict" ? "pass" : "");
      for (const [v, words] of choices(f)) {
        const label = element("label");
        const radio = element("input");
        radio.type = "radio";
        radio.name = f.name;
        radio.value = v;
        radio.checked = v === chosen;
        label.append(radio, " " + words);
        box.append(label);
      }
      return box;
    }
    const input = element("input");
    input.type = "text";
    input.value = value ?? "";
    return input;
  }

  function read(f, c) {
    if (choices(f)) return c.querySelector("input:checked")?.value ?? "";
    return c.value;
  }

  function form(o, body, dialog, values) {
    body.replaceChildren();
    const all = { ...o.preset, ...values };
    const controls = [];
    // What is rarely needed stays behind a closed line.
    const more = element("details", null, "action-more");
    more.append(element("summary", "More"));
    for (const f of o.fields) {
      const c = control(f, all[f.name]);
      // Radio buttons have their own labels: a label holds no label.
      const label = element(choices(f) ? "div" : "label", null, "action-field");
      label.append(element("span", f.label), c);
      (f.more ? more : body).append(label);
      controls.push([f, c]);
    }
    if (more.children.length > 1) body.append(more);
    const error = element("p", null, "action-error");
    const actions = element("div", null, "action-buttons");
    const go = button(
      "Continue",
      () => {
        const got = { ...values };
        for (const [f, c] of controls) got[f.name] = read(f, c);
        const lacking = actionsModel.missing(o, got);
        if (lacking.length) {
          error.textContent = "Still missing: " + lacking.join(", ") + ".";
          more.open ||= o.fields.some(
            (f) => f.more && (lacking.includes(f.label) || got[f.name]),
          );
          return;
        }
        preview(o, body, dialog, got);
      },
      "bench-primary",
    );
    actions.append(
      go,
      button("Cancel", () => dialog.close()),
    );
    body.append(error, actions);
    controls[0]?.[1].focus?.();
  }

  async function preview(o, body, dialog, values) {
    body.replaceChildren(
      element(
        "p",
        o.record ? "Preparing…" : "Asking MathHarness…",
        "bench-hint",
      ),
    );
    const asked = actionsModel.request(o, values);
    let p;
    try {
      p = await post((o.record ? records() : base()) + "/preview", asked);
    } catch (e) {
      body.replaceChildren(element("p", e.message, "action-error"));
      const actions = element("div", null, "action-buttons");
      if (o.fields.length)
        actions.append(button("Back", () => form(o, body, dialog, values)));
      actions.append(button("Cancel", () => dialog.close()));
      body.append(actions);
      return;
    }
    body.replaceChildren();
    body.append(element("p", p.said, "action-said"));
    if (o.record) {
      recordPreview(o, body, dialog, values, asked, p);
      return;
    }
    const command = element("p", null, "action-command");
    command.append(
      element("small", "The command "),
      element("code", p.command),
    );
    body.append(command);
    body.append(element("p", "Writes: " + p.writes + ".", "action-writes"));
    if (p.writes !== "nothing")
      body.append(
        element(
          "p",
          "MathHarness writes the record; it appears in History. Nothing is committed yet: you do that in History.",
          "bench-hint",
        ),
      );
    if (p.long)
      body.append(
        element(
          "p",
          "It runs in the background. You can close this and stop it at any time.",
          "bench-hint",
        ),
      );
    let pay = null;
    if (p.costs) {
      const label = element("label", null, "action-pay");
      pay = element("input");
      pay.type = "checkbox";
      label.append(
        pay,
        " I understand that this starts " +
          (asked.model
            ? "pi with " + asked.provider + "/" + asked.model
            : "an agent") +
          " on this computer, with my account, and may cost money.",
      );
      body.append(label);
    }
    const error = element("p", null, "action-error");
    const actions = element("div", null, "action-buttons");
    const run = button(
      p.writes === "nothing" ? "Show" : "Run",
      async () => {
        run.disabled = true;
        try {
          job = await post(base(), {
            ...asked,
            confirm: true,
            pay: Boolean(pay?.checked),
          });
        } catch (e) {
          error.textContent = e.message;
          run.disabled = false;
          return;
        }
        status(body, dialog);
        follow();
      },
      "bench-primary",
    );
    if (pay) {
      run.disabled = true;
      pay.onchange = () => (run.disabled = !pay.checked);
    }
    actions.append(run);
    if (o.fields.length)
      actions.append(button("Back", () => form(o, body, dialog, values)));
    actions.append(button("Cancel", () => dialog.close()));
    body.append(error, actions);
  }

  // A shared record before it is written: its exact text and where it goes.
  function recordPreview(o, body, dialog, values, asked, p) {
    const r = JSON.parse(p.text);
    const list = element("div", null, "bench-rel");
    for (const [label, value] of actionsModel.summary(r)) {
      const line = element("p");
      line.append(element("small", label + " "), value);
      list.append(line);
    }
    const exact = element("details", null, "action-more");
    exact.append(
      element("summary", "The exact file"),
      element("code", p.file, "action-file"),
      element("pre", p.text, "action-output"),
    );
    body.append(
      list,
      element(
        "p",
        "Writes one new file in .mathfactory/records/, and nothing else.",
        "action-writes",
      ),
      exact,
      element(
        "p",
        "Everyone with this repository can read it once you commit and share it, and a record is never changed, only replaced by a newer one.",
        "bench-hint",
      ),
    );
    const error = element("p", null, "action-error");
    const actions = element("div", null, "action-buttons");
    const go = button(
      "Write the record",
      async () => {
        go.disabled = true;
        let done;
        try {
          done = await post(records(), {
            ...asked,
            confirm: true,
            at: p.at,
            id: p.id,
          });
        } catch (e) {
          error.textContent = e.message;
          go.disabled = false;
          return;
        }
        written(o.record, body, dialog, done);
      },
      "bench-primary",
    );
    actions.append(
      go,
      button("Back", () => form(o, body, dialog, values)),
      button("Cancel", () => dialog.close()),
    );
    body.append(error, actions);
  }

  // Written: what is left to do, by the author, so that it counts.
  function written(form, body, dialog, done) {
    body.replaceChildren();
    const head = element("p", null, "action-state done");
    head.append(element("strong", "Written"), " · " + done.said);
    body.append(head, element("p", done.counting.said));
    commands(body, dialog, done.counting.commands);
    // However the dialog closes, the Workbench is read again and opens on
    // the new record: it is listed before it counts.
    const p = project();
    const closed = dialog.onclose;
    dialog.onclose = () => {
      closed();
      if (project() !== p) return;
      const stage = form === "review" ? "reviews" : "publication";
      history.replaceState(
        null,
        "",
        routeHash("workbench", stage + "/shared:" + done.id),
      );
      $("refresh").click();
    };
  }

  // What the author runs in their own terminal; nothing here runs it.
  function commands(body, dialog, list) {
    const text = list.join("\n");
    body.append(
      element("p", "In a terminal, in the project's folder:", "action-writes"),
      element("pre", text, "action-output"),
    );
    const actions = element("div", null, "action-buttons");
    actions.append(
      button(
        "Copy",
        () => navigator.clipboard?.writeText(text),
        "bench-primary",
      ),
      button("Close", () => dialog.close()),
    );
    body.append(actions);
  }

  // A record written before and not committed yet: how it comes to count.
  async function committing(id) {
    const { dialog, body } = dialogFor("Make it count");
    let found;
    try {
      found = (await get(records())).records.find((r) => r.id === id);
    } catch (e) {
      body.append(element("p", e.message, "action-error"));
      return;
    }
    if (!found?.counting) {
      body.append(element("p", "It is committed already.", "bench-hint"));
      return;
    }
    body.append(element("p", found.counting.said));
    commands(body, dialog, found.counting.commands);
  }

  // The records for History; none where they are not offered.
  async function recorded() {
    if (!(await check())) return [];
    try {
      return (await get(records())).records;
    } catch {
      return [];
    }
  }

  // The running or finished command: its state, command and output.
  function status(body, dialog) {
    const draw = () => {
      if (!job) return;
      body.replaceChildren();
      const head = element("p", null, "action-state " + job.state);
      head.append(
        element("strong", actionsModel.STATES[job.state] || job.state),
        " · " + job.said,
      );
      body.append(head);
      const command = element("p", null, "action-command");
      command.append(element("code", job.command));
      body.append(command);
      const out = element("pre", job.output || "…", "action-output");
      body.append(out);
      out.scrollTop = out.scrollHeight;
      const actions = element("div", null, "action-buttons");
      if (job.state === "running")
        actions.append(
          button("Stop", async () => {
            try {
              job = await post(base() + "/stop", {});
            } catch {
              // It ended meanwhile; the next reading says how.
            }
            draw();
          }),
        );
      else {
        if (job.action === "packet" && job.state === "done")
          actions.append(
            button(
              "Copy",
              () => navigator.clipboard?.writeText(job.output),
              "bench-primary",
            ),
          );
        if (!actionsModel.READS.has(job.action))
          actions.append(
            button("Open History", () => {
              dialog.close();
              $("history").click();
            }),
          );
      }
      actions.append(button("Close", () => dialog.close()));
      body.append(actions);
    };
    shown = draw;
    draw();
  }

  // The running command, reopened from the Workbench.
  function reopen() {
    if (!job) return;
    const { dialog, body } = dialogFor("MathHarness");
    status(body, dialog);
  }

  // A line for the Workbench while a command runs.
  function bar() {
    if (!running()) return null;
    const line = element("p", null, "action-running");
    line.append(
      element("span", "Running: "),
      element("code", job.command),
      " ",
      button("Show", reopen, "link"),
    );
    return line;
  }

  // The project was read again or another one opened: ask again.
  function projectChanged() {
    clearTimeout(timer);
    known.clear();
  }

  return {
    check,
    dialogFor,
    isKnown,
    available,
    running,
    open,
    committing,
    recorded,
    bar,
    projectChanged,
  };
})();
