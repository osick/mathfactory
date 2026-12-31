"use strict";
// Plain Node: no Electron and no real server. A small script stands in for
// `mathfactory open`.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const server = require("../server");

const TOKEN = "a".repeat(43);

function script(body) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "mf-desktop-"));
  const file = path.join(dir, "mathfactory");
  fs.writeFileSync(file, "#!/bin/sh\n" + body + "\n", { mode: 0o755 });
  return { dir, file };
}

test("the link is read only in the form the server prints", () => {
  const link = "http://127.0.0.1:8765/#" + TOKEN;
  assert.deepEqual(server.parseLink(link + "\n"), {
    link,
    origin: "http://127.0.0.1:8765",
    token: TOKEN,
  });
  for (const line of [
    "http://example.org:8765/#" + TOKEN,
    "http://127.0.0.1:8765/#short",
    "http://127.0.0.1:8765/?x#" + TOKEN,
    "  Math Factory · read only",
    "https://127.0.0.1:8765/#" + TOKEN,
  ])
    assert.equal(server.parseLink(line), null, line);
});

test("arguments: no browser, and the Partner only when chosen", () => {
  assert.deepEqual(server.args(), ["open", "--no-browser"]);
  assert.deepEqual(server.args({ partner: true }), [
    "open",
    "--no-browser",
    "--partner",
  ]);
});

test("the command is found where uv installs it, or named", () => {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), "mf-home-"));
  const bin = path.join(home, ".local", "bin");
  fs.mkdirSync(bin, { recursive: true });
  assert.equal(server.command({ PATH: "/nonexistent" }, home), null);
  fs.writeFileSync(path.join(bin, "mathfactory"), "#!/bin/sh\n", {
    mode: 0o755,
  });
  // A desktop session often lacks ~/.local/bin on its PATH.
  assert.equal(
    server.command({ PATH: "/nonexistent" }, home),
    path.join(bin, "mathfactory"),
  );
  assert.ok(
    server.searchPath({ PATH: "/a" }, home).split(path.delimiter).includes(bin),
  );
  const named = script("");
  assert.equal(server.command({ MF_COMMAND: named.file }, home), named.file);
  // A relative or missing MF_COMMAND is not looked up elsewhere.
  assert.equal(server.command({ MF_COMMAND: "mathfactory" }, home), null);
  assert.equal(
    server.command({ MF_COMMAND: path.join(home, "missing") }, home),
    null,
  );
});

test("start waits for the link and stop ends the server", async () => {
  const { file } = script(
    'echo "Math Factory · read only"\n' +
      'echo "Private local link (keep this terminal open, Ctrl+C stops):"\n' +
      `echo "http://127.0.0.1:8799/#${TOKEN}"\n` +
      "trap 'exit 0' INT\nwhile true; do sleep 0.1; done",
  );
  const found = await server.start(file, ["open"], { timeout: 5000 });
  assert.equal(found.origin, "http://127.0.0.1:8799");
  assert.equal(found.token, TOKEN);
  await server.stop(found.child, 2000);
  assert.ok(found.child.exitCode !== null || found.child.signalCode !== null);
});

test("a server that stops first reports why", async () => {
  const { file } = script(
    'echo "mathfactory: MathHarness (mh) was not found." >&2\nexit 1',
  );
  await assert.rejects(server.start(file, ["open"], { timeout: 5000 }), {
    message: /MathHarness \(mh\) was not found\.[\s\S]*exit 1/,
  });
});

test("a server that prints no link in time is stopped", async () => {
  const { file } = script("sleep 30");
  await assert.rejects(server.start(file, ["open"], { timeout: 300 }), {
    message: /did not start in time/,
  });
});

test("open in editor: only a listed file of the project", () => {
  const root = "/home/me/proj";
  const listing = {
    root,
    files: [{ path: "blueprint/a.md" }, { path: "lean/A.lean" }],
  };
  assert.deepEqual(
    server.editorTarget(listing, "lean/A.lean", {
      command: "/usr/bin/code",
      args: (file) => ["-g", file],
    }),
    {
      command: "/usr/bin/code",
      args: ["-g", "/home/me/proj/lean/A.lean"],
    },
  );
  // Without VS Code the file is shown in its folder.
  assert.deepEqual(server.editorTarget(listing, "blueprint/a.md", null), {
    reveal: "/home/me/proj/blueprint/a.md",
  });
  for (const bad of [
    "../etc/passwd",
    "/etc/passwd",
    "",
    "lean/B.lean",
    "a\0b",
    7,
    null,
  ])
    assert.equal(
      server.editorTarget(listing, bad, {
        command: "/usr/bin/code",
        args: (file) => ["-g", file],
      }),
      null,
      String(bad),
    );
  // A listing that names a file outside its root is not trusted either.
  const odd = { root, files: [{ path: "../other/x.md" }] };
  assert.equal(server.editorTarget(odd, "../other/x.md", null), null);
  assert.equal(
    server.editorTarget(
      { root: "relative", files: listing.files },
      "lean/A.lean",
      null,
    ),
    null,
  );
  assert.equal(server.editorTarget(null, "lean/A.lean", null), null);
});

test("an editor is one of the fixed list, with its own arguments", () => {
  const installed = (name) => (name === "zed" ? null : "/usr/bin/" + name);
  const code = server.editorFor("auto", installed);
  assert.equal(code.command, "/usr/bin/code");
  assert.deepEqual(code.args("/p/a.lean"), ["-g", "/p/a.lean"]);
  assert.deepEqual(server.editorFor(null, installed).args("/x"), ["-g", "/x"]);
  assert.deepEqual(server.editorFor("subl", installed).args("/x"), ["/x"]);
  assert.equal(
    server.editorFor("codium", installed).command,
    "/usr/bin/codium",
  );
  // Not installed, the folder, or anything else: show the file in its folder.
  for (const choice of ["zed", "folder", "vim", "constructor", "__proto__"])
    assert.equal(server.editorFor(choice, installed), null, choice);
  assert.equal(
    server.editorFor("auto", () => null),
    null,
  );
});

test("programs are found on the search path", () => {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), "mf-home-"));
  const bin = path.join(home, ".local", "bin");
  fs.mkdirSync(bin, { recursive: true });
  assert.equal(server.find("code", { PATH: "/nonexistent" }, home), null);
  fs.writeFileSync(path.join(bin, "code"), "#!/bin/sh\n", { mode: 0o755 });
  assert.equal(
    server.find("code", { PATH: "/nonexistent" }, home),
    path.join(bin, "code"),
  );
});

test("the window reads folders and choices after its own switches", () => {
  assert.deepEqual(
    server.given([
      "/opt/electron",
      "--no-sandbox",
      "/app",
      "--partner",
      "--mh=/bin/mh",
      "--",
      "/home/a/project",
      "relative",
      "--partner",
    ]),
    {
      partner: true,
      mh: "/bin/mh",
      // After `--` only absolute folders; a switch there is a name, not an option.
      folders: ["/home/a/project"],
    },
  );
  // Without `--`: no folders, whatever else is there.
  assert.deepEqual(server.given(["/opt/electron", "/home/a/project"]), {
    partner: false,
    mh: null,
    folders: [],
  });
  // A relative MathHarness is not trusted.
  assert.equal(server.given(["--mh=mh", "--"]).mh, null);
  assert.deepEqual(server.args({ partner: true, mh: "/bin/mh" }), [
    "open",
    "--no-browser",
    "--partner",
    "--mh",
    "/bin/mh",
  ]);
});

test("the doctor's report is read, and nothing when it does not run", async () => {
  const { file } = script(
    'echo "Math Factory doctor"; echo "  MISSING MathHarness"',
  );
  assert.equal(
    await server.doctor(file),
    "Math Factory doctor\n  MISSING MathHarness",
  );
  assert.equal(await server.doctor(null), null);
  assert.equal(await server.doctor("/nonexistent/mathfactory"), null);
});

test("the pi of the package is handed to the server, or nothing", async () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "mf-desktop-"));
  assert.deepEqual(server.pi(folder, "/opt/window"), {});
  fs.mkdirSync(path.join(folder, "pi/bin"), { recursive: true });
  const program = path.join(folder, "pi/bin/pi");
  fs.writeFileSync(program, "#!/bin/sh\n", { mode: 0o755 });
  const env = server.pi(folder, "/opt/window");
  assert.deepEqual(env, {
    MF_WINDOW_PI: program,
    MF_WINDOW_NODE: "/opt/window",
  });
  const { file } = script(
    `echo "$MF_WINDOW_PI" > "$0.told"
echo "http://127.0.0.1:8765/#${TOKEN}"
exec sleep 30`,
  );
  const { child } = await server.start(file, [], { env });
  await server.stop(child, 100);
  assert.equal(fs.readFileSync(file + ".told", "utf8"), program + "\n");
});
