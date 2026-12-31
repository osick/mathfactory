# ADR 0022 — The Partner works in the project

Status: **accepted** by the owner on 23 December 2026, with the answers at the end. Proposed on 20 December 2026, rewritten on 22 December after the owner chose the engine: the working agent is [pi](https://github.com/earendil-works/pi) with a small package, in the terminal first and behind the Partner afterwards. The package exists as a first version (`pi-math/`). The window drives it since 23 December 2026, for one order at a time ([as built](#as-built-in-the-window-23-december-2026)). It reverses part of ADR 0009 and ADR 0016.

*Since 24 December 2026 [ADR 0025](0025-pi-everywhere.md) replaces two points: the direct connections to Codex and Claude (decision 5 at the end) are removed, and one further extension, for a Claude plan, can be switched on.*

## Context

The owner, on 20 December 2026: it is like coding with AI. The AI writes everything and explains it; the human, here the mathematician, manages, defines the goals, reviews the process and takes responsibility for the final outcome. This is what Math Factory has to support. And: the Partner must be able to produce statements.

Today it cannot. Statements, proofs, computations, Lean and the paper are written outside Math Factory, in an editor or by an agent program in a terminal (the research process). The Partner talks and writes nothing (ADR 0009, ADR 0013); the guide says so.

MathHarness already describes this way of working, for an agent program started in the project folder:

- `mh-new`: interview the mathematician, write `PROBLEM.md` in their words, lay out a first route (goal, definitions, known results, three to seven open statements, the crux), try to kill it on small cases.
- `mh-work`: choose the crux, refute before proving, prove (several `mh-prover` attempts), have a fresh referee check it, repair, record dead ends, commit.
- `mh-lean`, `mh-paper`, `mh-scout`, `mh-referee`: Lean, the paper, the literature, the blind review.
- Fixed rules (the project's `AGENTS.md`): `PROBLEM.md` and `checks/` are not the agent's to change; a status comes from `mh`, never from a claim; `mh sign`, `mh answer` and `mh problem accept` are the mathematician's word.

So the method exists. What is missing is the place where the mathematician leads it without a terminal.

Building that place by hand means building an agent program's plumbing: connections to several model providers, tools that read, write and run, sessions that continue, stopping, and questions to the person. The owner, on 21 December 2026, saw that this would take very long to get stable, and asked whether a mature open harness could carry it. pi is one: MIT, with a mode in which another program drives it over lines of JSON, sessions on disk, and extensions that can refuse a tool call before it runs. A trial on 21 December showed that it can do what this decision needs, and on 22 December the owner chose it.

## Decision

**The Partner becomes the agent that does the work, and Math Factory the place where the mathematician leads it.** Talking stays as it is; when asked to do something, the Partner does it in the project, explains it, and leaves it for the mathematician to keep or discard.

**The agent is pi with one package, pi.math** (a working name). The same package serves two places:

- **the terminal, first:** the mathematician starts `pi` in the project and gives orders there, as when coding with an agent;
- **the window, afterwards:** Math Factory starts pi behind the Partner and drives it. pi is never seen; the mathematician sees the Partner, the proposal and the Workbench.

Three programs, each with one task: **MathHarness** holds the method, the rules and every status. **pi** talks to the models and runs the tools. **Math Factory** shows the mathematics and records the mathematician's decisions.

### 1. Who does what

| | The Partner (an agent program) | The mathematician |
| --- | --- | --- |
| Problem | interviews, drafts `PROBLEM.md` in their words | corrects it, **accepts** it |
| Goal | proposes the goal and a route of statements, names the crux | changes the route, **keeps** it |
| Experiment | writes and runs computations, tries strategies, finds the literature, records dead ends | sets the direction, answers its questions |
| Results | writes statements and proofs, has each refereed blind, repairs | reads, **signs or rejects** |
| Certificates | formalizes in Lean until the build passes | decides what is worth formalizing |
| Reviews | prepares the packet | sends it to people, **records** their reviews |
| Publication | drafts the paper from the blueprint | makes it theirs, **submits and publishes** |

The words in bold stay with the mathematician only: accepting the problem, keeping a change, signing, answering, sending, publishing. Everything else the Partner may do.

### 2. One box, as now

There are no new buttons per statement. The mathematician writes in the Partner what they want: *"Set up the problem"*, *"Prove the step lemma"*, *"Find out what is known about Mordell's classes"*, *"Formalize the reduction"*, *"Work on the crux for an hour"*. Mathematical talk and work orders go into the same box. The three ways to begin of an empty conversation become the next useful orders for the open stage (for an unaccepted problem: *Set up the problem with me*).

### 3. In the window, each order ends in a proposal

In the terminal the agent works in the project folder itself, and Git is what the mathematician reviews and undoes with, as when coding with an agent. In the window the Partner works in a **copy of the project**: a Git worktree on a branch of its own, made from the version the mathematician has (built as a separate clone, see below). It commits there, as MathHarness tells it to. The mathematician's own folder is never written while it works; that keeps the rule of one writer per working copy.

When it stops, the conversation shows its explanation and a **proposal**:

```
Proposed: 2 new statements, 1 proof, 1 computation
  + The sum of the first n odd numbers is n²   theorem · plan → proof written
  + From one square to the next                lemma · proof written
  + Every n up to 1000 checked                 computation · ran, passed
  Referee (Codex, blind): pass on both
  [Show the changes]  [Keep]  [Discard]
```

- **Show the changes**: per statement, its text before and after, rendered with its formulas; other files as a diff.
- **Keep** brings the branch into the mathematician's branch as one commit (or the agent's commits, to be decided), authored by the mathematician with a trailer naming the agent program and model. If their branch moved meanwhile, Keep rebases; a conflict is shown and nothing is kept.
- **Discard** removes the branch. Nothing of it remains in the project; the conversation remains.
- Saying what to change is the next order in the same conversation; it continues on the same branch.

Nothing the Partner wrote counts in the Workbench until it is kept. After Keep, MathHarness computes every status as before: a statement written by the Partner is *stated*, and a proof is *claimed* until a referee passes it and the mathematician signs it.

### 4. The mathematician's word stays theirs

An agent must not sign, answer or accept in the mathematician's name. The package enforces this for every model, in two ways that do not depend on each other:

- Before every write and every command it asks `mh hook`, the rules MathHarness ships for Claude Code. What MathHarness would put to the person there (a signature, an answer, accepting the problem) is refused here, and what it denies (`checks/`, an accepted `PROBLEM.md`, its fingerprint) is denied.
- The agent's shell runs with `MH_HEADLESS`, so `mh` itself refuses those commands, also when they come wrapped in a script.

This stops the plain attempts. It does not stop a program the person allowed to run: such a program acts with the person's rights, also towards MathHarness. Only a sandbox closes that; since 25 December 2026 there is one ([ADR 0026](0026-sandbox.md)). What was signed, and when, stays visible in the project's history, and in the window the check at Keep sees it.

The rules are not copied into the package, so they stay MathHarness's. In the terminal the mathematician gives their word by typing the command themselves (`!mh sign step`); in the window, with the Workbench's buttons, as today. At Keep, Math Factory checks once more: a proposal that contains a person's signature, an answer or an acceptance is refused, with the reason. A blind review by an agent is allowed; it is recorded as the agent's.

pi asks for no permission by itself. The package adds the questions: a program off a short list, anything that reaches outside the project, every change of `mh.toml`, `mh verify` (which runs the commands written in the statements) and `mh review --via` (which sends a statement to another provider) are put to the person, and refused when nobody is there.

### 5. What the mathematician is told before it works

Working is not talking. The line under the box says it plainly, for example: *"Works in a copy of the project with Codex: reads every file, runs Python and Lean; at most 10 minutes and 2 dollars."* The first order of a conversation asks for confirmation once, with the limits, which can be changed there. A running order can be stopped at any time; what was committed until then is shown as a proposal.

Python and Lean run code that the agent wrote, without an operating-system sandbox, as when coding with an AI agent. The package's questions keep a session in order; they are not a sandbox, and a program that was allowed can do what the account can. This is said in the guide and in the security note. Working stays off until switched on in Settings, per project.

### 6. The conversation continues

Each order continues the same session of pi, which keeps it on disk, so *"now the other case"* is understood, also after the window was closed. The blind referee is always a fresh session of another program and never resumed: pi has no sub-agents, so MathHarness's method uses `mh review <id> --via <program>`.

### 7. Who wrote what is recorded

A kept change names the agent program and model in its commit, and the Partner's conversation stays in the data folder. When the work is published, Math Factory can say which statements and proofs an agent wrote, and who signed them. Taking responsibility is the signature; it is never implied by keeping.

### 8. Longer work

*"Work on the crux for two hours"* runs several cycles on the same branch, each one an order, within the time and money given, and stops at a blocking question. That is what `mh run` does in a terminal, and it can start pi (`mh run --host pi`). The proposal grows with each cycle, and it can be kept part by part.

## The engine: pi, and why

**What pi brings**, so that it need not be built here: connections to the model providers and to any address that speaks the OpenAI or the Anthropic format; the tools to read, write and run; sessions; stopping; a mode for the terminal and a mode in which another program drives it; extensions.

**What the package adds** (`pi-math/`, about 600 lines): the rules of section 4, the project's method files (`.claude/skills/`) offered as skills, and `mh brief` at the start of a session. MathHarness is not changed: it can also start pi itself for unattended work, through a `[hosts.pi]` entry in `mh.toml`.

**What is tried and what is only read.**

| | |
| --- | --- |
| Tried, with a scripted stand-in for a model (37 tests on 22 December 2026, twelve of them with pi 1.10.0 itself) | An order writes a statement and `mh check` passes. A signature is refused, also wrapped in `sh -c` or in a plain Python program. `checks/` and the accepted question are closed, and a change of `mh.toml` cannot alter whether the question counts as accepted. An unlisted command is put to the driving program and its answer holds. A second process continues the session. The mathematician's own `!mh problem accept` is recorded. With nobody there, what would be asked is refused. `mh run --host pi` works. |
| Tried by hand | pi's terminal with the package: order, question, refusal, the mathematician's own signature. |
| Read in pi's documentation | Signing in. Codex models on a ChatGPT plan. Claude by API key, or by signing in with a Claude account, which pi itself says is billed per token and not from the plan. Open Math OS's models, which pi.math has offered as a provider of its own since 23 December 2026 ([ADR 0021](0021-open-math-os.md)). |
| Read in the code of three extensions | Claude on a Claude plan, through the real Claude Code started for each request (`claude -p`), with pi carrying out every step. |

**Models.** According to pi's documentation, Codex works in pi on a ChatGPT plan. For Claude there are three ways, none of them tried:

- **pi's own sign-in with a Claude account.** pi 1.10.0 offers it and warns that such use "draws from extra usage and is billed per token, not your Claude plan limits".
- **An API key**, paid per token.
- **An extension that starts the real Claude Code** (`claude -p`) for each request. That is what MathHarness does for `mh run --host claude`, with one difference: here Claude Code only talks to the model. Its own tools are switched off, pi's tools are shown to it as a list, and what Claude asks for is handed back to pi, which carries it out. So the rules of section 4 hold as they are. Claude Code's own rules and hooks do not guard these steps; only the package does.

Three such extensions were read on 22 December 2026, all under the MIT licence. None of them is exactly what MathHarness does, which is to start Claude Code as it is and let it work:

| Extension | How it reaches Claude | To know |
| --- | --- | --- |
| [`pi-claude-code`](https://github.com/earendil-works/pi-claude-code), by pi's authors | `claude -p`, started without the person's or the project's Claude Code settings. Each request passes through a small program of the extension on the same computer, which rewrites it so that pi's history is what is sent, and passes the sign-in along. | Marked experimental, changed that day. Installed from GitHub; the npm package of the same name is something else. When a request has been charged to usage credits and not to the plan, it stops, unless that is allowed. |
| `pi-claude-bridge` | Anthropic's Agent SDK, which starts Claude Code. Nothing is rewritten on the way. | In use and maintained (December 2026). The person's own Claude Code hooks (`~/.claude/settings.json`) run inside pi. Its author says it does not always fit packages that change pi's instructions during a session; this package adds the same text each time. |
| `pi-claude-code-provider` | `claude -p`, started without those settings and with hooks off. Nothing is rewritten on the way. | No longer maintained since October 2026; last checked against Claude Code 2.1.283 and pi 0.87.1, older than what this work used (2.1.355 and 1.10.0). |

What Anthropic says: its [help page](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan), dated 30 October 2026, says that `claude -p` and the Agent SDK, used with a plan's sign-in, count against the plan's limits. A change announced in May 2026, which would have billed them separately, was paused on 15 June 2026; it can come back. One extension reports that in October 2026 Anthropic answered requests carrying pi's own instructions with "Third-party apps now draw from your extra usage". Its [terms for Claude Code](https://code.claude.com/docs/en/legal-and-compliance) keep the sign-in of a plan for Anthropic's own applications, and allow signing in to the unchanged Claude Code with one's own plan. A package that passes a plan's sign-in off as Claude Code is excluded by those terms; none is used.

So Claude on a plan can work in pi like Codex, as long as Anthropic leaves `claude -p` on the plan. Whether it does today, and with which of the three, is seen only by trying; which of them fits Anthropic's terms is for the person whose plan it is to judge. The referee stays as the method wants it: another model family in a fresh session, through `mh review --via`.

**The cost of the dependency.** pi needs Node.js 22.19 or newer and brings about 120 packages (170 MB installed). Its version is pinned; a new one is taken after the package's tests pass with it. pi changes fast, and this decision rests on its extension events and its driving mode staying as they are. If pi went away, the rules would still be MathHarness's, and the package is small enough to write again for another agent program.

**Not a fork.** Everything needed fits in a package, so pi's own updates keep arriving. The name "pi.math" is the owner's wish. Whether it may be used is settled before anything is published under it.

**Considered and set aside:** starting Claude Code or Codex through a new `mh work` in MathHarness (it changes MathHarness and gives no questions to the person, no common sessions, no other models), and Math Factory starting those programs itself (it repeats MathHarness's lists and builds the plumbing above by hand).

## What it changes

- **ADR 0009 and 0013:** the Partner may now change the project, but only through a proposal that the mathematician keeps. Talking is unchanged. The context policy of ADR 0013 holds for talking; a working agent reads the project itself.
- **ADR 0016, step B** (delegation on any repository through the built-in worker) is replaced: the work is done by the agent program. The built-in worker stays for the pinned examples of the development setup.
- **ADR 0021:** its step 2 planned a module of Math Factory's own that sends one text to Open Math OS's model address, without tools. Instead pi.math registers the platform as a provider in pi and fetches its list of models itself, and an Open Math model can be the working Partner, because pi runs the tools on this computer. Built on 23 December 2026. The platform's own agent, which sees only the prompt, stays a blind referee through MathHarness.
- **ADR 0019** (Settings and providers) stores no secret, and still stores none. But pi keeps its sign-ins and keys in a file of its own (`auth.json` in its folder), so a file with secrets now exists on the computer that Math Factory starts a program with. Settings then has to say which models pi can reach, and where pi keeps its sign-ins.
- **AGENTS.md** asks for proven components and no agent framework of our own. This decision follows it: the agent program is taken, not built.
- **The guide** loses the sentence *"The Partner cannot run a program or write into your project"* once this is built.
- **AGENTS.md** says not to write a purported author-owned proof for the author. Under this decision the agent writes; what makes it honest is the record of section 7 and the mathematician's signature. The owner had the rule reworded on 23 December 2026 (below).

## Walked through: from an empty folder to a signed result

With the small example of the guide, *the sum of the first n odd numbers*:

1. **Projects → New project**, a name and a folder. Math Factory runs `mh init` (if the last question below is answered with yes) and opens the Workbench at Problem.
2. In the Partner: *"I want to know what 1 + 3 + … + (2n−1) is."* It asks what would count as an answer; the mathematician says *a closed formula with a proof*. Proposal: `PROBLEM.md`. **Keep**, then **Accept the problem**.
3. *"Plan a route."* It proposes the goal *the sum is n²*, one lemma *from one square to the next*, and a computation up to 1000; it says the lemma is the crux, and that the computation is evidence only. Proposal: three statements with plans. The mathematician renames one, **Keep**.
4. *"Prove them."* It checks small cases first, writes both proofs, runs the computation, and has Codex referee both blind. Proposal with the referee's verdicts. **Show the changes**, read, **Keep**.
5. In the Workbench, Results: the mathematician reads each proof and **signs**. The route is solid.
6. *"Formalize the lemma in Lean."* The build passes. **Keep.** Certificates shows it.
7. *"Draft the paper."* Proposal: `paper/main.tex`. The mathematician rewrites the introduction themselves, **Keep**, and later records the posting.

No terminal and no editor; every status from MathHarness; every decision the mathematician's.

## Steps

1. **Done, first version:** the package for the terminal, with its tests.
2. **The owner tries it with a real model** in a terminal, on a practice project.
3. Left out: the click dummy. The owner approved the design as a text.
4. **Done on 23 December 2026:** the window drives pi, with the copy of the project, Keep and Discard and the check at Keep, for one order at a time.
5. The next useful orders per stage; longer work (section 8).
6. Creating a project and bringing in earlier work in the program.

## As built in the window, 23 December 2026

The design, which is kept privately, was approved by the owner. Where it differs from the text above, this section holds.

- **A separate copy, not a worktree.** Section 3 planned a Git worktree. A worktree shares its Git data with the project, so a Git command of the agent could move the project's branches or change its settings. The copy is a clone of its own in the data folder, one per conversation, made from the last commit. Uncommitted changes are not in it, and the page says so.
- **The agent does not commit.** What counts is what the files in the copy say. Math Factory reads them with a Git index of its own, so the copy's Git settings and hooks play no part.
- **Keep** makes one commit in the person's Git name, with the trailers `Written-with:` and `Model:` and the sentence that keeping is not a signature. If the project has moved, the two are merged. Nothing is kept when they conflict, when the same files have uncommitted changes, when the proposal contains a signature, an answer or an acceptance, when it changes or removes a check record, or when it contains a link or a repository of its own.
- **No sandbox, no Lean, no longer work.** *(Until 25 December 2026: since then there is a sandbox, and Lean works in the copy, [ADR 0026](0026-sandbox.md).)* Lean's built libraries are not in the copy. An order has a time limit, 10 minutes unless changed in Settings. There is no limit in money.
- **Only pi.math is loaded.** The person's other pi extensions are not, so the three extensions for Claude on a plan do not work from the window. They could add tools that the rules do not see.
- **The blind review** is not part of an order by itself. The Partner can ask for it, and the person is asked first, as in the terminal.

## Decided by the owner, 23 December 2026

1. **What only the mathematician does:** accepting the problem, keeping or discarding, signing or rejecting, answering, sending, submitting and publishing. Exactly this list; a route needs no yes of its own.
2. **Keep is one commit.**
3. **The rule on proofs is reworded** in [AGENTS.md](../../AGENTS.md#scientific-and-community-integrity): an agent may write statements and proofs; the record names the program and the model; they are never presented as written by the author; the signature means read and answered for; where a venue requires the author's own text, the author writes it.
4. **No default model.** None is preselected, recommended or put first. The person chooses one when setting the Partner up.
5. **The direct connections to Codex and Claude stay** for talking, until pi has proven itself.
6. **The name pi.math stays.** Whether it may be used is settled before anything is published under it.
7. **Creating a project, bringing in earlier work and committing** come into the program, as a round of their own. Pushing stays in Git.

Decided on 22 December 2026: the engine is pi with one package, used in the terminal first and by the window afterwards.
