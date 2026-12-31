"use strict";
// Orders to the Partner (ADR 0022): what it did, its questions, and the
// proposal with Keep and Discard. partner.js holds the conversation and hands
// over what is needed; nothing here sends anything to a model.
window.partnerOrders = ({ request, guarded, btn, element, redraw, kept }) => {
  const DID = {
    write: "Wrote",
    edit: "Changed",
    read: "Read",
    bash: "Ran",
    grep: "Searched for",
    find: "Looked for",
    ls: "Listed",
    literature: "Looked up",
  };
  // Folded parts stay as the reader left them when the page is drawn again.
  const unfolded = new Set();
  function fold(key, summary, ...content) {
    const box = element("details");
    box.open = unfolded.has(key);
    box.addEventListener("toggle", () =>
      box.open ? unfolded.add(key) : unfolded.delete(key),
    );
    const head = element("summary");
    head.append(...[summary].flat());
    box.append(head, ...content);
    return box;
  }
  const step = (s) =>
    (s.refused ? "Not done: " : "") +
    (DID[s.tool] || s.tool) +
    (s.what ? " " + s.what : "");

  function steps(t) {
    const list = element("ol", null, "order-steps");
    for (const s of t.work.steps) {
      const item = element("li", step(s), s.refused ? "refused" : null);
      if (s.said) item.append(element("small", s.said));
      list.append(item);
    }
    return fold(
      "steps " + t.id,
      "What it did, in " +
        t.work.steps.length +
        (t.work.steps.length === 1 ? " step" : " steps"),
      list,
    );
  }

  function question(t) {
    const card = element("section", null, "order-card");
    card.setAttribute("aria-label", "A question from the Partner");
    card.append(element("p", t.asks.title, "order-question"));
    const actions = element("div", null, "actions");
    t.asks.options.forEach((label, option) =>
      actions.append(
        btn(
          // pi runs anew for each order, so its session is this order.
          label.replace("in this session", "during this order"),
          guarded(async () => {
            await request("orders/answer", {
              turn: t.id,
              question: t.asks.id,
              option,
            });
            await redraw(true);
          }),
        ),
      ),
    );
    card.append(actions);
    return card;
  }

  const proposals = new Map();
  const refusal = new Map(); // why the last Keep was refused, by order
  function look(t) {
    const seen = proposals.get(t.thread);
    if (seen?.turn === t.id) return seen;
    const entry = { turn: t.id };
    proposals.set(t.thread, entry);
    request("proposal", { thread: t.thread }).then(
      (found) => {
        entry.found = found;
        redraw();
      },
      (error) => {
        if (error.name === "AbortError") return proposals.delete(t.thread);
        entry.error = error.message;
        redraw();
      },
    );
    return entry;
  }

  const SIGNS = { "+": "put-in", "-": "taken-out", " ": "", "…": "gap" };
  function change(t, c) {
    const name = element("span", c.title || c.path);
    const about = [c.kind, c.change, c.status && "MathHarness: " + c.status];
    if (c.group === "agent") about.push("tells agents how to work here");
    const note = element("small", about.filter(Boolean).join(", "));
    const content = [];
    if (c.title) content.push(element("small", c.path));
    if (c.lines) {
      const text = element("pre", null, "change-lines");
      text.tabIndex = 0;
      for (const [sign, line] of c.lines) {
        const row = element("span", sign + " " + line + "\n");
        if (SIGNS[sign]) row.className = SIGNS[sign];
        text.append(row);
      }
      content.push(text);
    } else
      content.push(
        element("p", "Not shown as text, " + c.size + " bytes.", "meta"),
      );
    return fold("change " + t.id + " " + c.path, [name, note], ...content);
  }

  function proposal(t) {
    const card = element("section", null, "order-card");
    card.setAttribute("aria-label", "What would change in your project");
    const { found, error } = look(t);
    if (error) {
      card.append(
        element("p", error),
        btn("Look again", () => {
          proposals.delete(t.thread);
          redraw();
        }),
      );
    } else if (!found) {
      card.append(element("p", "Reading what it changed…", "meta"));
      return card;
    } else if (!found.exists) return null;
    else {
      card.append(element("strong", "What would change in your project"));
      if (found.left_out.length)
        card.append(
          element(
            "p",
            "It did not see your changes that are not committed: " +
              found.left_out.join(", ") +
              ".",
            "meta",
          ),
        );
      if (found.moved)
        card.append(
          element(
            "p",
            "Your project has changed since the copy was made. Keep joins the two.",
            "meta",
          ),
        );
      if (found.checked)
        card.append(
          element(
            "p",
            (found.checked === 1
              ? "It ran one machine check in the copy. Its record is"
              : `It ran ${found.checked} machine checks in the copy. Their records are`) +
              " not kept: run the checks yourself after Keep, and they count.",
            "meta",
          ),
        );
      if (found.problem) card.append(element("p", found.problem, "refused"));
      for (const c of found.changes) card.append(change(t, c));
      if (found.refused.length) {
        card.append(element("strong", "This cannot be kept as it is"));
        const why = element("ul");
        for (const said of found.refused)
          why.append(element("li", said, "refused"));
        card.append(
          why,
          element(
            "p",
            "Tell the Partner to take that part back, or discard all of it.",
            "meta",
          ),
        );
      }
    }
    const said = element("p", refusal.get(t.id) || "", "refused");
    said.setAttribute("role", "alert");
    const decide = async (action, data) => {
      try {
        await request("proposal/" + action, { thread: t.thread, ...data });
      } catch (failure) {
        if (failure.name === "AbortError") return;
        // The copy may have changed: what is shown is read again.
        proposals.delete(t.thread);
        refusal.set(t.id, failure.message);
        return redraw();
      }
      refusal.delete(t.id);
      proposals.delete(t.thread);
      await redraw(true);
      if (action === "keep") kept();
    };
    const actions = element("div", null, "actions");
    if (found?.changes.length && !found.refused.length)
      actions.append(
        btn(
          "Keep",
          () => decide("keep", { seen: found.tree }),
          "check",
          "primary",
        ),
      );
    actions.append(
      btn("Discard", () => {
        if (
          confirm(
            "Delete the copy with everything the Partner wrote in this conversation?",
          )
        )
          decide("discard", {});
      }),
    );
    card.append(
      actions,
      element(
        "small",
        "Keep makes one commit in your name. It is not a signature: nothing is checked by it.",
      ),
      said,
    );
    return card;
  }

  function state(t) {
    const w = t.work;
    if (t.state === "running") {
      if (t.asks) return "It waits for your answer.";
      const last = w.steps.at(-1);
      return "Working…" + (last ? " " + step(last) : "");
    }
    const rest = w.open ? " What it had written so far is below." : "";
    return {
      cancelled: "Stopped." + rest,
      truncated: "The report was cut off at the model's length limit.",
      timeout:
        "Stopped after " +
        w.minutes +
        (w.minutes === 1 ? " minute." : " minutes.") +
        rest +
        " Tell it to go on, or give it more time in Settings.",
      interrupted: "Math Factory closed while it worked." + rest,
      failed: "It did not get through. " + (w.reason || "") + rest,
      complete: "Written by " + w.model + " with pi, not checked",
    }[t.state];
  }

  return {
    // The parts of a turn that is an order, in reading order.
    parts(t, answer) {
      const w = t.work;
      const rows = [];
      if (answer) rows.push(answer);
      rows.push(element("p", state(t), "meta"));
      if (w.steps.length && t.state !== "running") rows.push(steps(t));
      if (t.asks) rows.push(question(t));
      if (w.open) rows.push(proposal(t));
      if (w.kept)
        rows.push(
          element("p", "Kept as commit " + w.kept.slice(0, 10) + ".", "meta"),
        );
      if (w.discarded) rows.push(element("p", "Discarded.", "meta"));
      return rows.filter(Boolean);
    },
    forget() {
      proposals.clear();
      refusal.clear();
    },
  };
};
