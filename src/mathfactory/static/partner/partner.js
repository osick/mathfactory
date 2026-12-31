(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const paths = {
    menu: "M3 5h18v14H3z M9 5v14",
    chat: "M4 4h16v13H9l-5 4z",
    moon: "M20 15A9 9 0 0 1 9 3a9 9 0 1 0 11 12z",
    partner: "M3 17 10 5 17 17H3 M10 17l5-9 6 9z",
    send: "M12 20V4m-7 7 7-7 7 7",
    plus: "M12 4v16M4 12h16",
    close: "M6 6l12 12M6 18 18 6",
    expand: "M4 10V4h6M14 4h6v6M20 14v6h-6M10 20H4v-6",
    reset: "M4 10a8 8 0 1 1 1 7M4 4v6h6",
    paper: "M5 3h10l4 4v14H5z M14 3v6h5 M9 13h6M9 17h4",
    notes: "M5 4h14v17l-7-5-7 5z",
    check: "m5 12 4 4L19 6",
    skeptic: "M12 3 21 20H3z M12 10v3m0 3v.1",
    formal: "m8 6-6 6 6 6m8-12 6 6-6 6",
    book: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
  };
  function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const p = document.createElementNS(svg.namespaceURI, "path");
    p.setAttribute("d", paths[name]);
    svg.append(p);
    return svg;
  }
  function element(tag, text, cls) {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }
  function btn(label, fn, name, cls) {
    const b = element("button", label, cls);
    if (name) b.prepend(icon(name));
    b.onclick = fn;
    return b;
  }
  for (const el of document.querySelectorAll("[data-icon]")) {
    el.prepend(icon(el.dataset.icon));
    if (el.getAttribute("aria-label")) el.title = el.getAttribute("aria-label");
  }
  const body = document.body,
    chat = $("chat"),
    side = $("tabs").parentNode;
  const narrow = () => matchMedia("(max-width:1000px)").matches;
  const split = element("div");
  split.id = "library-layout";
  $("library").before(split);
  split.append($("library"));
  side.id = "inspector";
  side.append(chat);
  const tabButton = btn("Partner", () => showChat(true));
  tabButton.id = "partnerTab";
  const toggle = btn("Partner", () => showChat(!visible()), "chat");
  toggle.id = "toggle";
  document.querySelector("header").append(toggle);
  $("tabs").prepend(tabButton);
  const sessions = new Map();
  let activeProject = "",
    epoch = 0,
    opened = true;
  function visible() {
    if (chat.hidden) return false;
    if (body.classList.contains("chat-full")) return true;
    if (!$("library").hidden) return split.classList.contains("show-chat");
    return (
      !main.classList.contains("focus") &&
      (!narrow() || main.dataset.pane === "2")
    );
  }
  function sync() {
    const inReader = $("library").hidden;

    const inLibrary = !inReader && split.classList.contains("show-chat");
    const enabled = opened && (inReader || inLibrary);
    chat.hidden = !enabled;
    $("panel").hidden = enabled && inReader;
    tabButton.setAttribute("aria-pressed", enabled && inReader);
    main.classList.toggle("chat-open", enabled && inReader);
    if (inReader) {
      [...$("tabs").children]
        .slice(1)
        .forEach((b, i) =>
          b.setAttribute("aria-pressed", !enabled && i === tab),
        );
    }
    toggle.setAttribute("aria-pressed", visible());
  }
  function showChat(open) {
    body.classList.remove("chat-full");
    opened = open;
    if ($("library").hidden) {
      if (open && (main.classList.contains("focus") || narrow())) pane(2);
      if (!open && narrow()) pane(1);
    } else split.classList.toggle("show-chat", open);
    sync();
  }
  function mount(reader) {
    body.classList.remove("chat-full");
    split.hidden = reader;
    split.classList.remove("show-chat");
    (reader ? side : split).append(chat);
    sync();
  }
  mount(true);
  $("tabs").addEventListener("click", (e) => {
    if (
      e.target.closest("button") &&
      e.target.closest("button") !== tabButton
    ) {
      opened = false;
      sync();
    }
  });
  $("mobile").addEventListener("click", sync);
  $("expand").addEventListener("click", sync);
  matchMedia("(max-width:1000px)").addEventListener("change", sync);
  $("close").onclick = () => showChat(false);
  const divider = $("divider");
  function resize(width) {
    const max = innerWidth * 0.43;
    const value = Math.round(Math.max(340, Math.min(width, max)));
    document.documentElement.style.setProperty("--width", value + "px");
    divider.setAttribute(
      "aria-valuenow",
      Math.round((value / innerWidth) * 100),
    );
  }
  divider.onpointerdown = (e) => {
    e.preventDefault();
    divider.setPointerCapture(e.pointerId);
  };
  divider.onpointermove = (e) => {
    if (divider.hasPointerCapture(e.pointerId)) resize(innerWidth - e.clientX);
  };
  divider.onkeydown = (e) => {
    if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
      e.preventDefault();
      resize($("chat").offsetWidth + (e.key === "ArrowLeft" ? 32 : -32));
    }
  };
  const id = () => crypto.randomUUID().replaceAll("-", "");
  let turns = [],
    thread = id(),
    ref,
    reading,
    quote = "",
    busy = null,
    poll,
    submitting = false;
  const docs = () => Object.fromEntries(nodes);
  const valid = (k) => nodes.has(k);
  const title = (k) => nodes.get(k)?.title || "No reference";
  const notice = (text) => ($("notice").textContent = text);
  async function request(path, data) {
    const start = epoch;
    const r = await fetch(
      "/chat/" + path + "?project=" + encodeURIComponent(activeProject),
      {
        method: data ? "POST" : "GET",
        headers: { ...localHeaders(), "Content-Type": "application/json" },
        body: data ? JSON.stringify(data) : undefined,
        cache: "no-store",
      },
    );
    const value = await r.json();
    if (start !== epoch)
      throw new DOMException("Project changed", "AbortError");
    if (!r.ok)
      throw Error(
        typeof value.detail === "string"
          ? value.detail
          : "Check the message and reference.",
      );
    return value;
  }
  function guarded(action) {
    return async () => {
      try {
        await action();
      } catch (error) {
        if (error.name !== "AbortError") notice(error.message);
      }
    };
  }
  // Work: an order runs in a copy of the project (orders.js). Only in projects
  // opened by their folder; `work` is null elsewhere.
  let work = null,
    answers = { model: "", missing: "" }, // the model for questions
    mode = "ask",
    reopen = null; // the area in which the Partner opens again
  const working = () => mode === "work" && !!work;
  // The project is being read again: an order must not go out as a question.
  const unknown = () => mode === "work" && !work;
  const canWork = () => !!work && work.on && !work.missing;
  const orders = window.partnerOrders({
    request,
    guarded,
    btn,
    element,
    redraw: (again) => (again ? refresh() : messages()),
    // The project has a new commit: the page reads it again.
    kept: () => {
      // Reading again ends in the Workbench if one was there, else in Work.
      const { area } = $("library").dataset;
      if (visible() && !$("library").hidden)
        reopen = area === "workbench" ? area : "work";
      $("refresh")?.click();
    },
  });
  async function readModel() {
    answers = await request("model");
    resetPreview();
    composer();
    messages();
  }
  async function readWork() {
    const now = epoch;
    try {
      work = await request("working");
    } catch (e) {
      if (now === epoch) mode = "ask";
      throw e;
    } finally {
      composer();
      messages();
    }
  }
  function setMode(next) {
    mode = next;
    dismissPreview();
    composer();
    messages();
  }
  $("mode-ask").onclick = () => setMode("ask");
  $("mode-work").onclick = () => setMode("work");
  const openSettings = () =>
    $("settings")
      ? [btn("Open Settings", () => $("settings").click(), null, "primary")]
      : [];
  $("work-off").onclick = guarded(async () => {
    work = await request("working", { on: false });
    composer();
  });
  // What the person reads once, before the Partner may work in this project.
  function before() {
    const box = $("work-first");
    $("mode").hidden = !work;
    for (const name of ["ask", "work"])
      $("mode-" + name).setAttribute("aria-pressed", mode === name);
    box.hidden = !working() || canWork();
    box.replaceChildren();
    if (box.hidden) return;
    if (work.missing) {
      box.append(element("p", work.missing), ...openSettings());
      return;
    }
    const facts = element("ul");
    for (const text of [
      "It works in a copy. Your folder changes only when you choose Keep.",
      "It reads the project's files, and what it reads goes to " +
        work.model +
        ". That may cost money.",
      work.fence.up
        ? "Its programs, Python and Lean among them, run in a sandbox: they write only in the copy, see none of your other files and reach no network. You are asked for what has to leave it, such as a search in a catalogue."
        : "There is no sandbox on this computer, so a program that you allow can do what your account can. You are asked before a program runs that is not on the short list. Why there is none: " +
          work.fence.why,
      "It never signs, answers or accepts in your name.",
    ])
      facts.append(element("li", text));
    box.append(
      element("strong", "Let the Partner work in this project?"),
      facts,
      btn(
        "Allow it in this project",
        guarded(async () => {
          work = await request("working", { on: true });
          composer();
          $("question").focus();
        }),
        null,
        "primary",
      ),
    );
  }
  function select(k) {
    if (!valid(k)) return;
    body.classList.remove("chat-full");
    readNode(k);
  }
  function attach(k) {
    if (k && k !== reading) select(k);
    ref = k;
    quote = "";
    showChat(true);
    composer();
    $("question").focus();
  }
  const drafts = new Map();
  function openThread(key, target) {
    thread = key;
    const source =
      turns.find((t) => t.id === target) ||
      turns.filter((t) => t.thread === key).at(-1);
    $("role").value = source?.role || "Research Partner";
    $("question").value = drafts.get(thread) || "";
    attach(source ? source.ref : reading);
    nav();
    messages();
    $("messages").scrollTop = $("messages").scrollHeight;
    if (target) $("turn-" + target)?.scrollIntoView({ block: "center" });
  }
  $("question").oninput = () => {
    drafts.set(thread, $("question").value);
    // The ways to begin give way to a question of one's own.
    $("suggestions").hidden = !!$("question").value.trim();
  };
  $("new").onclick = () => {
    listing = false;
    openThread(id());
  };
  $("threads").onclick = () => {
    listing = !listing;
    nav();
    messages();
  };
  function nav() {
    $("threads").textContent = listing ? "Back" : "Earlier";
    $("new").hidden = listing || !turns.some((t) => t.thread === thread);
    $("chat-title").textContent = listing ? "Earlier conversations" : "Partner";
    $("compose").hidden = listing;
  }
  // In the reader: one way in. Selected text is offered by the pick below.
  function discuss(k) {
    const actions = element("div", null, "discuss");
    actions.append(btn("Ask the Partner about this", () => attach(k), "chat"));
    $("reader").firstChild.querySelector("h1").after(actions);
  }
  // Text selected in a statement can be asked about where it was selected.
  // A formula is taken as its source, so it stays a formula.
  function selectedText(range) {
    const part = range.cloneContents();
    for (const k of part.querySelectorAll(".katex")) {
      const source = k.querySelector("annotation");
      k.replaceWith(source ? "$" + source.textContent + "$" : "");
    }
    return part.textContent.replace(/\s+/g, " ").trim().slice(0, 400);
  }
  const pick = $("pick");
  document.addEventListener("mouseup", (event) => {
    if (event.target === pick) return;
    setTimeout(() => {
      const s = getSelection();
      pick.hidden = true;
      if (
        s.isCollapsed ||
        !s.rangeCount ||
        (unready() && !canWork()) ||
        !activeProject
      )
        return;
      const at = s.anchorNode;
      const from = at?.nodeType === 1 ? at : at?.parentElement;
      const place = from?.closest("#reader, .bench-detail");
      const key = place?.id === "reader" ? reading : place?.dataset.ref;
      if (!key || !valid(key)) return;
      const text = selectedText(s.getRangeAt(0));
      if (!text) return;
      const box = s.getRangeAt(0).getBoundingClientRect();
      pick.style.left =
        Math.max(8, Math.min(box.left, innerWidth - 140)) + "px";
      pick.style.top = Math.min(box.bottom + 6, innerHeight - 40) + "px";
      pick.onclick = () => {
        pick.hidden = true;
        s.removeAllRanges();
        window.partnerUI.discuss(key);
        quote = text;
        composer();
      };
      pick.hidden = false;
    });
  });
  addEventListener("scroll", () => (pick.hidden = true), true);
  window.partnerUI = {
    area(reader) {
      mount(reader);
      if (reader || $("library").dataset.area !== reopen) return;
      reopen = null;
      showChat(true);
    },
    // The conversations of the open project, for the Workbench's Experiment.
    turns: () => turns,
    // Open one conversation where one is, without moving the reader.
    open(key) {
      const source = turns.filter((t) => t.thread === key).at(-1);
      if (!source) return;
      thread = key;
      $("role").value = source.role || "Research Partner";
      $("question").value = drafts.get(thread) || "";
      ref = valid(source.ref) ? source.ref : null;
      quote = "";
      showChat(true);
      nav();
      messages();
      composer();
      $("messages").scrollTop = $("messages").scrollHeight;
    },
    discuss(k) {
      showChat(true);
      if (k !== ref || !turns.some((t) => t.thread === thread && t.ref === k)) {
        if (turns.some((t) => t.thread === thread) || $("question").value) {
          thread = id();
          $("question").value = "";
          messages();
          nav();
        }
      }
      ref = k;
      quote = "";
      composer();
      $("question").focus();
    },
    // An order written for the person: a new conversation, not sent yet.
    order(words) {
      showChat(true);
      thread = id();
      ref = null;
      quote = "";
      setMode("work");
      nav();
      suggest(words);
      $("question").focus();
    },
    origin: guardedOrigin,
    show: showChat,
    // Settings were saved: the model for working may be another one.
    recheck: () => {
      if (!activeProject) return;
      guarded(readModel)();
      if (work) guarded(readWork)();
    },
    bind(k) {
      if (ref === k) return;
      ref = valid(k) ? k : null;
      quote = "";
      composer();
    },
    prior: (project) => sessions.get(project)?.reading,
    clear() {
      resetPreview();
      if (activeProject)
        sessions.set(activeProject, {
          thread,
          role: $("role").value,
          ref,
          quote,
          reading,
          mode,
        });
      activeProject = "";
      epoch++;
      generation++;
      clearTimeout(poll);
      turns = [];
      work = null;
      mode = "ask";
      orders.forget();
      busy = null;
      submitting = false;
      quote = "";
      $("question").value = "";
      $("messages").replaceChildren();
      $("context").replaceChildren();
      mount(true);
      toggle.disabled = true;
    },
    selected(k) {
      reading = k;
      ref = k;
      quote = "";
      if (k) discuss(k);
      sync();
      if (activeProject) {
        composer();
        return;
      }
      activeProject = $("projects").value;
      $("personal-context").checked = false;
      $("project-context").checked = true;
      delivery();
      guarded(readWork)();
      guarded(readModel)();
      toggle.disabled = false;
      const prior = sessions.get(activeProject);
      mode = prior?.mode || "ask";
      thread = prior?.thread || id();
      $("role").value = prior?.role || "Research Partner";
      $("question").value = drafts.get(thread) || "";
      if (prior?.reading === k) {
        ref = prior.ref;
        quote = prior.quote;
      }
      nav();
      messages();
      composer();
      const startThread = thread;
      guarded(async () => {
        await refresh();
        if (
          !prior &&
          thread === startThread &&
          turns.length &&
          !$("question").value
        ) {
          thread = turns.at(-1).thread;
          $("role").value = turns.at(-1).role;
          messages();
          $("messages").scrollTop = $("messages").scrollHeight;
        }
      })();
    },
  };
  function composer() {
    if (busy || submitting || (previewData && !matchesDraft(previewData)))
      resetPreview();
    $("personal-context").disabled = !ref;
    if (!ref) $("personal-context").checked = false;
    const context = $("context");
    context.replaceChildren();
    if (ref) {
      const chip = element("div", null, "chip");
      chip.append(element("span", "About: " + title(ref)));
      const remove = btn("", () => attach(null), "close");
      remove.setAttribute("aria-label", "Ask without this statement");
      remove.title = "Ask without this statement";
      chip.append(remove);
      context.append(chip);
    }
    if (quote) {
      const row = element("div", null, "chip");
      const text = element("blockquote");
      text.append(prose(quote));
      const remove = btn(
        "",
        () => {
          quote = "";
          composer();
        },
        "close",
      );
      remove.setAttribute("aria-label", "Without the selected text");
      row.append(text, remove);
      context.append(row);
    }
    before();
    $("question").maxLength = working() ? 4000 : 1500;
    $("question").placeholder = working()
      ? "What should it do?"
      : ref
        ? "Ask about this statement"
        : "Ask about the project";
    // Three ways to begin, only in an empty conversation. They fill the
    // field; nothing is sent until Send.
    const suggestions = $("suggestions");
    suggestions.replaceChildren();
    suggestions.hidden = false;
    const empty = !turns.some((t) => t.thread === thread);
    const beginnings = ref
      ? [
          [
            "Prove this",
            "Write a proof of this statement, or say exactly what is missing.",
          ],
          [
            "Split it into steps",
            "Split this into lemmas and write them as statements, with what each uses.",
          ],
          [
            "Compute small cases",
            "Test this for small cases with a short program under code/ and say what it shows.",
          ],
        ]
      : [
          [
            "Sketch a route to the goal",
            "Sketch a route to the goal: write the statements it would need.",
          ],
        ];
    if (working()) {
      if (empty && canWork() && !$("question").value.trim())
        for (const [label, text] of beginnings)
          suggestions.append(btn(label, () => suggest(text)));
    } else if (empty && !unready() && !$("question").value.trim())
      for (const [label, text, role] of [
        [
          "Explain with an example",
          "Explain this with a small example.",
          "Research Partner",
        ],
        ["Look for a gap", "Where could this fail?", "Skeptic"],
        ["Plan a Lean proof", "Outline a Lean proof of this.", "Formalizer"],
      ])
        suggestions.append(
          btn(label, () => {
            $("role").value = role;
            suggest(text);
          }),
        );
    const send = $("send");
    send.classList.toggle("stop", !!busy);
    send.textContent = busy
      ? busy.thread === thread
        ? "Stop"
        : "Show the running reply"
      : "Send";
    send.disabled = submitting || unknown();
    delivery();
  }
  function suggest(text) {
    const q = $("question");
    resetPreview();
    q.value = text;
    drafts.set(thread, text);
    $("suggestions").hidden = true;
    q.focus();
  }
  function guardedOrigin(key) {
    guarded(async () => {
      await refresh();
      const t = turns.find((t) => t.id === key);
      if (t) {
        select(t.ref);
        openThread(t.thread, key);
      }
    })();
  }
  // Older answers came from other programs, which are not started any more.
  const who = (p) =>
    p.model ||
    { local: "the local model", codex: "Codex", claude: "Claude" }[
      p.provider
    ] ||
    p.provider;
  const day = (iso) =>
    new Date(iso).toLocaleDateString(undefined, {
      day: "numeric",
      month: "long",
    });
  let listing = false,
    onlyKept = false;
  function earlier(log) {
    const only = element("label", null, "only-kept");
    const box = element("input");
    box.type = "checkbox";
    box.checked = onlyKept;
    box.onchange = () => {
      onlyKept = box.checked;
      messages();
    };
    only.append(box, " Only those with a kept answer");
    log.append(only);
    const threads = new Map();
    for (const t of turns) {
      const row = threads.get(t.thread) || { first: t, kept: false, last: t };
      row.kept ||= !!t.saved;
      row.open ||= !!t.work?.open;
      row.last = t;
      threads.set(t.thread, row);
    }
    const rows = [...threads].reverse().filter(([, r]) => !onlyKept || r.kept);
    if (!rows.length)
      log.append(element("p", "No earlier conversations yet.", "meta"));
    for (const [key, r] of rows) {
      const item = btn("", () => {
        listing = false;
        openThread(key);
      });
      item.className = "past" + (key === thread ? " current" : "");
      item.append(
        element("strong", r.first.question.slice(0, 120)),
        element(
          "span",
          (r.first.ref ? title(r.first.ref) : "The whole project") +
            ", " +
            day(r.last.created) +
            (r.kept ? ", kept" : "") +
            (r.open ? ", waits for Keep or Discard" : ""),
        ),
      );
      log.append(item);
    }
  }
  function messages() {
    const log = $("messages"),
      atEnd = log.scrollTop + log.clientHeight >= log.scrollHeight - 60;
    const old = log.scrollTop;
    log.replaceChildren();
    nav();
    if (listing) return earlier(log);
    const list = turns.filter((t) => t.thread === thread);
    if (!list.length && answers.missing && !working() && !canWork())
      log.append(
        element("strong", "No model is chosen yet."),
        element("p", answers.missing, "meta"),
        ...openSettings(),
      );
    let before = null;
    for (const t of list) {
      // The statement is named where the conversation turns to it.
      if (t.ref && t.ref !== before?.ref)
        log.append(
          valid(t.ref)
            ? btn(title(t.ref), () => select(t.ref), null, "about")
            : element("small", t.ref, "about"),
        );
      before = t;
      if (t.quote) {
        const q = element("blockquote");
        q.append(prose(t.quote));
        log.append(q);
      }
      log.append(element("div", t.question, "message mine"));
      const row = element("div", null, "message");
      row.id = "turn-" + t.id;
      if (t.earlier && !t.work?.kept)
        row.append(
          element(
            "p",
            "About the project as it was on " +
              day(t.created) +
              ". It has changed since.",
            "earlier",
          ),
        );
      if (t.edges) {
        const graph = element("section", null, "chat-edges");
        graph.append(
          element(
            "strong",
            "What MathHarness records that " + t.edges.claim + " uses",
          ),
        );
        if (!t.edges.uses.length)
          graph.append(element("p", "Nothing recorded"));
        for (const ref of t.edges.uses)
          graph.append(
            valid(ref)
              ? btn(ref, () => select(ref), "paper")
              : element("span", ref),
          );
        for (const ref of t.edges.missing)
          graph.append(element("small", "Missing: " + ref));
        row.append(graph);
      }
      if (t.work) {
        row.append(...orders.parts(t, t.answer ? prose(t.answer) : null));
        if (!["complete", "running"].includes(t.state)) {
          const foot = element("div", null, "actions foot");
          foot.append(
            btn("Give the order again", () => {
              mode = "work";
              attach(t.ref);
              quote = t.quote;
              suggest(t.question);
              composer();
            }),
          );
          row.append(foot);
        }
        log.append(row);
        continue;
      }
      if (t.answer) row.append(prose(t.answer));
      const said = {
        running: t.answer
          ? who(t) + " is writing…"
          : "Starting " + who(t) + "…",
        cancelled: "Stopped.",
        truncated: "The reply was cut off at its length limit.",
        timeout: "No reply within 5 minutes.",
        interrupted: "The reply was interrupted when Math Factory closed.",
        failed:
          who(t) +
          " did not answer. " +
          (t.reason ||
            "Check in Settings that you are signed in, or shorten the question."),
      };
      const foot = element("div", null, "actions foot");
      if (["complete", "truncated"].includes(t.state))
        foot.append(
          element("span", "Draft by " + who(t) + ", not checked", "meta"),
        );
      if (said[t.state]) row.append(element("p", said[t.state], "meta"));
      if (["complete", "truncated"].includes(t.state)) {
        if (t.saved) foot.append(element("span", "Kept as a note", "meta"));
        else
          foot.append(
            btn(
              "Keep as a note",
              guarded(async () => {
                await request(t.id + "/save", {});
                await refresh();
              }),
            ),
          );
      }
      if (t.sources?.length) {
        const details = element("details", null, "chat-sources");
        details.append(element("summary", "What was sent"));
        for (const label of t.sources) details.append(element("div", label));
        foot.append(details);
      }
      if (!["complete", "running"].includes(t.state))
        foot.append(
          btn("Ask again", () => {
            attach(t.ref);
            quote = t.quote;
            $("role").value = t.role;
            suggest(t.question);
            composer();
          }),
        );
      row.append(foot);
      log.append(row);
    }
    log.scrollTop = atEnd ? log.scrollHeight : old;
  }
  let generation = 0;
  async function refresh() {
    clearTimeout(poll);
    const n = ++generation;
    const rows = await request("turns");
    if (n !== generation) return;
    const fingerprint = (rs) => JSON.stringify(rs.map((t) => [t.id, t.saved]));
    const changed = fingerprint(turns) !== fingerprint(rows);
    if (changed) window.workUI?.refresh();
    // Drawn again only when something is new, so that a button does not move
    // away under the pointer.
    const same = JSON.stringify(turns) === JSON.stringify(rows);
    turns = rows;
    if (changed) window.benchUI?.turnsChanged();
    busy = turns.find((t) => t.state === "running");
    if (!same) messages();
    nav();
    composer();
    if (busy) {
      if (busy.thread !== thread)
        notice(
          "A reply is running in another thread. Choose View active to open it.",
        );
      poll = setTimeout(guarded(refresh), 600);
    } else notice("");
  }
  function payload() {
    let role = $("role").value,
      key = ref;
    const question = $("question").value.trim();
    const match = question.match(/@(Skeptic|Formalizer)\b/i);
    if (match)
      role = match[1].toLowerCase() === "skeptic" ? "Skeptic" : "Formalizer";
    for (const m of question.matchAll(/@([a-z0-9-]+)/gi))
      if (valid(m[1])) key = m[1];
    return {
      thread,
      role,
      id: id(),
      project_context: $("project-context").checked,
      knowledge: !!key && $("personal-context").checked,
      question,
      ref: key,
      quote: key === ref ? quote : "",
    };
  }
  const review = $("prompt-review");
  let previewData,
    previewConsent,
    previewRequest = 0;
  function matchesDraft(data) {
    return (
      JSON.stringify({ ...payload(), id: data.id }) === JSON.stringify(data)
    );
  }
  function resetPreview() {
    previewRequest++;
    previewData = null;
    previewConsent = null;
    $("exact-body").replaceChildren();
    $("exact").open = false;
  }
  function dismissPreview() {
    resetPreview();
    review.hidden = true;
    $("parts").setAttribute("aria-expanded", "false");
    $("question").focus();
  }
  $("parts").onclick = () => {
    if (!review.hidden) return dismissPreview();
    review.hidden = false;
    $("parts").setAttribute("aria-expanded", "true");
  };
  $("exact").addEventListener("toggle", () => {
    if ($("exact").open && !previewData) preview();
  });
  $("question").addEventListener("input", resetPreview);
  // No model at all: say where to switch one on, instead of a failed reply.
  const unready = () => !answers.model;
  function delivery() {
    const box = $("compose").querySelector(".box");
    $("work-off").hidden = !(working() && canWork());
    if (working()) {
      box.hidden = !canWork();
      $("parts").hidden = true;
      $("delivery-text").textContent = canWork()
        ? "Works in a copy with " +
          work.model +
          ". What it reads goes there and may cost."
        : "";
      return;
    }
    box.hidden = unready();
    $("parts").hidden = unready();
    if (unready()) return void ($("delivery-text").textContent = "");
    const parts = ["your question"];
    if (ref) parts.push("this statement with its proof");
    if ($("project-context").checked) parts.push("passages of the project");
    if (ref && $("personal-context").checked) parts.push("your notes on it");
    const list =
      parts.slice(0, -1).join(", ") +
      (parts.length > 1 ? " and " : "") +
      parts.at(-1);
    $("delivery-text").textContent =
      "Goes to " + answers.model + " and may cost: " + list + ".";
  }
  for (const key of ["project-context", "personal-context"])
    $(key).addEventListener("change", () => {
      resetPreview();
      delivery();
    });
  $("chat").addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !review.hidden) {
      event.preventDefault();
      dismissPreview();
    }
  });
  async function showPreview(data) {
    // Only the exact text is fetched; the section stays as the reader left it.
    previewData = previewConsent = null;
    const sequence = ++previewRequest;
    const result = await request("preview", {
      ...data,
      question: data.question || "(your question)",
    });
    if (sequence !== previewRequest || !matchesDraft(data)) return;
    previewData = data;
    previewConsent = result.consent;
    const prompt = element("pre", result.prompt);
    prompt.tabIndex = 0;
    const list = element("details");
    list.append(
      element(
        "summary",
        result.sources.length +
          " passages and records, " +
          result.prompt.length +
          " characters. Before it stands: “" +
          result.system +
          "” pi adds the name of the model and of the empty folder it runs in.",
      ),
    );
    for (const source of result.sources)
      list.append(element("div", source, "meta"));
    $("exact-body").replaceChildren(list, prompt);
  }
  const preview = guarded(() => showPreview(payload()));
  const send = guarded(async () => {
    if (submitting || unknown()) return;
    if (busy) {
      if (busy.thread !== thread) {
        openThread(busy.thread);
        return;
      }
      await request(busy.id + "/cancel", {});
      notice("Stopping…");
      return;
    }
    const data = payload();
    if (!data.question) return;
    if (working()) return canWork() ? await give(data) : undefined;
    if (unready()) return notice(answers.missing);
    if (previewData && matchesDraft(previewData) && previewConsent) {
      await submit({ ...previewData, consent: previewConsent });
      return;
    }
    await submit(data);
  });
  // An order: the same conversation, but the work is done in the copy.
  async function give({ thread, id, question, ref: key, quote: marked }) {
    const startEpoch = epoch;
    submitting = true;
    composer();
    try {
      await request("orders", {
        thread,
        id,
        question,
        ref: key || null,
        quote: marked,
      });
      drafts.delete(thread);
      $("question").value = "";
      quote = "";
      await refresh();
      $("messages").scrollTop = $("messages").scrollHeight;
    } finally {
      if (startEpoch === epoch) {
        submitting = false;
        composer();
      }
    }
  }
  async function submit(data) {
    const startEpoch = epoch;
    submitting = true;
    composer();
    try {
      if (!data.consent) {
        const result = await request("preview", data);
        if (!matchesDraft(data)) return;
        data.consent = result.consent;
      }
      await request("turns", data);
      const { consent, ...sent } = data;
      if (matchesDraft(sent)) {
        drafts.delete(data.thread);
        $("personal-context").checked = false;
        $("question").value = "";
        quote = "";
        ref = data.ref;
        $("role").value = data.role;
        review.hidden = true;
        $("parts").setAttribute("aria-expanded", "false");
      }
      await refresh();
      $("messages").scrollTop = $("messages").scrollHeight;
    } finally {
      if (startEpoch === epoch) {
        submitting = false;
        composer();
      }
    }
  }
  $("send").onclick = send;
  $("question").onkeydown = (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      if (!busy) send();
    }
  };
})();
