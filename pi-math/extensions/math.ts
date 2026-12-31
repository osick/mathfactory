/**
 * pi.math: MathHarness in the pi agent.
 *
 * In a MathHarness project (a folder with `mh.toml`, or below one) this
 *  - asks MathHarness before every write and every command (`mh hook`, the rules MathHarness ships),
 *  - never lets the agent give the mathematician's own word: a signature, an answer, accepting the question,
 *  - runs the agent's commands in a sandbox of the operating system, when there is one (lib/fence.js),
 *  - puts to the person what has to run outside it, or without a sandbox all that is not on the short list, and
 *    refuses it when nobody is there,
 *  - offers MathHarness's method files of the project as skills and opens a session with `mh brief`,
 *  - adds one tool, `literature`: what arXiv, zbMATH Open and the OEIS list, and the text of an arXiv paper,
 *    asked only after the person agreed.
 * Anywhere else it asks and refuses nothing; the agent's shell still tells `mh` that no person is typing.
 *
 * In every folder it offers the models of Open Math OS once the person gave a key for them: a model is needed to
 * begin a project. The rules above hold for these models as for any other.
 */
import type {
  BashSpawnContext,
  ExtensionAPI,
  ExtensionContext,
} from "@earendil-works/pi-coding-agent";
import {
  SettingsManager,
  createBashTool,
  createLocalBashOperations,
  getAgentDir,
  withFileMutationQueue,
} from "@earendil-works/pi-coding-agent";
import {
  type AssistantMessageEventStream,
  StringEnum,
  createAssistantMessageEventStream,
} from "@earendil-works/pi-ai";
import {
  createProvider,
  openAICompletionsApi,
} from "@earendil-works/pi-ai/compat";
import { existsSync, readFileSync, realpathSync } from "node:fs";
import { join, resolve } from "node:path";
import { Type } from "typebox";
import * as fence from "../lib/fence.js";
import * as gate from "../lib/gate.js";
import * as harness from "../lib/harness.js";
import * as literature from "../lib/literature.js";
import * as openmath from "../lib/openmath.js";

const READS = new Set(["read", "grep", "find", "ls"]);
// Run by a program, as the window does it, there is no line in which a person could type a command.
const TYPED = !process.argv.some((word, i) =>
  word === "--mode" ? process.argv[i + 1] === "rpc" : word === "--mode=rpc",
);
const THEIRS =
  "Only the mathematician signs, answers a question or accepts the problem. " +
  "Say what you would like recorded and why; " +
  (TYPED
    ? "they type it themselves, with an exclamation mark in front: " +
      '`!mh sign <id>`, `!mh answer <n> "..."`, `!mh problem accept`. '
    : "they do it themselves in the Workbench. ") +
  "If your command only mentions one of these, in a message for example, word it differently.";

const QUESTION =
  "Not written: with this, mh.toml could not be read, or the question would no longer count as it does now. " +
  "Whether the question is accepted is the mathematician's to say" +
  (TYPED ? " (`!mh problem accept`)." : ".");

const FENCED =
  "Your commands run in a sandbox. They read this project and the installed programs, write only in this project " +
  "and in $TMPDIR, and reach no network; other files are hidden. Nothing can be downloaded or installed. " +
  "Records under checks/ are written only when `mh ...` is the whole command: no `cd`, pipe or here-document " +
  "around it. `git commit` runs outside the sandbox: give it in a command of its own.";

const LITERATURE = "literature";

/** What the agent can look up, and how it is told to use it. Its work is in lib/literature.js. */
const lookUp = {
  name: LITERATURE,
  label: "Literature",
  description:
    "Look up what arXiv, zbMATH Open and the OEIS list, keep a catalogue record under refs/, and get the text of an arXiv paper for reading. " +
    'Action "search" takes a source and search words and returns the entries listed. ' +
    'Action "record" takes a source and an id from the hits, returns that entry and keeps it as a file under refs/. ' +
    'Action "paper" takes source arxiv and an arXiv id, keeps the text of that paper under refs/papers/ and returns its parts with their lines; read it with the read tool. ' +
    "The search words or the id go to the one service named, and to nobody else.",
  promptSnippet:
    "Look up arXiv, zbMATH Open and the OEIS; keep a catalogue record; get an arXiv paper's text to read",
  promptGuidelines: [
    "Use literature to look for what is known before proving something: arxiv for preprints, zbmath for published work and its reviews, oeis for an integer sequence (give its first terms).",
    "What literature search and record return is the catalogue's entry (title, authors, abstract or review), not the paper. A `kind: cited` statement needs the paper itself, read by you, or your exact excerpt of it under refs/; say so to the mathematician when you only have the record.",
    "To read a paper, use literature with action paper (arXiv only; for a published paper look for its preprint there, or ask the mathematician for a copy). Read the place you cite before you cite it. The text under refs/papers/ is not committed and is a conversion: name your own exact excerpt, kept under refs/, in the statement, and tell the mathematician when a formula was read only in the web version.",
  ],
  parameters: Type.Object({
    action: StringEnum(["search", "record", "paper"] as const),
    source: StringEnum(["arxiv", "zbmath", "oeis"] as const),
    query: Type.Optional(
      Type.String({ description: 'Search words, for action "search".' }),
    ),
    id: Type.Optional(
      Type.String({
        description:
          'The entry\'s id as the hits give it, for actions "record" and "paper" (2404.01508, 7099901, A000108).',
      }),
    ),
    most: Type.Optional(
      Type.Number({
        description: "How many hits at most: 8 when left out, 20 at most.",
      }),
    ),
  }),
  // One request at a time: arXiv asks for it, and two records must not race for one file.
  executionMode: "sequential" as const,
  async execute(
    _id: string,
    params: {
      action: string;
      source: string;
      query?: string;
      id?: string;
      most?: number;
    },
    signal: AbortSignal | undefined,
    _onUpdate: unknown,
    ctx: ExtensionContext,
  ) {
    const root = harness.project(ctx.cwd);
    if (!root)
      throw new Error(
        "literature works in a MathHarness project (a folder with mh.toml).",
      );
    const said = (text: string) => ({
      content: [{ type: "text" as const, text }],
      details: undefined,
    });
    if (params.action === "search") {
      const words = params.query ?? "";
      const found = await literature.search(params.source, words, {
        most: params.most,
        signal,
      });
      return said(literature.hitsText(params.source, words, found));
    }
    const day = new Date().toLocaleDateString("sv-SE"); // 2026-12-23, as the person's calendar has it
    if (params.action === "paper") {
      const folder = join(realpathSync(root), literature.PAPERS);
      const paper = await withFileMutationQueue(folder, async () =>
        literature.fetchPaper(root, params.source, params.id ?? "", day, {
          signal,
        }),
      );
      return said(literature.paperSaid(paper));
    }
    const hit = await literature.record(params.source, params.id ?? "", {
      signal,
    });
    const target = join(realpathSync(root), "refs", literature.fileName(hit));
    const kept = await withFileMutationQueue(target, async () =>
      literature.keep(root, hit, day),
    );
    return said(
      (kept.written
        ? `Kept as ${kept.file}.`
        : `${kept.file} is already in the project and was left as it is. It says:`) +
        ` ${literature.QUOTED}\n\n${kept.text}` +
        (literature.gives(params.source)
          ? `\nTo read the paper itself: action "paper" with the id ${hit.id}.`
          : ""),
    );
  },
};

/** The text a file will have after a `write` or an `edit`. */
function after(tool: string, input: Record<string, unknown>, cwd: string) {
  if (tool === "write") return String(input.content ?? "");
  const file = resolve(cwd, String(input.path ?? "").replace(/^@/, ""));
  let text = existsSync(file) ? readFileSync(file, "utf8") : "";
  const edits = Array.isArray(input.edits) ? input.edits : [input];
  for (const edit of edits)
    text = text.replace(String(edit?.oldText ?? ""), () =>
      String(edit?.newText ?? ""),
    );
  return text;
}

/** The same answer of a model, with the key taken out of it when it is an error. */
function withoutKey(from: AssistantMessageEventStream, secret?: string) {
  const to = createAssistantMessageEventStream();
  void (async () => {
    for await (const event of from)
      to.push(event.type === "error" ? openmath.without(event, secret) : event);
    to.end();
  })();
  return to;
}

/**
 * Open Math OS as a provider of models. What is asked and said is in lib/openmath.js; `say` gives a notice.
 */
function openMath(say: (text: string) => void) {
  const base = openmath.address();
  // The same failure with the same key is said once, however often pi asks for the list. A new key that is refused
  // too is said again: the person has just given it.
  const told = new Set<string>();
  let last: "none" | "list" | "refused" | "failed" = "none"; // what became of the last request
  const provider = createProvider({
    id: openmath.ID,
    name: openmath.shown(),
    baseUrl: base,
    api: openAICompletionsApi(),
    models: [],
    auth: {
      apiKey: {
        name: "Open Math project key",
        async login(interaction) {
          const given = await interaction.prompt({
            type: "secret",
            message: openmath.ASK,
          });
          return { type: "api_key", key: given.trim() };
        },
        async resolve({ credential }) {
          const apiKey = openmath.key(credential?.key);
          if (!apiKey) return undefined;
          const stored = Boolean(credential?.key?.trim());
          return {
            auth: { apiKey },
            source: stored ? "stored key" : openmath.KEY,
          };
        },
      },
    },
    // The platform's order, no recommendation. Without it pi prints an error line after a key was given.
    getDefaultModelId: (): string | undefined =>
      openmath.first(here(provider.getModels())),
    async fetchModels({ credential, stored, allowNetwork, signal }) {
      const kept = (stored?.models ?? []).filter(
        (model) => model.type === undefined && model.baseUrl === base,
      ) as ReturnType<typeof openmath.models>;
      const secret = openmath.key(
        credential?.type === "api_key" ? credential.key : undefined,
      );
      if (!secret || !allowNetwork) return kept;
      try {
        const found = await openmath.list(secret, { base, signal });
        last = "list";
        return found;
      } catch (error) {
        last = "failed"; // also when pi gave up waiting
        if (error instanceof openmath.OpenMathError) {
          if (error.kind === "refused") last = "refused";
          const failure = `${error.kind} ${secret}`;
          if (!told.has(failure)) say(openmath.failed(error, kept.length > 0));
          told.add(failure);
        }
        throw error; // pi then leaves the kept list as it is
      }
    },
  });
  // A list kept for another address (PI_MATH_OPENMATH) is not there at all, not only not offered: with a model of
  // that list the key would go to that address.
  const here = <T extends { baseUrl: string }>(found: readonly T[]) =>
    found.filter((model) => model.baseUrl === base);
  const offered: typeof provider = {
    ...provider,
    getModels: () => here(provider.getModels()),
    getAllModels: () => here(provider.getAllModels?.() ?? provider.getModels()),
    stream: (model, context, options) =>
      withoutKey(provider.stream(model, context, options), options?.apiKey),
    streamSimple: (model, context, options) =>
      withoutKey(
        provider.streamSimple(model, context, options),
        options?.apiKey,
      ),
  };
  return { provider: offered, last: () => last };
}

/**
 * When an Open Math model is set as default and pi starts with another one, pi says nothing. This gives the notice
 * for it, or undefined. It changes nothing: the person decides.
 */
async function startedWithAnother(ctx: ExtensionContext, last: string) {
  // Without any model pi says so itself, and names its placeholder "unknown".
  if (!ctx.model || ctx.model.provider === "unknown") return undefined;
  const named = ["--model", "--provider", "--models"];
  if (process.argv.some((word) => named.includes(word))) return undefined;
  // A conversation taken up again goes on with its own model.
  if (ctx.sessionManager.getBranch().some((entry) => entry.type === "message"))
    return undefined;
  const settings = SettingsManager.create(ctx.cwd, getAgentDir(), {
    projectTrusted: ctx.isProjectTrusted(),
  });
  const meant = settings.getDefaultModel();
  if (settings.getDefaultProvider() !== openmath.ID || !meant) return undefined;
  if (ctx.model.provider === openmath.ID && ctx.model.id === meant)
    return undefined;
  // The person narrowed pi's models themselves (`enabledModels`): then pi's choice is theirs.
  if (settings.getEnabledModels()?.length) return undefined;
  // Asked, not read from pi's status: that is still being worked out while pi starts. For the same reason pi 1.11.0
  // can choose its model before it knows of a key in the environment, although the model is there.
  const secret = await ctx.modelRegistry.getApiKeyForProvider(openmath.ID);
  const early =
    last === "none" || ctx.modelRegistry.find(openmath.ID, meant) !== undefined;
  const why = !secret
    ? "key"
    : last === "refused"
      ? "refused"
      : early
        ? "early"
        : "list";
  return openmath.another(
    `${openmath.ID}/${meant}`,
    `${ctx.model.provider}/${ctx.model.id}`,
    why,
  );
}

export default function (pi: ExtensionAPI) {
  pi.registerFlag("math-allow", {
    description:
      "Programs that run without a question in a MathHarness project, separated by commas (python3,lake,git commit)",
    type: "string",
    default: "",
  });

  pi.registerFlag("math-frozen", {
    description:
      "The agent's commands write nothing in the project. Without a sandbox none runs that is not on the short list",
    type: "boolean",
    default: false,
  });

  // The agent's shell says that no person is typing: `mh` itself then refuses to sign, answer or accept, also
  // when the command comes wrapped in a script. A program the person allowed can take the mark away again: this
  // is no sandbox. What the mathematician types with `!` does not pass through here.
  const options = {
    spawnHook: ({ command, cwd, env }: BashSpawnContext) => ({
      command,
      cwd,
      env: { ...env, MH_HEADLESS: "1" },
    }),
  };
  const shell = createBashTool(process.cwd(), options);
  const local = createLocalBashOperations();

  // The fence goes up with the first order in a project, once, and is then up or not for the whole session.
  type Fence = Awaited<ReturnType<typeof fence.raise>>;
  let raised: Promise<Fence> | undefined;
  const raise = (root: string) =>
    (raised ??= fence.raise({
      root,
      frozen: Boolean(pi.getFlag("math-frozen")),
    }));
  /** The commands that were let out of the fence, by the id of their call. All others run inside. */
  const out = new Set<string>();
  const records = new Set<string>();

  pi.registerTool({
    ...shell,
    // One at a time: a command must not change a link while another tool follows it.
    executionMode: "sequential" as const,
    async execute(id, params, signal, onUpdate) {
      const up = raised && (await raised);
      if (!up?.up || out.delete(id))
        return shell.execute(id, params, signal, onUpdate);
      const recording = records.delete(id);
      const inside = createBashTool(process.cwd(), {
        ...options,
        operations: {
          async exec(command, cwd, given) {
            const wrapped = await up.wrap(command, recording);
            try {
              const env = up.env(given.env ?? process.env);
              return await local.exec(wrapped, cwd, { ...given, env });
            } finally {
              up.after();
            }
          },
        },
      });
      return inside.execute(id, params, signal, onUpdate);
    },
  });

  // A notice can arise before pi can show one. It then waits for the session.
  let show: ((text: string) => void) | undefined;
  const waiting: string[] = [];
  const say = (text: string) => (show ? show(text) : void waiting.push(text));
  const platform = openMath(say);
  pi.registerProvider(platform.provider);

  const allowed = new Set<string>();
  let brief: string | undefined;

  pi.on("session_shutdown", async () => {
    show = undefined;
    const up = await raised;
    raised = undefined;
    if (up?.up) await up.down();
  });

  pi.on("session_start", async (event, ctx) => {
    show = (text) =>
      ctx.hasUI ? ctx.ui.notify(text, "warning") : console.error(text);
    for (const text of waiting.splice(0)) show(text);
    const root = harness.project(ctx.cwd);
    for (const name of String(pi.getFlag("math-allow") ?? "").split(","))
      if (name.trim()) allowed.add(name.trim());
    // Only in a MathHarness project: anywhere else this package adds no rule and no tool.
    if (root) pi.registerTool(lookUp);
    if (root && ctx.hasUI)
      ctx.ui.notify(
        "MathHarness project. Your own word stays yours: type !mh sign <id>, !mh answer, !mh problem accept.",
        "info",
      );
    // Last, because it waits: nothing above may depend on it.
    if (event.reason !== "startup") return;
    const other = await startedWithAnother(ctx, platform.last());
    if (other) say(other);
  });

  pi.on("resources_discover", (event) => {
    const root = harness.project(event.cwd);
    const skills = root ? join(root, ".claude", "skills") : "";
    return skills && existsSync(skills) ? { skillPaths: [skills] } : {};
  });

  // Where the research stands, as MathHarness words it for an agent. Read once, when the first order comes, and
  // then kept as it is, so that the instructions stay the same through a session.
  pi.on("before_agent_start", async (event, ctx) => {
    const root = harness.project(ctx.cwd);
    if (!root) return undefined;
    const parts = [event.systemPrompt, (brief ??= harness.brief(ctx.cwd))];
    if (pi.getActiveTools().includes("bash")) {
      const first = !raised;
      const up = await raise(root);
      if (up.up) parts.push(FENCED);
      else if (first)
        say(
          `The agent's commands run without a sandbox: ${up.why} You are asked before each program.`,
        );
    }
    return { systemPrompt: parts.filter(Boolean).join("\n\n") };
  });

  /** Puts a question to the person. Returns the reason for a refusal, or "" when they said yes. */
  async function ask(
    ctx: ExtensionContext,
    what: string,
    why: string,
    keys: string[] = [],
  ): Promise<string> {
    if (!ctx.hasUI) return `Not run: ${why}, and nobody is there to ask.`;
    const once = "Yes, once";
    const always = keys.length
      ? `Yes, and do not ask again for ${keys.join(", ")} in this session`
      : "";
    const choice = await ctx.ui.select(
      `Allow this?\n\n${what}\n\nAsked because ${why}.`,
      [once, ...(always ? [always] : []), "No"],
    );
    if (choice === always && always) for (const k of keys) allowed.add(k);
    return choice === once || (always && choice === always)
      ? ""
      : "The mathematician did not allow this.";
  }

  pi.on("tool_call", async (event, ctx) => {
    const root = harness.project(ctx.cwd);
    if (!root) return undefined;
    const where = { root, cwd: ctx.cwd, allowed };
    const tool = event.toolName;
    const given = event.input as Record<string, unknown>;
    const refuse = (reason: string) => ({ block: true, reason });

    let input = given;
    if (READS.has(tool) || tool === "write" || tool === "edit") {
      const writes = !READS.has(tool);
      // Where the name leads, not what it says: a command can have put a link there.
      const file = fence.follow(ctx.cwd, String(given.path ?? "."));
      if (!file) return refuse(`${given.path} is a link that leads nowhere.`);
      input = { ...given, path: file };
      const real = { ...where, root: realpathSync(root) };
      const verdict = gate.file(writes, file, real);
      if (verdict.action === "block") return refuse(verdict.reason);
      if (verdict.action === "ask") {
        const what = `${tool} ${given.path}`;
        const no = await ask(ctx, what, verdict.why);
        if (no) return refuse(no);
      }
      if (!writes) return undefined;
      const settings = verdict.action === "ask" && verdict.then === "settings";
      if (verdict.action === "ask" && !settings) return undefined;
      if (settings && !harness.keeps(root, after(tool, input, ctx.cwd)))
        return refuse(QUESTION);
    } else if (tool === LITERATURE) {
      // Search words leave the computer: the person says yes first, once for each service in a session.
      const source = String(input.source ?? "");
      if (!Object.hasOwn(literature.SERVICES, source)) return undefined;
      const key = `${LITERATURE} ${source}`;
      if (allowed.has(LITERATURE) || allowed.has(key)) return undefined;
      const { name, host } = literature.address(source);
      const paper = input.action === "paper";
      // A source that gives no paper's text is not asked anything: the tool says so itself.
      if (paper && !literature.gives(source)) return undefined;
      const search = !paper && input.action !== "record";
      const sent = String((search ? input.query : input.id) ?? "");
      const what = paper ? "the paper" : search ? "search" : "the entry";
      const no = await ask(
        ctx,
        `${LITERATURE}: ${what} ${JSON.stringify(sent)} at ${name}`,
        `this sends ${search ? "these search words" : "that identifier"} to ${name} (${host})` +
          (paper
            ? ` and keeps the paper's text under ${literature.PAPERS}/, which is not committed`
            : ""),
        [key],
      );
      return no ? refuse(no) : undefined;
    } else if (tool !== "bash") {
      if (allowed.has(`tool ${tool}`)) return undefined;
      const no = await ask(
        ctx,
        tool,
        `\`${tool}\` is a tool this project's rules do not know`,
        [`tool ${tool}`],
      );
      return no ? refuse(no) : undefined;
    }

    const said = harness.rule(tool, input, ctx.cwd);
    if (said.decision === "failed")
      return refuse(
        `MathHarness could not be asked (${said.reason}), so nothing is changed. Tell the mathematician.`,
      );
    if (said.decision === "deny") return refuse(said.reason);
    if (said.decision === "theirs") return refuse(THEIRS);
    if (tool !== "bash") return undefined;

    const up = await raise(root);
    const text = String(input.command ?? "");
    const verdict = up.up
      ? gate.fenced(text, where)
      : gate.command(text, where);
    if (verdict.action === "block") return refuse(verdict.reason);
    if (verdict.action === "ask") {
      const no = await ask(
        ctx,
        String(input.command),
        verdict.why,
        verdict.keys,
      );
      if (no) return refuse(no);
    }
    if ("place" in verdict && verdict.place === "outside")
      out.add(event.toolCallId);
    if ("records" in verdict && verdict.records) records.add(event.toolCallId);
    return undefined;
  });
}
