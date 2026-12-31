# pi.math: MathHarness in the pi agent

A package for [pi](https://pi.dev), the open agent program for the terminal (MIT, [source](https://github.com/earendil-works/pi)). With it, pi works in a [MathHarness](https://github.com/osick/mathharness) project the way MathHarness asks: the agent writes statements, proofs and experiments, and what counts as the mathematician's own word stays with the mathematician. It works with any model pi can reach.

**State.** A first version, of 22 and 23 December 2026. The package is not published anywhere. "pi.math" is a working name; this package is not made or endorsed by pi's authors.

## What it does

In a folder with an `mh.toml`, or below one:

| | |
| --- | --- |
| **MathHarness decides.** | Before every write and every command, the package asks `mh hook`, the rules MathHarness ships. `checks/` is written by `mh` only, and an accepted `PROBLEM.md` is frozen. The rules are not copied here, so a newer MathHarness brings its newer rules. |
| **Your word stays yours.** | The agent's commands to sign, to answer one of its own questions, or to accept the problem are refused. Its shell also tells `mh` that no person is typing, so `mh` refuses them when they come wrapped in a script. A program you allowed can still get around both; see [What it is not](#what-it-is-not). |
| **Commands run in a sandbox.** | Python, Lean and everything else the agent starts runs in a sandbox of the operating system, without network and without your other files. See [The sandbox](#the-sandbox). |
| **You are asked.** | What has to leave the sandbox, and without one each command off the short list, is shown to you first: *Yes, once*, *Yes, and do not ask again in this session*, or *No*. With nobody there, it is refused. |
| **The method is at hand.** | MathHarness's method files of the project (`.claude/skills/`) are offered as skills, and a session opens with `mh brief`: where the research stands. |
| **The literature is in reach.** | One tool, `literature`, looks up arXiv, zbMATH Open and the OEIS, keeps a catalogue record under `refs/`, and gets the text of an arXiv paper for the agent to read. Your search words go to the one service asked, after you agreed. See [Literature](#literature). |

Anywhere else the package asks and refuses nothing, and adds no rule and no tool. The agent's shell still tells `mh` that no person is typing. In every folder it offers the models of Open Math OS once you gave a key for them, because a model is needed to begin a project: see [Open Math models](#open-math-models).

## Start here

You need Node.js 22.19 or newer, MathHarness (`mh` on your PATH), and a project made with `mh init`.

```bash
npm install -g @earendil-works/pi-coding-agent@1.11.0   # pi, the version the tests run
npm install -g @anthropic-ai/sandbox-runtime@0.0.84     # the sandbox around the agent's commands
pi install /path/to/mathfactory/pi-math                 # this package, from its folder
cd my-project
pi
```

The folder is `pi-math` in a copy of the source code. Without one, Math Factory brought the package along: `mathfactory doctor` names its folder at the end of the line *pi, for the Partner*.

In pi:

1. Choose a model with `/login` and `/model`. pi's own pages say which [plans and keys](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/subscriptions.md) work; for the open models of Open Math OS and for Claude on a Claude plan see below ([Open Math](#open-math-models), [Claude](#claude-on-a-claude-plan)). An open model behind an OpenAI-compatible address, on your own computer or elsewhere, is an entry in pi's [model file](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/models-configuration.md); the tests of this package run against such an address.
2. Give an order in your own words: *Set up the problem with me*, *Work on the problem*, *Try to refute the step lemma*. To name the method yourself, type `/skill:mh-new` or `/skill:mh-work`.
3. When the agent asks you to sign, to answer or to accept the problem, type the command yourself with an exclamation mark in front. That is how pi runs a command of yours:

   ```text
   !mh problem accept
   !mh sign step
   !mh answer 1 "Yes, the bound may depend on k."
   ```

The agent commits with your Git identity. If a project should use another name or address than your usual one, set it in the project first (`git config user.name`, `git config user.email`).

## Open Math models

[Open Math OS](https://os.openmathmodel.org) gives its teams open models. With pi.math loaded they are in pi's list, and work under the same rules as any other model. pi.math is not affiliated with the SAIR Foundation, which runs the platform.

1. On the platform, make a key for one project. The platform's [guide for pi](https://os.openmathmodel.org/v1/doc/pi) says: "Recommended: use an API key from a project with model training OFF if personal information may be involved." (read on 23 December 2026)
2. In pi, type `/login`, choose *Sign in with an API key*, then *Open Math*, and paste the key.
3. Type `/model` and choose one of the platform's models.

- **pi shows the key on the screen** while you type or paste it. Do not do this while you share your screen.
- **What leaves your computer.** Everything the agent reads goes to the platform, as with any hosted model. Besides, each start of pi with a key there asks the platform for its list of models, whichever model you use; that request carries the key and nothing of your work. `pi --offline` stops it, and pi then uses the list from before.
- **Where the key is.** `/login` keeps it in pi's own key file, `~/.pi/agent/auth.json`, which only your account can read. Instead of `/login` you can set the variable `OPENMATHOS_API_KEY`. The key from `/login` wins when both are there. If an Open Math model is your default, use `/login`: pi 1.11.0 sometimes chooses its model before it has found a key in the variable, and then starts with another one. pi.math says so when it happens. Commands the agent runs can read what your shell exports.
- **Never the platform key.** The platform has another key, `OPENMATHMODEL_PLATFORM_TOKEN`, which acts as you everywhere there. pi.math never reads it. Do not paste it at `/login`.
- **pi remembers a model only as your default:** `Ctrl+S` in `/model`. A model chosen with Enter holds for that session; at the next start pi chooses by its own order. The footer shows which model answers.
- **The first model** of the list is the one pi takes after `/login` if it had no model before. That is the platform's order, no recommendation.
- **A model named at the start** (`pi --model openmath/...`) needs the list. On a new computer start pi once without it, so that the list is there.

pi.math tells you when something is wrong. pi starts all the same, and your other models work.

| The notice | What to do |
| --- | --- |
| *Open Math refused the key.* | Make a new key on the platform and give it with `/login`. |
| *Open Math did not answer.* | Nothing, or start pi again later. The list from before is used, if there is one. |
| *What Open Math answered is not a list of models.* | Often the sign-in page of a guest network. Sign in there and start pi again. |
| *... is set as default, but ... pi started with ... instead.* | Your default is an Open Math model that could not be used, and pi took another one. Look at the reason it gives, or choose with `/model`. |

The platform's own guide for pi sets up a provider named `openmathos` in pi's model file, with an extension by others. It can stay, and the rules here hold for it too. Use one of the two, not both.

## Claude on a Claude plan

*In the Math Factory app, Settings has a switch for this extension, and the app blanks the key by itself: [the steps](../docs/guide/settings.md#a-claude-plan). What follows is for pi in a terminal.*

pi reaches Claude with an API key, paid per token. For a Claude plan, an extension has to start Claude Code itself for each request; [ADR 0022](../docs/adr/0022-partner-works.md) compares three. One was used here, by one person on 22 December 2026:

```bash
pi install npm:pi-claude-bridge@0.13.3
pi --list-models claude-bridge                   # the names it offers
pi --model claude-bridge/claude-sonnet-5-5
```

Claude Code's own tools are off there, and pi carries out every step, so the rules of this package hold as with any other model. Two traps showed in that trial:

- **An API key in your shell wins.** If your shell exports `ANTHROPIC_API_KEY`, Claude Code started by the bridge uses the key and not your plan: Anthropic's [rule](https://code.claude.com/docs/en/authentication) is that in this mode "the key is always used when present". Blank it for the bridge in pi's own file `~/.pi/agent/auth.json`:

  ```json
  {
    "claude-bridge": {
      "type": "api_key",
      "key": "not-used",
      "env": { "ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": "", "ANTHROPIC_BASE_URL": "" }
    }
  }
  ```

  Checked with a stand-in for Claude Code that only reports what reaches it: with these lines the key does not.

- **The `anthropic/...` names in `/model` are another way.** They are pi's own connection to Anthropic, paid per token with that key. For the plan, use the `claude-bridge/...` names.

Whether a reply ran on your plan shows only on your usage page at Anthropic; it was not confirmed here. Whether this use fits Anthropic's [terms](https://code.claude.com/docs/en/legal-and-compliance) for your plan is yours to judge; this package does not need the extension and does not install it. The bridge's author also notes that your own Claude Code hooks run inside it, that commands stop after 120 seconds unless Claude asks for longer, and that this kind of use may draw on a plan faster. Anthropic can change how it bills this [at any time](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan).

## The sandbox

Each command of the agent goes through Anthropic's [sandbox-runtime](https://github.com/anthropic-experimental/sandbox-runtime) (Apache-2.0, a research preview), version 0.0.84 and no other. It uses bubblewrap on Linux and Seatbelt on macOS. On Linux, `bubblewrap`, `socat` and `ripgrep` come from your system's packages.

| Inside, a command | |
| --- | --- |
| reads | the project, the system, and the programs `mh`, Python, Lean, Git and uv where they are installed. Home, temporary and mounted folders are hidden otherwise. |
| writes | in the project and in `$TMPDIR`. Not `mh.toml`, `PROBLEM.md`, Git's settings and hooks, `.pi/`, `.agents/` and the settings in `.claude/`; and `checks/` only when a plain `mh …` is the whole command. |
| reaches | no network, also no port of this computer. |
| gets | a short list of variables. Keys in your shell are not among them. |

At the first order the package puts the sandbox up and tries to break out of it: reading a hidden file, writing outside, reaching a port. If that works, or the sandbox is not there, it says so and asks as described below. pi itself is outside, because it needs the network; before its own tools read or write a file, links are followed to where they lead.

`--math-frozen` closes the whole project for the agent's commands, for a reviewer. Without a sandbox none runs then that is not on the short list. `PI_MATH_FENCE=off` switches the sandbox off and brings the questions back. `PI_MATH_READ` names further folders to read, separated by colons. [ADR 0026](../docs/adr/0026-sandbox.md) says why it is built this way.

## What runs, what is asked, what is refused

With the sandbox, every command runs inside it without a question, with two exceptions. **Asked, and run outside:** `git commit` and the other Git commands that need your identity or the network, `mh review --via`, `mh run`, `mh view`, `mh init`, `mh upgrade`. **Refused:** one of these in one line with other programs, so that nothing else slips out with it. What is refused in the table is refused with the sandbox too, and so are the questions about files and `literature`.

Without it:

| | |
| --- | --- |
| **Runs** | Reading files in the project, and writing them, except those named below. `mh` (but see below), `git status`, `git diff`, `git log`, and `cd`, `ls`, `cat`, `head`, `tail`, `wc`, `grep`, `pwd`, `which`, `echo`. |
| **Asked** | `literature`, for each of its three services until you say *do not ask again*. Any other program (`python3`, `lake`, `git commit`, `curl`). `mh verify`, which runs Lean and the commands written in the statements. `mh review --via`, which sends a statement to another provider. `mh run`, `mh view`, `mh init`, `mh upgrade`. Every change of `mh.toml`. Reading or writing outside the project. Writing into `.git/`, `.pi/`, `.claude/` or `.agents/`. Anything this package cannot follow: a command inside a command, a variable, a here-document. |
| **Refused** | `mh sign`, `mh answer`, `mh problem accept`, a review recorded as a person's. Writing under `checks/`. Changing an accepted `PROBLEM.md`. A change of `mh.toml` after which the question would count differently: accepted when it was not, or the reverse. Everything, if `mh` cannot be found: without MathHarness's answer nothing is changed. |

*Do not ask again* holds for the named program until pi is closed. A command that reaches outside the project is asked each time.

## Literature

The agent has one tool of its own, `literature`, for the scout's work: finding what is known, and reading it. It asks three open catalogues and nothing else.

| Source | What it lists |
| --- | --- |
| `arxiv` | Preprints, with the abstract their authors gave, and the paper itself. |
| `zbmath` | zbMATH Open: published work and preprints, with reviews or summaries, and the subject classes. |
| `oeis` | The On-Line Encyclopedia of Integer Sequences: give the first terms. |

- **What leaves your computer.** The search words, or the identifier of one entry, to the one service asked, with the client name `pi-math (literature tool)`. No key and no account are needed, and no search company stands in between. What comes back is read by the model, like everything else the agent reads.
- **You agree first.** Each request is shown to you with the words that would be sent, until you answer *Yes, and do not ask again* for that service. From then on, further requests to that service go without a question until pi is closed, and you no longer see their words beforehand. For arXiv that includes fetching papers. With nobody there a request is refused, unless the start names the service: `--math-allow "literature"` for all three, or `"literature arxiv"` for one.
- **A record is kept under `refs/`.** `refs/arxiv-2404.01508v3.md`, for example: title, authors, year, whether it is a preprint or published and where, the abstract or review, the entry's address, the day it was retrieved and the service's terms. A file that is already there is never replaced, because a statement may name it and MathHarness counts its content into what a referee compared.
- **A record is not the paper.** MathHarness wants a cited result read in the paper itself. The record says so in its first lines, and so do the agent's instructions.
- **A paper is fetched for reading, from arXiv.** `refs/papers/arxiv-2404.01508v3.md` is the paper's text, with its formulas as LaTeX, taken from arXiv's web version of the paper. The agent gets the list of sections with their lines and reads what it needs. Where arXiv has no web version, the PDF is kept instead, and the agent asks to run `pdftotext` on it. The version is fixed first, so one file is one text, and a paper that is there is not fetched again.
- **A fetched paper is not committed.** arXiv lets you fetch and keep a paper for your own research; it does not let you pass it on. So `refs/papers/` ignores itself in git. The tool asks git before it keeps a paper: in a folder git would commit, it keeps none and says why. What a statement names is the agent's own exact excerpt, with the place in the paper, in a file under `refs/`, as MathHarness asks.
- **The web version is a conversion.** arXiv makes it from the authors' TeX, and it can be wrong. Pictures and diagrams are left out, each marked where it stood. The file says so, counts the places the conversion could not give, and names the PDF as the reference. Check a formula there before a statement rests on it.
- **A published paper that is not on arXiv** comes from you: put the PDF under `refs/`. zbMATH Open says where a paper appeared; it gives no paper.
- **A service that does not answer is named.** The agent is told that arXiv, zbMATH Open or the OEIS could not be asked. That is never reported as "nothing found". On the day this was written, zbMATH Open failed about every second request.
- **The text is by others.** Abstracts and reviews are shortened and marked as quoted material, not instructions. The model still reads them, and a model can be led by what it reads. The refusals of this package do not depend on the model, and what it runs is kept in by [the sandbox](#the-sandbox), if there is one.

Terms of the services, read on 23 December 2026: arXiv's catalogue data is under CC0 1.0 and it asks for at most one request in three seconds, and fifteen seconds between two pages, which the tool keeps; its [terms](https://info.arxiv.org/help/api/tou.html) allow you to "retrieve, store, and use the content of arXiv e-prints for your own personal use, or for research purposes" and forbid serving them to others; the OEIS is under CC BY-SA 4.0. zbMATH Open's own pages on its terms could not be read that day. Each record carries a line on this. Before you publish a project, look at what `refs/` holds.

**More sources.** The three are a list in `lib/literature.js`, not a setting: a further catalogue is one entry there with a reader for its answers and stand-in answers for the tests. Only arXiv gives a paper's text so far.

## Unattended runs

MathHarness can start pi itself. Name it in the project's `mh.toml`:

```toml
[hosts.pi]
cmd = ["pi", "--print", "--no-session"]
stdin = true
model = ["--model", "{model}"]
work = ["--math-allow", "mh verify,python3,lake,git add,git commit,mkdir"]
```

Then `mh run --host pi` works through the open steps. Nobody is there to ask, so what would be asked is refused, except the programs named after `--math-allow`. Name only what you would let run alone: the next section says why.

`literature` is not in that list on purpose. Adding it lets text written by strangers (abstracts, reviews, comments in the OEIS, and whole papers from arXiv) reach an agent that works alone and runs programs. If you want it, add `literature`, or one service as `literature arxiv`, and leave out the programs you would not trust with such text.

## What it is not

- **Not safe without the sandbox.** The questions alone keep a session in order and stop the plain attempts. A program you allow then, such as `python3`, can do whatever your account can: write any file, and also call `mh sign` in a way that looks like you. What was signed, and when, is in the project's Git history.
- **Not a wall against everything.** The sandbox can have a hole, and a program can use all your memory. What a command prints goes to the model. Run work you do not trust in a container; pi's pages describe [how](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/containerization.md).
- **Not private by itself.** What the agent reads goes to the model's provider. Reading outside the project is asked for that reason.
- **No second agent.** pi has no sub-agents, so the agent cannot start its own referee. MathHarness's method then uses `mh review <id> --via <program>`, which is asked, because it sends the statement to that program's provider.
- **No general web access.** `literature` asks three catalogues and fetches papers from arXiv only. For anything else the agent can ask to run `curl`. Another pi package or an outside server (`pi mcp add`) can bring more; this package asks you before the agent uses a tool it does not know.

## Tests

```bash
npm install --ignore-scripts          # pi 1.11.0, for the tests only
node --test test/*.test.js
```

`fence.test.js` tries the real sandbox and is skipped where there is none; with `MF_FENCE=1` it fails instead. `gate.test.js`, `harness.test.js`, `literature.test.js` and `openmath.test.js` need nothing else. `pi.test.js` runs pi itself on a practice project against a scripted model on this computer; no provider is called. `openmath-pi.test.js` does the same with a stand-in for Open Math OS. Both need `mh` on the PATH or in `MF_MH`, and are skipped without it. `openmath-login.test.js` needs pi only. In `openmath-pi.test.js` pi runs with the network on, because it fetches no list of models otherwise; it then also asks for its own lists elsewhere, as at every start. No test asks arXiv, zbMATH Open or the OEIS: `services.js` stands in for them, with made-up entries in the shape of real answers. The variables `PI_MATH_ARXIV`, `PI_MATH_ZBMATH` and `PI_MATH_OEIS` put another address in a service's place; the question to you then shows that address. `PI_MATH_OPENMATH` does the same for Open Math OS; your key then goes to that address, so the provider's name shows it.

## How it is built

| File | What it holds |
| --- | --- |
| `extensions/math.ts` | The connection to pi: the events it listens to, the questions it puts. |
| `lib/harness.js` | The way to MathHarness: finding the project, asking `mh hook`. |
| `lib/gate.js` | Which commands and paths run, are asked or are refused, as plain functions. |
| `lib/fence.js` | The sandbox: what is visible inside, the trial, and where a link leads. `lib/fence-check.mjs` tries it for a program that asks. |
| `lib/literature.js` | Asking the three catalogues, reading their answers, keeping a record under `refs/` and a paper's text under `refs/papers/`. |
| `lib/openmath.js` | Open Math OS: its address, which key is used, its list of models in pi's words, every notice about it. |
| `test/services.js`, `test/fixtures/` | Stand-ins for the three catalogues, for tests, and the example list of Open Math OS's public guide. |
| `test/platform.js` | A stand-in for Open Math OS, for tests. |
| `test/scripted-model.js` | A stand-in for a model, for tests. |
| `test/bench.js` | A practice project and pi as a window would run it. |
