// Whether the sandbox goes up on this computer, for a program that asks before the first order: puts it up around
// an empty folder, takes it down again and says so as one line of JSON.
//
//   node fence-check.mjs [the pi that would run]

import { mkdtempSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { raise } from "./fence.js";

const root = mkdtempSync(path.join(os.tmpdir(), "pi-math-"));
let found;
try {
  found = await raise({ root, program: process.argv[2] });
  if (found.up) await found.down();
} catch (error) {
  found = { up: false, why: String(error.message ?? error) };
} finally {
  rmSync(root, { recursive: true, force: true });
}
console.log(JSON.stringify({ up: found.up, why: found.up ? "" : found.why }));
