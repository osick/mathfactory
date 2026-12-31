"use strict";
// What this computer still lacks, on the first page and in Settings (ADR
// 0027): each with one button or one line to copy. Only what is needed says so;
// everything else can be left out. The window can set up two things itself. A
// browser shows how instead.
window.setupUI = (() => {
  const GUIDE = "https://github.com/osick/mathfactory/blob/main/docs/guide/";
  const desktop = () => window.mathfactoryDesktop;
  const line = (text, cls) => element("p", text, cls);

  function outside(text, href) {
    const a = element("a", text);
    a.href = href;
    a.target = "_blank";
    a.rel = "noreferrer";
    return a;
  }

  // The lines are read before anything happens. The system then asks for the
  // administrator's password; without it nothing changes.
  function sandbox(plan, changed) {
    const { dialog, body } = actionsUI.dialogFor("Set up the sandbox");
    const does = element("ul");
    if (plan.packages.length)
      does.append(
        element(
          "li",
          "It installs " +
            plan.packages.join(", ") +
            " from your system's own packages.",
        ),
      );
    if (plan.exception)
      does.append(
        element(
          "li",
          "It makes an exception in Ubuntu's rules, which keep ordinary programs from making a sandbox. Any program on this computer can then use bubblewrap with more rights than Ubuntu intends.",
        ),
      );
    const more = element("details");
    const lines = element("pre", plan.lines, "change-lines");
    lines.tabIndex = 0;
    more.append(element("summary", "The exact lines"), lines);
    more.open = !plan.button;
    const said = line("", "action-error");
    said.setAttribute("role", "alert");
    body.append(
      line(
        "The programs that the Partner writes then run without network and without your other files.",
      ),
      does,
      line(
        !plan.lines
          ? "Install them with your system's package manager, then choose Check again."
          : plan.button
            ? "Your system asks for the administrator's password. Nothing changes without it."
            : "Run these lines in a terminal as the administrator, then choose Check again.",
      ),
    );
    if (plan.lines) body.append(more);
    const row = element("div", null, "action-buttons");
    if (plan.button) {
      const go = button(
        "Set it up",
        async () => {
          go.disabled = true;
          said.textContent = "";
          go.textContent = "Setting up…";
          let result;
          try {
            result = await desktop().setUpSandbox();
          } catch (e) {
            result = { done: false, said: e.message };
          }
          go.textContent = "Set it up";
          go.disabled = false;
          if (result?.done) {
            dialog.close();
            changed();
          } else said.textContent = result?.said || "It did not work.";
        },
        "bench-primary",
      );
      row.append(go);
    }
    row.append(button("Go on without it", () => dialog.close()));
    body.append(said, row);
  }

  // Everything that is not there, as { name, needed, text, more: [elements] }.
  async function missing(found, changed) {
    const rows = [];
    const check = (name) => found.checks.find((c) => c.name === name);
    for (const c of found.checks)
      if (c.group === "Required" && c.state === "missing")
        rows.push({ name: c.name, needed: true, text: c.hint });
    const fence = check("Sandbox for the Partner");
    if (fence && fence.state !== "ok") {
      const plan = await desktop()?.sandboxPlan?.();
      const more = [];
      if (plan)
        more.push(button("Set up the sandbox…", () => sandbox(plan, changed)));
      else {
        more.push(element("small", fence.hint));
        more.push(
          outside("How to set it up", GUIDE + "install-details.md#the-sandbox"),
        );
      }
      rows.push({
        name: "Sandbox",
        text: "Without it the Partner asks before each program it runs, and an agent's review reads but does not compute.",
        more,
      });
    }
    const agent = check("pi, for the Partner");
    if (agent && agent.state !== "ok")
      rows.push({
        name: "pi",
        text: "The agent program of the Partner. " + agent.hint,
      });
    else if (agent) {
      const chosen = await get("/api/settings").catch(() => null);
      if (chosen && !chosen.settings.pi.model)
        rows.push({
          name: "A model",
          text: "Only the Partner and reviews by an agent need one. It takes an account or a key with a provider.",
          more: [button("Choose one in Settings", () => $("settings").click())],
        });
    }
    const keep = check("Git 2.38, for Keep");
    if (keep && keep.state !== "ok")
      rows.push({ name: "A newer Git", text: keep.hint });
    const lean = check("elan");
    if (lean && lean.state !== "ok")
      rows.push({
        name: "Lean",
        text: "Only for proofs that a machine checks.",
        more: [outside("How to install it", GUIDE + "install-details.md#lean")],
      });
    const terminal = await desktop()?.terminal?.();
    const names = (terminal?.commands ?? [])
      .filter((c) => c.state === "none")
      .map((c) => c.name)
      .join(" and ");
    if (names)
      rows.push({
        name: names + " in the terminal",
        text: "Only if you also work there. MathHarness's check before a commit in the terminal needs mh.",
        more: [
          button("Make it available", async (e) => {
            e.currentTarget.disabled = true;
            let said;
            try {
              const now = await desktop().forTerminal();
              said = now.found
                ? `Open a new terminal: ${names} can be used there.`
                : `Done, in ${now.folder}. If a new terminal does not find it, add this line to your shell's settings: export PATH="$HOME/.local/bin:$PATH"`;
            } catch (problem) {
              said = problem.message;
            }
            changed(said);
          }),
        ],
      });
    return rows;
  }

  function list(rows) {
    const all = element("dl", null, "setup-rows");
    for (const { name, needed, text, more = [] } of rows) {
      const what = element("dd");
      what.append(element("span", text), ...more);
      const title = element("dt", name);
      title.append(element("small", needed ? "needed" : "optional"));
      if (needed) title.className = "setup-needed";
      all.append(title, what);
    }
    return all;
  }

  const doctor = (fresh, project) => {
    const asked = new URLSearchParams();
    if (project) asked.set("project", project);
    if (fresh) asked.set("fresh", "true");
    const query = asked.toString();
    return get("/api/doctor" + (query ? "?" + query : ""));
  };

  // On the Projects page, until the person has read it once.
  async function first(body) {
    let seen, found;
    try {
      ({ seen } = await get("/api/setup"));
      if (seen) return;
      found = await doctor(false);
    } catch {
      return;
    }
    const panel = element("section", null, "setup");
    panel.setAttribute("aria-label", "What you can still set up");
    const draw = async (note = "") => {
      const rows = await missing(found, changed);
      panel.replaceChildren();
      const needed = rows.some((r) => r.needed);
      panel.append(
        element("h2", needed ? "Something is missing" : "Ready to work"),
        line(
          needed
            ? "Math Factory needs what is marked so. The rest is optional."
            : rows.length
              ? "Everything Math Factory needs is there. These are optional, and you find them again under Settings."
              : "Everything is there.",
        ),
      );
      if (note) panel.append(line(note, "setup-note"));
      if (rows.length) panel.append(list(rows));
      const row = element("div", null, "action-buttons");
      row.append(
        button(
          "Go on",
          async () => {
            panel.remove();
            await post("/api/setup", {}).catch(() => {});
          },
          "bench-act",
        ),
        button("Check again", () => changed()),
      );
      panel.append(row);
      return rows.length;
    };
    async function changed(note) {
      panel.append(line("Checking…", "meta"));
      try {
        found = await doctor(true);
      } catch {
        // What was found before stays.
      }
      await draw(note);
    }
    if ((await draw()) && body.isConnected && !body.querySelector(".setup"))
      (body.querySelector(".meta") ?? body.lastChild).after(panel);
  }

  return { doctor, first, list, missing };
})();
