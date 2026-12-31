"use strict";

// The server owns record identity and decisions.
window.workUI = (() => {
  const phases = {
    pending: "Needs attention",
    resolved: "Resolved",
  };
  const kinds = {
    seal: "Recorded check",
    suggestion: "MathHarness suggestion",
    bookmark: "Partner note",
    personal: "Personal follow-up",
  };
  const actions = {
    track: "Note started",
    save: "Note saved",
    resolve: "Resolved",
    set_aside: "Set aside",
    reopen: "Reopened",
  };
  const editable = !!$("chat");
  const drafts = new Map();
  let data,
    items = [],
    visible = [],
    selected,
    page = "Review",
    query = "",
    origin,
    loading = 0,
    timer,
    error = "",
    saving = false;
  const endpoint = () =>
    "/api/projects/" + encodeURIComponent($("projects").value) + "/work";
  const active = () => !!$("work-editor");
  const chosen = () => items.find((t) => t.id === selected);
  function draft(t) {
    const value = drafts.get(t.id);
    return value?.expected === t.expected ? value.note : undefined;
  }
  const text = element;
  const action = (label, fn, cls = "work-button") => button(label, fn, cls);
  const timestamp = (at) => new Date(at).toLocaleString();
  function assemble() {
    items = [...(data?.items || [])];
    if (active()) {
      const field = $("work-note");
      const editing = field && document.activeElement === field;
      const scroll = $("work-body").scrollTop;
      const previous = selected;
      draw();
      if (previous === selected) {
        $("work-body").scrollTop = scroll;
        if (editing && $("work-note")) {
          $("work-note").focus({ preventScroll: true });
          $("work-note").setSelectionRange(
            field.selectionStart,
            field.selectionEnd,
          );
        }
      }
    }
    if ($("related-work") && current) related($("panel"), current.id);
    window.benchUI?.workChanged?.();
  }
  function schedule() {
    clearTimeout(timer);
    if (snapshot && editable) timer = setTimeout(refresh, 5000);
  }
  async function refresh() {
    if (!snapshot || saving) return;
    clearTimeout(timer);
    const seq = ++loading;
    try {
      const result = await get(endpoint());
      if (seq !== loading) return;
      if (!result?.items) throw Error();
      const changed = error || JSON.stringify(result) !== JSON.stringify(data);
      data = result;
      error = "";
      if (changed) assemble();
    } catch {
      if (seq !== loading) return;
      error = "Your notes are unavailable. Refresh the project and try again.";
      data = null;
      assemble();
    }
    schedule();
  }
  function reset() {
    clearTimeout(timer);
    loading++;
    data = origin = selected = null;
    items = [];
    visible = [];
    query = error = "";
    page = "Review";
    saving = false;
    $("work-return")?.remove();
    $("library").dataset.area = "";
  }
  function loaded() {
    if (editable) open();
    refresh();
  }
  function notify(message) {
    const status = $("work-message") || $("track-message");
    if (status) status.textContent = message;
  }
  async function decide(t, verb) {
    if (saving || !editable) return;
    const epoch = request;
    loading++;
    saving = true;
    const note = draft(t) ?? t.note ?? "";
    notify("Saving…");
    try {
      const response = await fetch(endpoint(), {
        method: "POST",
        headers: { ...localHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify({
          item: t.id,
          expected: t.expected,
          action: verb,
          note,
        }),
      });
      const result = await response.json();
      if (epoch !== request) return;
      if (!response.ok)
        throw Error(
          typeof result.detail === "string"
            ? result.detail
            : "Could not save this decision.",
        );
      if (draft(t) === note) drafts.delete(t.id);
      data = result;
      error = "";
      if (verb === "track") {
        assemble();
        open(t.id);
      } else assemble();
      notify(actions[verb] + " · Personal record only");
    } catch (e) {
      if (epoch === request) notify(e.message);
    } finally {
      if (epoch === request) {
        saving = false;
        schedule();
      }
    }
  }
  function remember() {
    if (!active() || !chosen()) return;
    origin = {
      id: selected,
      scroll: $("work-body").scrollTop,
      list: $("work-items").scrollTop,
      chat: $("library-layout")?.classList.contains("show-chat"),
    };
  }
  function returnLink(container) {
    if (!origin) return;
    const from = origin;
    const back = action("← Back to your notes", () => {
      open();
      $("work-editor").classList.add("reading");
      if (from.chat && innerWidth > 1000) window.partnerUI?.show(true);
    });
    back.id = "work-return";
    $("work-return")?.remove();
    container.prepend(back);
  }
  function openSelected() {
    const t = chosen();
    if (!active() || !nodes.has(t?.ref)) return false;
    remember();
    readNode(t.ref);
    if (origin.chat && innerWidth > 1000) window.partnerUI?.show(true);
    return true;
  }
  function statement(n) {
    const out = $("reader").firstChild;
    returnLink(out);
    const relatedButton = action(
      "Your notes",
      () => {
        if (innerWidth <= 1000) pane(2);
        $("tabs").lastElementChild.click();
      },
      "link",
    );
    out.querySelector("h1").after(relatedButton);
  }
  function related(container, ref) {
    const out = element("div");
    out.id = "related-work";
    container.replaceChildren(out);
    out.append(text("h3", "Your notes"));
    if (!data) {
      out.append(text("p", error || "Loading work…"));
      return;
    }
    const rows = items.filter((t) => t.ref === ref);
    if (!rows.length)
      out.append(text("p", "No notes or decisions on this statement."));
    for (const t of rows)
      out.append(action(t.title + " · " + t.status, () => open(t.id), "item"));
    const pin = Object.hasOwn(data.trackable, ref) && data.trackable[ref];
    if (editable && pin) {
      const msg = element("p");
      msg.id = "track-message";
      msg.setAttribute("role", "status");
      out.append(
        action(
          "Keep a note",
          () => decide({ id: pin.item, expected: pin.expected }, "track"),
          "work-primary",
        ),
        msg,
      );
    }
    out.append(
      text("h3", "Checks"),
      action("Show checks", () => openChecks(ref), "link"),
    );
  }
  function open(id) {
    if (!snapshot) return;
    const from = origin;
    if (id) {
      selected = id;
      query = "";
      page = "Review";
    }
    origin = null;
    $("work-return")?.remove();
    const shell = area("work", "Your notes and decisions");
    shell.id = "work-editor";
    shell.className = "";
    shell.replaceChildren();
    const aside = element("aside"),
      h = text("h1", "Your notes and decisions");
    const reload = action("Refresh", refresh, "link");
    h.append(reload);
    const field = element("input");
    field.id = "work-query";
    field.type = "search";
    field.placeholder = "Filter work…";
    field.setAttribute("aria-label", "Filter work");
    field.value = query;
    field.oninput = () => {
      query = field.value;
      draw();
    };
    const rows = element("div");
    rows.id = "work-items";
    aside.append(h, workParts("work"), field);
    aside.append(rows);
    installDivider(aside);
    const content = element("article");
    content.id = "work-detail";
    shell.append(aside, content);
    if (id || (from && innerWidth > 750)) shell.classList.add("reading");
    draw();
    if (from && from.id === selected && !id) {
      $("work-body").scrollTop = from.scroll;
      $("work-items").scrollTop = from.list;
    }
    if (data) refresh();
  }
  function selectWork(t) {
    if (selected !== t.id) page = "Review";
    selected = t.id;
    $("work-editor").classList.add("reading");
    draw();
    $("work-items")
      .querySelector("[aria-current=true]")
      ?.scrollIntoView({ block: "nearest" });
  }
  function disposition(t) {
    const last = t.events.at(-1);
    return last && last.version === t.version ? actions[last.action] : "";
  }
  function draw() {
    const list = $("work-items");
    const y = list.scrollTop;
    list.replaceChildren();
    const q = query.trim().toLowerCase();
    visible = Object.keys(phases).flatMap((phase) =>
      items.filter(
        (t) =>
          t.phase === phase &&
          [
            t.ref,
            t.title,
            t.reason,
            t.status,
            kinds[t.kind],
            t.note,
            disposition(t),
          ]
            .join(" ")
            .toLowerCase()
            .includes(q),
      ),
    );
    if (!visible.some((t) => t.id === selected)) selected = visible[0]?.id;
    for (const [phase, label] of Object.entries(phases)) {
      const rows = visible.filter((t) => t.phase === phase);
      if (!rows.length) continue;
      const h = text("h2", label);
      h.append(text("span", rows.length));
      list.append(h);
      for (const t of rows) {
        const b = action("", () => selectWork(t), "item");
        b.dataset.kind = t.kind;
        b.dataset.key = t.id;
        b.setAttribute("aria-current", String(t.id === selected));
        const meta = text("small", t.ref || kinds[t.kind]);
        meta.append(
          text("b", (t.phase === "resolved" && disposition(t)) || t.status),
        );
        b.append(text("strong", t.title), meta);
        list.append(b);
      }
    }
    list.scrollTop = y;
    if (!visible.length)
      list.append(
        text(
          "p",
          error ||
            (!data
              ? "Loading work…"
              : q
                ? "No matches."
                : "No pending or recorded work. Read the statements."),
        ),
      );
    detail();
  }
  function detail() {
    const container = $("work-detail"),
      t = chosen();
    container.replaceChildren();
    const tools = element("div", null, "toolbar");
    const back = action("‹ List", () =>
      $("work-editor").classList.remove("reading"),
    );
    back.id = "work-back";
    tools.append(
      back,
      text("span", $("projects").value + " / " + (t?.ref || "Work")),
      element("span", null, "spacer"),
    );
    const body = element("div");
    body.id = "work-body";
    const content = element("div");
    body.append(content);
    const controls = element("div");
    controls.id = "work-controls";
    container.append(tools, body, controls);
    if (!t) {
      delete container.dataset.item;
      window.partnerUI?.bind(null);
      content.append(
        text(
          "p",
          error ||
            (!data ? "Loading work…" : "Select a note or read the statements."),
        ),
      );
      return;
    }
    const idx = visible.indexOf(t);
    tools.append(text("span", idx + 1 + " / " + visible.length));
    for (const [d, label] of [
      [-1, "↑"],
      [1, "↓"],
    ]) {
      const b = action(label, () => selectWork(visible[idx + d]), "step-work");
      b.disabled = !visible[idx + d];
      b.setAttribute("aria-label", d < 0 ? "Previous item" : "Next item");
      tools.append(b);
    }
    const node = nodes.get(t.ref);
    if (container.dataset.item !== t.id) {
      container.dataset.item = t.id;
      window.partnerUI?.bind(node?.id);
    }
    const head = text("div", kinds[t.kind], "work-meta");
    const last = t.events.at(-1);
    const decision =
      last && last.version === t.version && t.phase === "resolved"
        ? actions[last.action]
        : null;
    head.append(
      text("strong", [t.status, decision].filter(Boolean).join(" · ")),
    );
    const tabs = element("nav");
    tabs.id = "work-tabs";
    for (const label of ["Review", "Evidence", "History"]) {
      const b = action(
        label,
        () => {
          page = label;
          detail();
        },
        "",
      );
      b.setAttribute("aria-pressed", String(page === label));
      tabs.append(b);
    }
    content.append(head, text("h2", t.title), tabs);
    if (page === "Review") {
      if (editable && node)
        content.append(
          researchProcess(
            t,
            data,
            (label) => {
              page = label;
              detail();
              $("work-body").scrollTop = 0;
            },
            remember,
          ),
        );
      content.append(text("p", t.reason, "work-reason"));
      if (t.kind === "bookmark")
        content.append(
          text(
            "small",
            "Unverified Partner reply · Saved in its original thread.",
          ),
        );
      if (t.kind === "suggestion")
        content.append(text("p", "Suggested by MathHarness.", "meta"));
      if (node)
        content.append(
          text("h3", node.title || node.id),
          prose(node.statement),
        );
    } else if (page === "Evidence") {
      if (node)
        content.append(
          badge(node),
          prose(node.statement),
          text(
            "p",
            node.checks.length +
              " recorded checks. A seal match only covers statement text.",
          ),
        );
      for (const check of node?.checks || []) {
        const details = element("details");
        details.append(
          text(
            "summary",
            [
              check.kind,
              check.verdict,
              check.current ? "Seal matches" : "Old seal",
            ].join(" · "),
          ),
          prose(check.body),
        );
        content.append(details);
      }
      if (!node) content.append(text("p", "No statement evidence attached."));
    } else {
      content.append(
        text("h3", "Source"),
        text("p", kinds[t.kind] + " · " + (t.ref || "No statement")),
      );
      content.append(text("h3", "Personal decisions"));
      if (!t.events.length) content.append(text("p", "None recorded."));
      for (const e of [...t.events].reverse()) {
        content.append(
          text(
            "strong",
            actions[e.action] +
              (e.version !== t.version ? " · Previous version" : ""),
          ),
          text("small", timestamp(e.at)),
        );
        if (e.note) content.append(text("p", e.note, "work-note"));
      }
    }
    const links = element("div", null, "work-links");
    content.append(links);
    if (node)
      links.append(
        action(
          "Checks",
          () => {
            remember();
            openChecks(t.ref);
          },
          "link",
        ),
      );
    if (t.turn)
      links.append(
        action(
          "Open conversation",
          () => {
            remember();
            window.partnerUI.origin(t.turn);
          },
          "link",
        ),
      );
    const msg = text("small", "");
    msg.id = "work-message";
    msg.setAttribute("role", "status");
    if (node)
      controls.append(action("Open statement →", openSelected, "work-open"));
    else if (t.ref)
      content.append(
        text("p", "Statement unavailable in this snapshot.", "warn"),
      );
    if (editable) {
      if (drafts.has(t.id) && draft(t) === undefined) {
        content.append(
          text(
            "p",
            "This item changed. Copy any draft text you still want into the current note.",
            "warn",
          ),
          text("pre", drafts.get(t.id).note),
          action("Discard previous draft", () => {
            drafts.delete(t.id);
            detail();
          }),
        );
      }
      if (page === "Review" && t.phase !== "resolved") {
        const label = text("label", "Review note");
        label.htmlFor = "work-note";
        const note = element("textarea");
        note.id = "work-note";
        note.rows = 3;
        note.maxLength = 4000;
        note.value = draft(t) ?? t.note;
        if (draft(t) !== undefined) msg.textContent = "Unsaved draft";
        note.oninput = () => {
          drafts.set(t.id, { expected: t.expected, note: note.value });
          msg.textContent = "Unsaved draft";
        };
        content.append(label, note);
        controls.append(action("Save note", () => decide(t, "save")));
      } else if (t.note && page === "Review")
        content.append(text("p", t.note, "work-note"));
      if (t.phase === "pending")
        controls.append(
          action("Set aside", () => decide(t, "set_aside")),
          action("Resolve", () => decide(t, "resolve"), "work-primary"),
        );
      if (t.phase === "resolved")
        controls.append(
          action("Reopen", () => decide(t, "reopen"), "work-primary"),
        );
      content.append(
        text(
          "small",
          "Personal tracking only. Resolving a task changes no evidence or mathematical status.",
        ),
      );
    } else
      content.append(
        text(
          "small",
          "Read-only · Open the project with the Research Partner (mathfactory open --partner) for notes and decisions.",
        ),
      );
    content.append(msg);
  }
  function installDivider(side) {
    const handle = element("div", null, "list-divider");
    handle.tabIndex = 0;
    handle.setAttribute("role", "separator");
    handle.setAttribute("aria-orientation", "vertical");
    handle.setAttribute("aria-label", "Resize list");
    function resize(width) {
      const size = Math.round(
        Math.max(220, Math.min(width, innerWidth * 0.38, 510)),
      );
      document.documentElement.style.setProperty("--list-width", size + "px");
      handle.setAttribute("aria-valuenow", size);
    }
    handle.onpointerdown = (e) => handle.setPointerCapture(e.pointerId);
    handle.onpointermove = (e) => {
      if (handle.hasPointerCapture(e.pointerId)) resize(e.clientX);
    };
    handle.onkeydown = (e) => {
      if (["ArrowLeft", "ArrowRight"].includes(e.key))
        resize(side.offsetWidth + (e.key === "ArrowLeft" ? -20 : 20));
    };
    side.append(handle);
  }
  installDivider(main.querySelector("aside"));
  document.addEventListener("keydown", (e) => {
    if (
      !active() ||
      e.target.matches("input,textarea,select") ||
      e.ctrlKey ||
      e.altKey ||
      e.metaKey ||
      document.querySelector("dialog[open]") ||
      e.target.closest("#chat")
    )
      return;
    if (e.key === "/") {
      e.preventDefault();
      $("work-editor").classList.remove("reading");
      $("work-query").focus();
    }
    if (["j", "k", "ArrowDown", "ArrowUp"].includes(e.key)) {
      e.preventDefault();
      const t =
        visible[
          visible.indexOf(chosen()) +
            (["j", "ArrowDown"].includes(e.key) ? 1 : -1)
        ];
      if (t) selectWork(t);
    }
  });
  $("work").onclick = () => open();
  return {
    loaded,
    reset,
    refresh,
    statement,
    related,
    openSelected,
    // Work as loaded, for History: every item with its recorded events.
    items: () => data?.items || [],
    item: (id) => open(id),
    // For the Workbench (W4): what the mathematician wrote or decided on a
    // statement, and whether a note can be started on it here.
    about: (ref) =>
      items.filter(
        (t) => t.ref === ref && (t.events?.length || t.kind === "bookmark"),
      ),
    canKeep: (ref) => editable && !!data && Object.hasOwn(data.trackable, ref),
    async keep(ref) {
      const pin = data?.trackable?.[ref];
      if (!editable || !pin) return;
      await decide({ id: pin.item, expected: pin.expected }, "track");
      open(pin.item);
    },
    kindWord: (kind) => kinds[kind] ?? kind,
  };
})();
