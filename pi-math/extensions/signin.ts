/**
 * pi's own sign-in, for a program that drives pi instead of a person at pi's screen (Math Factory's Settings).
 *
 * Loaded only when named on the command line, beside pi.math: pi's `auth login` knows pi's own providers only, and
 * asks for a terminal. Everything the sign-in says is a notice with one JSON object; every question is an `input` or
 * a `select` whose title is one JSON object. What the person enters goes to pi's sign-in and nowhere else.
 */
import type {
  ExtensionAPI,
  ExtensionCommandContext,
} from "@earendil-works/pi-coding-agent";

type Kind = "oauth" | "api_key";
type Prompt = {
  type: "text" | "secret" | "select" | "manual_code";
  message: string;
  placeholder?: string;
  options?: readonly { id: string; label: string; description?: string }[];
  signal?: AbortSignal;
};
type Provider = {
  id: string;
  name: string;
  auth: { oauth?: unknown; apiKey?: { login?: unknown } };
};
type Runtime = {
  getProviders(): readonly Provider[];
  login(
    id: string,
    kind: Kind,
    interaction: {
      signal?: AbortSignal;
      prompt(prompt: Prompt): Promise<string>;
      notify(event: object): void;
    },
  ): Promise<unknown>;
  refresh(options: {
    providers: string[];
    signal: AbortSignal;
  }): Promise<unknown>;
};

/**
 * pi offers its registry to extensions without the sign-in. The part behind it has the same shape in every 1.x that
 * was looked at; when it does not, this says so and nothing is signed in.
 */
function runtime(ctx: ExtensionCommandContext): Runtime {
  const found = (ctx.modelRegistry as unknown as { runtime?: Runtime }).runtime;
  if (
    typeof found?.login !== "function" ||
    typeof found.getProviders !== "function"
  )
    throw new Error(
      "This version of pi cannot be signed in from here. Start pi in a terminal and type /login.",
    );
  return found;
}

/** Which ways a provider offers. Never a sign-in with a Claude plan: Anthropic does not permit it to other programs. */
export function ways(provider: Provider): Kind[] {
  const found: Kind[] = [];
  if (provider.auth.oauth && !/anthropic|claude/i.test(provider.id))
    found.push("oauth");
  if (provider.auth.apiKey?.login) found.push("api_key");
  return found;
}

export default function (pi: ExtensionAPI) {
  const command = (
    name: string,
    run: (args: string, ctx: ExtensionCommandContext) => Promise<object>,
  ) =>
    pi.registerCommand(name, {
      description: "For Math Factory's Settings",
      handler: async (args, ctx) => {
        let said: object;
        try {
          said = await run(args, ctx);
        } catch (error) {
          said = { failed: error instanceof Error ? error.message : "failed" };
        }
        ctx.ui.notify(JSON.stringify({ type: "end", ...said }), "info");
      },
    });

  command("signin-providers", async (_, ctx) => ({
    providers: runtime(ctx)
      .getProviders()
      .map((p) => ({ id: p.id, name: p.name, ways: ways(p) }))
      .filter((p) => p.ways.length),
  }));

  command("signin", async (args, ctx) => {
    const [id = "", kind = ""] = args.trim().split(/\s+/);
    const models = runtime(ctx);
    const provider = models.getProviders().find((p) => p.id === id);
    if (!provider || !ways(provider).includes(kind as Kind))
      throw new Error("pi does not offer this sign-in.");
    const say = (event: object) => ctx.ui.notify(JSON.stringify(event), "info");
    await models.login(id, kind as Kind, {
      signal: ctx.signal,
      notify: say,
      async prompt({ type, message, placeholder, options, signal }) {
        const title = JSON.stringify({ type, message, placeholder });
        const labels = (options ?? []).map((o) => o.label);
        const given =
          type === "select"
            ? await ctx.ui.select(title, labels, { signal })
            : await ctx.ui.input(title, placeholder, { signal });
        // The browser finished this step before anything was entered.
        if (signal?.aborted) say({ type: "closed" });
        if (given === undefined) throw new Error("Login cancelled");
        return type === "select"
          ? (options ?? [])[labels.indexOf(given)].id
          : given;
      },
    });
    say({ type: "progress", message: "Signed in. Reading the models…" });
    try {
      await models.refresh({
        providers: [id],
        signal: AbortSignal.timeout(15_000),
      });
    } catch {
      // pi reads them again at its next start.
    }
    return { done: true };
  });
}
