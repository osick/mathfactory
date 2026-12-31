// Open Math OS (https://os.openmathmodel.org) as a source of models for pi: the platform's address, the request
// for its list of models, that list in pi's words, and what is said when something fails. Nothing of pi is here.
//
// What leaves the computer in this file is one GET for the list, with the key of one project and nothing else.
// The key is never part of an error or a message, and neither is any text the platform answers: a refusal may
// repeat the key, and a page of the network's sign-in may say anything.

export const ID = "openmath";
export const NAME = "Open Math";
export const ADDRESS = "https://os.openmathmodel.org/v1";
/** The variable with the key of one project. The platform's other key acts as its owner and is never read. */
export const KEY = "OPENMATHOS_API_KEY";
/** Puts another address in the platform's place. For the tests: the key then goes there. */
export const OVERRIDE = "PI_MATH_OPENMATH";
export const ASK =
  "Key of one project. The platform recommends a project with model training off.";

const EFFORTS = ["low", "medium", "high", "xhigh", "max"];
const ANSWER = 16384; // tokens of one answer, pi's usual limit: the platform's list names none
const WINDOW = 128000; // tokens, where the platform's list names no context window

const MESSAGES = {
  refused: "Open Math refused the key.",
  silent: "Open Math did not answer.",
  odd: "What Open Math answered is not a list of models.",
};

/**
 * The list could not be had. `kind` is "refused" (the key), "silent" (no answer, or a failure of the platform) or
 * "odd" (an answer that is not a list of models). It carries no cause: a cause could hold the key.
 */
export class OpenMathError extends Error {
  /** @param {"refused" | "silent" | "odd"} kind */
  constructor(kind) {
    super(MESSAGES[kind]);
    this.name = "OpenMathError";
    this.kind = kind;
  }
}

/** The address requests go to, without a slash at its end. */
export function address(env = process.env) {
  return (env[OVERRIDE]?.trim() || ADDRESS).replace(/\/+$/, "");
}

/** The name on screen. Another address is part of it, because the key goes there. */
export function shown(env = process.env) {
  if (!env[OVERRIDE]?.trim()) return NAME;
  const base = address(env);
  try {
    return `${NAME} at ${new URL(base).host}`;
  } catch {
    return `${NAME} at ${base}`; // cannot be read as an address; the request then fails and says so
  }
}

/**
 * The key to use: the one pi stored after `/login`, else the variable. Spaces and line breaks around it are cut.
 * @param {string | undefined} stored @returns {string | undefined}
 */
export function key(stored, env = process.env) {
  return stored?.trim() || env[KEY]?.trim() || undefined;
}

const text = (value) => (typeof value === "string" ? value.trim() : "");
const many = (value) => (Array.isArray(value) ? value : []);
const size = (value) =>
  Number.isInteger(value) && value > 0 ? value : undefined;

/** The levels of thinking pi offers for a model: those the platform names, under the platform's own words. */
function levels(named) {
  if (!EFFORTS.some((effort) => named.includes(effort))) return {};
  const map = { off: null, minimal: null };
  for (const effort of EFFORTS)
    map[effort] = named.includes(effort) ? effort : null;
  return { thinkingLevelMap: map };
}

/**
 * The platform's list of models as pi describes models.
 * @param {unknown} answer a list, or a list wrapped as `{ data: [...] }` @param {string} base the address it is from
 */
export function models(answer, base) {
  const entries = Array.isArray(answer) ? answer : answer?.data;
  if (!Array.isArray(entries)) throw new OpenMathError("odd");
  const found = new Map();
  for (const entry of entries) {
    const id = text(entry?.id);
    if (!id || found.has(id)) continue;
    if (entry.type !== undefined && entry.type !== "model") continue;
    const reasoning = entry.capabilities?.reasoning === true;
    found.set(id, {
      id,
      name: text(entry.display_name) || text(entry.name) || id,
      api: "openai-completions",
      provider: ID,
      baseUrl: base,
      reasoning,
      ...(reasoning ? levels(many(entry.supported_reasoning_efforts)) : {}),
      input: many(entry.input_modalities ?? entry.input).includes("image")
        ? ["text", "image"]
        : ["text"],
      cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
      contextWindow:
        size(entry.context_window) ?? size(entry.context_length) ?? WINDOW,
      maxTokens: ANSWER,
    });
  }
  // Entries, and none of use: this is not the kind of list we know, so the list from before must stay.
  if (entries.length && !found.size) throw new OpenMathError("odd");
  return [...found.values()];
}

/**
 * Asks the platform for its models. Throws an OpenMathError when it fails; an abort through `signal` is the
 * caller's own and is thrown on as it is.
 * @param {string} secret @param {{ base?: string, signal?: AbortSignal, timeout?: number }} [options]
 */
export async function list(
  secret,
  { base = address(), signal, timeout = 10000 } = {},
) {
  let headers;
  try {
    headers = new Headers({
      Accept: "application/json",
      Authorization: `Bearer ${secret}`,
    });
  } catch {
    // Not a key: it holds something no request can carry. The error of `Headers` would repeat it.
    throw new OpenMathError("refused");
  }
  const limit = AbortSignal.timeout(timeout);
  let status;
  let body;
  try {
    const response = await fetch(`${base}/models`, {
      headers,
      signal: signal ? AbortSignal.any([signal, limit]) : limit,
    });
    status = response.status;
    body = await response.text();
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new OpenMathError("silent");
  }
  if (status === 401 || status === 403) throw new OpenMathError("refused");
  if (status < 200 || status > 299) throw new OpenMathError("silent");
  let answer;
  try {
    answer = JSON.parse(body);
  } catch {
    throw new OpenMathError("odd");
  }
  return models(answer, base);
}

/**
 * The same value with the key taken out of every text in it. For the error of a refused order: the platform's words
 * are in it, or those of the request that could not be made, and pi keeps it in the session record.
 * @template T @param {T} value @param {string | undefined} secret @returns {T}
 */
export function without(value, secret) {
  if (!secret) return value;
  const forms = [secret, JSON.stringify(secret).slice(1, -1)];
  const clean = (part) => {
    if (typeof part === "string")
      return forms.reduce(
        (all, form) => all.replaceAll(form, "[the key]"),
        part,
      );
    if (Array.isArray(part)) return part.map(clean);
    if (part && typeof part === "object")
      return Object.fromEntries(
        Object.entries(part).map(([name, inner]) => [name, clean(inner)]),
      );
    return part;
  };
  return clean(value);
}

/** The model pi starts with after `/login`: the platform's first. Its order, no recommendation. */
export const first = (found) => found[0]?.id;

const NEXT = {
  refused:
    "Make a new key for your project at https://os.openmathmodel.org and give it with /login.",
  silent: "It is asked again at the next start.",
  odd: "It is asked again at the next start.",
};

/**
 * What the person reads when the list could not be fetched.
 * @param {OpenMathError} error @param {boolean} kept whether a list from before is there
 */
export function failed(error, kept) {
  const then = kept
    ? "The list from before is used."
    : "No Open Math model is offered until then.";
  return `${MESSAGES[error.kind]} ${NEXT[error.kind]} ${then}`;
}

/**
 * What the person reads when pi started with another model than the Open Math model set as default.
 * @param {string} meant @param {string} now @param {"key" | "early" | "refused" | "list"} why
 */
export function another(meant, now, why) {
  const reasons = {
    key: `there is no key for Open Math here (give it with /login, or in ${KEY})`,
    early: `pi chose its model before it had found the key for Open Math in ${KEY}; a key given with /login is found in time`,
    refused: "Open Math refused the key (give a new one with /login)",
    list: "it is not in the list of models at hand: Open Math did not answer, or no longer offers it",
  };
  return `${meant} is set as default, but ${reasons[why]}. pi started with ${now} instead. Choose with /model.`;
}
