# ADR 0020 — The Workbench: seven stages from problem to publication

Status: proposed on 18 December 2026. The owner agreed to the direction and to the sketch in `docs/prototypes/workbench/` the same day. It replaces the ranked guide planned as roadmap round R3. It builds on [ADR 0014](0014-research-graph.md) (the research graph) and [ADR 0017](0017-shared-records.md) (shared records). Steps W1 (18 December 2026), W2, W3, W4, W5a (19 December 2026) and W5b (20 December 2026) are built; see the amendments at the end.

## Context

Round R3 was to add a guide: a ranked list of next steps for the open project, produced by a rule table. A read-only trial on 18 December 2026 gave 2 or 3 steps on Erdős–Straus and on 5/n, and about 260 on a third, large project, 197 of them "formalize in Lean" or "compare the Lean with the words".

The owner rejected the approach: a mathematician needs "an intuitive work bench … which must not be overloaded with rules, questionable results etc." First priority is a transparent and helpful working process **from problem, to goal, to experiment, to results, to certificates, to reviews and then to publication**, supported by good UX and tools, and no over-management.

Today the same information is spread over many areas: Workspace, Work with Next, Mine and Agents, Artifacts, Reviews and the Graph. None of them shows where the work as a whole stands.

## Decision

### 1. A project opens in the Workbench

A bar at the top shows the seven stages: **Problem, Goal, Experiment, Results, Certificates, Reviews, Publication**. Each stage is marked **done**, **in progress** or **not yet**, with a count and one short line. One stage is open below the bar. It shows:

- the items of that stage;
- one item in detail;
- the stage's tools.

| Stage | Holds | Tools, where they exist |
| --- | --- | --- |
| Problem | `PROBLEM.md`: the question and what counts as an answer | open in editor, ask the Partner |
| Goal | the goal named in `mh.toml` and the statements its plan uses | open in editor, Show in Graph |
| Experiment | computations, open questions in the journal, attempts and Partner conversations: evidence and ideas, never a proof | open the code, start an attempt (where delegation exists), ask the Partner |
| Results | statements, whether they are proved, and on what they rest | open in editor, ask the Partner |
| Certificates | which statements a Lean proof checked, and whether a Lean definition was compared with the words | open the Lean |
| Reviews | reviews by people, with their source | as ADR 0017 builds them |
| Publication | a deposit or a venue's decision | as ADR 0017 and MG3 build them |

A tool appears only when it works. A button that does nothing is not shown.

### 2. Each statement has its own path

The path has six steps: **Stated, Proved, Lean, Matches words, Reviewed, Published**. Each step is the graph facet of the same name (`stated`, `proved` closed over dependencies, `certified`, `aligned`, `reviewed`, `published`) under `mf/graph-rules/1`, unchanged.

Next to the path are:

- why the statement stands where it does, in the facet's own reason;
- what it uses, and what uses it;
- its checks.

### 3. Few rules, in a versioned table

The rules live in a table `mf/workbench-rules/1`, next to the graph's (`graph/rules.py`). A change of content changes the version. The page shows each stage's rule in one sentence under **How is this decided?**.

**The state of a stage** is read from records that exist. Nothing is estimated.

| Stage | Done when | In progress when |
| --- | --- | --- |
| Problem | the mathematician accepted the problem as written (`mh problem accept`, which freezes it) | the text exists and is not yet accepted |
| Goal | `mh.toml` names a goal and the goal statement uses other statements | a goal is named without a plan |
| Experiment | never; experiments stay open | a computation, open question, attempt or conversation exists |
| Results | the goal is proved, closed over its dependencies | some statement on the plan is proved |
| Certificates | every statement on the plan has a passed Lean proof, and every Lean definition on it a comparison | some do |
| Reviews | a person's review of the goal is recorded with its source | a review of some statement is |
| Publication | a deposit or a venue decision is recorded | a write-up is recorded |

Reviews and Publication say **not yet** until Results is done, in one sentence. They are never locked.

**"Next here": at most one per stage, from a named source.**

| Rule | Stage | Shows | Source |
| --- | --- | --- | --- |
| N1 | Results | MathHarness's first suggestion, in its own words | `mh next` |
| N2 | Results | "Check again" for the statement nearest the goal, if a check failed or a statement changed after its check; it comes before N1 | facet values `failed`, `stale` |
| N3 | Certificates | the first statement on the plan that is proved without Lean, or a Lean definition without a comparison | facets `certified`, `aligned` |
| N4 | Experiment | an open question in the journal that waits for an answer | journal |
| N5 | Problem, Goal | what is missing: a problem text, its acceptance, a goal, a plan | `PROBLEM.md`, `mh status`, `mh.toml` |

Statements off the plan never produce a "Next here". They are listed in their stage, marked as off the plan, and never ranked.

There is **no list of tasks, no score, no confidence and nothing from a model**. The Partner explains a stage or a statement when asked. It never sets a state or a "Next here".

### 4. The Graph can be filtered by stage

The Graph gains one filter per stage, plus **Everything**. A filter:

- colours each node by that stage's state, for example under Certificates: checked by Lean, Lean not yet compared with the words, no Lean yet;
- dims what is not part of the stage;
- shows a legend that counts each state.

Each stage has **Show in Graph**, and each node **Open in the Workbench**. A solid line is a proof dependency. A dashed line is evidence, a source or a question, never a proof.

### 5. The menu

The menu has, in this order:

- **the project**, which opens **Projects**: the projects opened before, each with a small bar of its seven stages;
- **the Partner**;
- **Workbench, Graph, Files, History**;
- **Settings and Help**, at the bottom.

In the product edition, Workspace, Work (Next, Mine, Agents), Artifacts and Reviews no longer appear as areas:

- the Workspace's reader becomes the item detail;
- Work's personal notes and decisions appear next to the item they belong to;
- Next is replaced by the "Next here" of each stage;
- Agents becomes part of Experiment;
- Artifacts become Results and Certificates;
- Reviews becomes the Reviews and Publication stages.

The development edition keeps the old areas until the Workbench has replaced them. Addresses to old areas lead to the matching stage.

### 6. No record moves

The Workbench is a view on records that already exist. The Graph stays a projection that is computed afresh (ADR 0014).

| Records | Kept in |
| --- | --- |
| statements, proofs, Lean, code, checks, journal | the project repository, written by `mh` |
| personal notes, decisions, saved Partner replies | `partner.sqlite` in the data folder, per project |
| attempts, admitted computations | `agents.sqlite`, `agent-evidence.sqlite`; today only in the development setup |
| review requests, reports, attestations, deposits, decisions | `registry.sqlite` in the development setup; signed files in `.mathfactory/`, which are read today and will be written by ADR 0017 steps 2 and 3 |

## Consequences

- One place shows where the work stands, and the way through it is the same for every project.
- For a project opened with `mathfactory open`:
  - Reviews and Publication stay empty until writing shared records is built (ADR 0017, steps 2 and 3);
  - Experiment shows no attempts until delegation works on any repository (ADR 0016, step B).

  The page says so in one sentence and offers nothing it cannot do.
- On a large project, a stage lists many items. They are grouped by state and plan, and the list can be searched. Nothing is ranked.
- The earlier R3 rule list is not adopted. It is kept in the sketch's `RULES.md` for reference.
- The product edition gets smaller: four research places instead of eight.

## Build steps

Each step ends in a pull request. The next starts when the owner says so.

1. **W1 — Stage states, headless.**
   - The rule table `mf/workbench-rules/1` and a function that derives the seven stage states, the "Next here" items and the item lists from the graph, `mh next` and the journal.
   - `GET /api/projects/{id}/workbench`.
   - Tests on Erdős–Straus, 5/n, the synthetic project, and an empty project.
2. **W2 — The Workbench area.**
   - The stage bar, the stage panel, the item detail with its path, and How is this decided?
   - The tools that exist today: open in editor, the Partner on the item, Show in Graph.
   - A project opens in the Workbench.
   - Browser and window tests.
3. **W3 — Graph and Projects.**
   - The stage filters with legend and counts, and Open in the Workbench.
   - The stage bar on each project in Projects.
4. **W4 — The menu, and saying it.**
   - The product menu as in section 5, with the old addresses redirected.
   - Help explains the seven stages.
   - The guides rewritten around the Workbench.
   - The owner checks a large project before the old areas leave the product edition.
5. **W5a — An action in every stage, through MathHarness.** Added on 19 December 2026; see the amendment *W5a as built*.
6. **W5b — Reviews and Publication recorded.** ADR 0017 step 2 as forms in the Workbench: *Record a review you received* and *Record a posting or a journal decision*, each previewed and written into `.mathfactory/records/`, committed and signed by the user. See the amendment *W5b as built*.

## Amendment of 18 December 2026: W1 as built

- **The Problem stage reads a record.** Done means MathHarness reports the problem as accepted (`problem_frozen`, set by `mh problem accept`). Searching the text for a heading such as "What would count as an answer" would depend on a template; acceptance is the mathematician's own record.
- **Where it lives.** The rule table is `src/mathfactory/workbench/rules.py` (`mf/workbench-rules/1`). The derivation is in `src/mathfactory/workbench/__init__.py`. `GET /api/projects/{id}/workbench` serves it in `mathfactory open` and in the Partner app, from the same sources as the graph, read-only and rebuilt per request.
- **What a stage holds.**
  - Each stage has its state, a count, an optional line, its rule, at most one "Next here", and its items.
  - Each item is grouped, marked on or off the plan, and has its distance from the goal.
  - A statement's item carries its path. For Proved, the path gives both the statement's own value and the value over everything it uses, so a page can show "its own proof stands; it rests on …".
- **The counts are the graph's.** "8 of 10 proved" and "8 of 11 in Lean" are the problem node's facet counts over the route.
- **Not yet in Experiment:** Partner conversations. They are kept per project in `partner.sqlite` and are added in W2, where the page already reads them.
- **Tried read-only** on Erdős–Straus, 5/n and a third, large project.
  - The first two show: Problem and Goal done; Experiment, Results and Certificates in progress; Reviews and Publication not yet.
  - "Next here" is MathHarness's suggestion under Results, the open journal question under Experiment, and the nearest statement without Lean under Certificates.

## Amendment of 19 December 2026: W2 as built

- **The area.** `static/workbench.js` draws the bar, the open stage and one item; `static/workbench-model.js` groups, marks and addresses what the server sends and decides nothing. A row's mark and the path's steps come from the item's path only.
- **Where it opens.** At launch without an address, on a project switch and on opening a project by its folder. An address wins. It opens on the first stage in progress (else the last one done) and in a stage on its Next here (else the first item).
- **Tools.** Only those that exist: Ask the Partner about this, Read in Workspace, Show in Graph, Open in Files, and in the window Open in editor. Stage tools of the sketch that do not exist yet (start an attempt, run Lean, record a comparison, a review or a deposit) are not shown.
- **Partner conversations** are listed under Experiment, one per thread, from the Partner's own turns in the page; they open beside the Workbench. The server's Experiment count does not include them.
- **Back in the Workspace** the Partner talks about the statement read there, also after another area detached it.
- **Offline.** The frozen viewer carries the Workbench, derived when it is built from the same sources as its graph.
- **Not in W2:** the Graph's stage filters and the stage bar in Projects (W3); the menu without Workspace and Work (W4).

## Amendment of 19 December 2026: W3 as built

- **The filter fills with the graph's own values.** A stage gives each of its statements the value of its group (proved, checked by Lean: established; rests on something open, partly, Lean not compared: partial; open, no Lean yet: missing; check again: failed), and the cockpit fills the card as it fills a facet. A group without its own value (the plan, a computation) takes the value of the row's mark in the Workbench. What is not in the stage is not applicable and dimmed. Questions and attempts are not statements and only counted in the legend.
- **A stage replaces the lens** until Everything. The legend's counts are the Workbench's groups. The list twin gains a Stage column.
- **Both ways.** Show in Graph on a stage or an item opens the graph filtered by that stage; Open in the Workbench on a statement opens it in the stage of the filter, else in Results, Certificates, Goal, Experiment, Reviews or Publication, the first that lists it.
- **Projects** shows each open project's stages as seven dots, with their states spoken.
- **The graph needs the Workbench only for the filters.** If its stages cannot be read, the graph opens without them.

## Amendment of 19 December 2026: W4 as built

The owner found the menu's three "work" places (Workbench, Workspace, Work) hard to tell apart, and Artifacts and Reviews of no use to a mathematician: an attempt was shown by its hash, its id and a shell command. On 19 December 2026 the owner asked for W4 as proposed: the menu reduced to seven entries, Artifacts and Reviews folded into the Workbench, and the record of a run behind a closed line. The check on a large project named in step 4 was not made before; the owner can still make it, and the old pages are still reachable (below).

- **One menu in every launcher.** Workbench, Graph, Files, History; Projects, Settings, Help (Settings only in `mathfactory open`). Section 5 kept the old areas in the development edition; that is replaced: the development launchers have the same menu, and their registry views are stage tools.
- **Nothing became unreachable.** The old pages stay, reached from the Workbench, and the menu keeps the Workbench lit while one is open:
  - the reader (formerly Workspace) by **Read in full** on an item; its address `#/project/workspace/ref` is unchanged;
  - your notes and decisions (formerly Work) beside their statement, under **Your notes and decisions**, from the records of ADR 0011; **Keep a note on this** starts one. The list itself is titled *Your notes and decisions*, with the parts Suggested, Your notes and, in development, Attempts;
  - in development: **All attempts** under Experiment (formerly Agents), **Computations and checks** under Results (formerly Artifacts), **Review desk** under Reviews (formerly Reviews). A tool appears only where its page is offered.
- **Old addresses.** An address to Next, Agents, Artifacts or Reviews where that page is not offered opens its stage: Results, Experiment, Results, Reviews (`address.replaced`). An unknown area still opens the reader.
- **A run in a sentence.** `benchModel.attemptWords` says what an attempt did and what came out, for example *A computer search found positive integers x, y, z with 4/n = 1/x + 1/y + 1/z for every n from 2 to 200: 199 cases. A separate checker confirmed each one. This is evidence up to 200, not a proof.* It says *confirmed* only with the verifier's report, and calls a model's output a draft, never a proof. The program, ids, commit, hashes and the command for the full output are under a closed **How this was produced**. The same sentence replaces the hash-first blocks in the reader, the attempt queue and Computations and checks. Experiment lists attempts by plain titles (*Computer search*, *Proof outline by a model*) and plain states (*confirmed by the checker*, *not yet checked*); review requests as *Review requested (channel)*.
- **The word "Work" left the page** where it named a place: *Add to Work* is *Keep a note*, *Related work* is *Your notes*, History's filter *Mine* is *Your notes*. The footer's count of pending work items is gone: no task list.
- **Help** explains the seven stages and the path, then the menu. The window's View menu is Workbench, Graph, Files, History (Ctrl+1 to 4); opening a folder lands in the Workbench.
- **The guides** are rewritten around the Workbench: first steps, the glossary, the window, notes and the Partner, and the development views.

## Amendment of 19 December 2026: W5a as built

After W4 the owner found that no stage let them act: every stage offered the same tools (the Partner, Read in full, Graph, Files, the editor), and Reviews could not be done inside Math Factory at all. MathHarness already has a command for each step. On 19 December 2026 the owner decided:

1. Math Factory may run MathHarness commands that change the project, on the user's click and after a confirmation. The record is MathHarness's, so it appears in History.
2. The machine checks (`mh verify`) run on demand, in any project opened; there is no separate trust setting. The confirmation says that the project's own code runs on this computer.
3. A blind review by an agent (`mh review --via claude|codex`) is offered, with a confirmation of its own that it may cost money.
4. W5a first, then W5b.

This replaces "Nothing here … writes" for the Workbench's page: the derivation (`/workbench`) stays read-only; the actions are separate routes.

- **What is offered where** (`static/actions-model.js`):

  | Stage | On the stage | On an item |
  |---|---|---|
  | Problem | Accept the problem (`mh problem accept`), while not accepted | |
  | Goal | New statement (`mh new`) | |
  | Experiment | Record a dead end, Record a decision (`mh log`) | a question: Answer (`mh answer`); a computation: Run this computation (`mh verify`) |
  | Results | Run all machine checks (`mh verify`) | Sign or reject (`mh sign`, with *correct*, *gap* or *false*), Check again (`mh verify`), Ask an agent to review (`mh review --via`), Record a dead end |
  | Certificates | Run all machine checks | Build its Lean proof (`mh verify`) |
  | Reviews | Review packet (`mh packet`), for a chosen statement | Review packet |
  | Publication | Write the paper skeleton (`mh paper`) | |

  The Problem stage's Next here *Accept the problem as written* opens its action.
- **Form, preview, confirmation.** A form asks for what the command needs. The server checks it against the project as it stands (a known statement, an open question, a new id, one-line titles) and answers with a sentence, the exact command and what it writes. Nothing runs before **Run**. A command that may cost needs its own tick.
- **Fixed commands, no shell** (`src/mathfactory/actions.py`). Each action builds one argument list for the trusted `mh` executable; the page never sends a command. Free text is passed after `--` or as `--option=value`, so it cannot become an option. A decision's longer text goes on standard input.
- **One command at a time per project**, so there are no concurrent writers. It runs in the background with its output shown as it comes, and **Stop** ends it with the processes it started. The Workbench shows *Running: …* while it runs. When it ends, the project is read again, and **Open History** shows the new journal entry or check.
- **Nothing is committed.** MathHarness writes into `PROBLEM.md`, `mh.toml`, `blueprint/`, `journal/`, `checks/` or `paper/`; committing stays the user's. `mh sign` and `mh answer` record the Git name (`human:<name>`), not an address.
- **Only behind the private link** of `mathfactory open`, with or without the Partner. Not in `./launch.sh`, whose examples are fixed versions that the tests read, and not in the frozen viewer. Where the actions are offered the sidebar says *Local*, not *Local · Read only*.
- **Not in W5a:** recording a review by a person or a publication (W5b); starting computer runs or delegation from the product (ADR 0016, step B); comparing the Lean statement with the words as its own action (a signature or a review covers it).

## Amendment of 20 December 2026: W5b as built

- **Three forms.** Reviews has *Record a review*; Publication has *Record a posting* and *Record a journal decision*. They are offered on the stage, for the goal first, and on a statement. They write `assessment` records of [ADR 0017](0017-shared-records.md) with the dimensions `expert_review`, `dissemination` and `journal`; the table from the form's answers to the recorded outcome is `FORMS` in `src/mathfactory/records.py`.
- **The preview is in words, the exact file behind a closed line.** Confirming sends back its time and its SHA-256. The server builds the record again and refuses if the project changed in between, so the bytes written are the bytes shown.
- **One new file, nothing else.** It is created exclusively in `.mathfactory/records/`, never through a link, only in the project's own repository, and not while a MathHarness command runs. Math Factory does not write `allowed_signers`, commit or sign. After writing, the page shows the commands for the user's own terminal, including the first list of signers where there is none.
- **No verdict is filled in**, and the reviewer's independence starts at *I do not know*. An e-mail address is refused in every field. The handle offered comes from `allowed_signers` or the Git name, never from the Git address.
- **A record is listed from the moment it is written**, under *Not counting yet* until its author's signed commit. History lists records too, under *Reviews and publication*.
- **Update and withdraw** write a newer record that replaces the old one, by the same author, for the same statements.
- **The Workbench's rules are `mf/workbench-rules/2`:**
  - Publication is done when every goal has a posting or an acceptance. Its rule said so before, but the graph keeps such a facet at *partial* until a Publication record exists (`graph/rules.py`, unchanged), so the stage could never be done.
  - A refusal by a journal no longer counts as *published*, and no longer asks to *check again* under Results. A review that found the statement wrong still does.
- **Not in W5b:** the command `mathfactory record`; review requests, releases, attestations and novelty; naming several statements in one record.

**Addition of 20 December 2026.** The owner decided: *any kind of making public is publication.* The rule already counted one posting as enough. The words follow it: *Record a posting* is now **Record a publication**, with arXiv, a public repository or a web page as examples, and the rule table is `mf/workbench-rules/3`. The recorded bytes (`dissemination`, `reported`) are unchanged.

**Addition of 20 December 2026 (R4b).** `mf/workbench-rules/4`: the template `mh init` writes, headings and hints only, is not a written problem; and a goal that `mh.toml` names but nobody stated is *not stated yet*, with the file to write. Found by using the program as a newcomer.
