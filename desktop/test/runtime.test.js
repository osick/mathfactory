"use strict";
// What the package brings along (ADR 0027), with small scripts in its place.

const test = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const runtime = require("../runtime");
const server = require("../server");
const { program, sealed } = require("../bring-python");

const folder = () => fs.mkdtempSync(path.join(os.tmpdir(), "mf-runtime-"));

// A folder like the package's, whose commands say which one they are.
function packed(word) {
  const resources = folder();
  const own = path.join(resources, "runtime");
  fs.mkdirSync(path.join(own, "bin"), { recursive: true });
  for (const name of ["mh", "mathfactory"])
    fs.writeFileSync(
      path.join(own, "bin", name),
      `#!/bin/sh\necho ${name} ${word}\n`,
      { mode: 0o755 },
    );
  fs.writeFileSync(path.join(own, "VERSION"), `${word}\n${sealed(own)}\n`);
  return { resources, own };
}
const says = (file) => execFileSync(file, { encoding: "utf8" }).trim();

test("the package's own commands come first, and a checkout has none", () => {
  const { resources, own } = packed("one");
  assert.equal(runtime.own(resources), own);
  assert.equal(runtime.own(folder()), null);
  const home = folder();
  const bin = path.join(home, ".local/bin");
  fs.mkdirSync(bin, { recursive: true });
  fs.writeFileSync(path.join(bin, "mathfactory"), "#!/bin/sh\n", {
    mode: 0o755,
  });
  const env = { PATH: "/nonexistent" };
  assert.equal(
    server.command(env, home, own),
    path.join(own, "bin/mathfactory"),
  );
  assert.equal(server.command(env, home, null), path.join(bin, "mathfactory"));
  const first = server.around(own, env, home).PATH.split(path.delimiter);
  assert.equal(first[0], path.join(own, "bin"));
  assert.ok(first.includes(bin));
  assert.deepEqual(server.around(null, env, home), {});
});

test("an AppImage is copied once for each version, and the last one stays", () => {
  const data = path.join(folder(), "data");
  const one = packed("one");
  const first = runtime.settle(one.own, data);
  assert.equal(says(path.join(first.lasting, "bin/mh")), "mh one");
  const made = fs.statSync(first.folder).ino;
  assert.equal(fs.statSync(runtime.settle(one.own, data).folder).ino, made);
  const second = runtime.settle(packed("two").own, data);
  assert.equal(second.lasting, first.lasting);
  assert.equal(says(path.join(first.lasting, "bin/mh")), "mh two");
  // Something may still run on the one before; the one before that goes.
  assert.ok(fs.existsSync(first.folder));
  runtime.settle(packed("three").own, data);
  assert.ok(!fs.existsSync(first.folder));
  assert.ok(fs.existsSync(second.folder));
  assert.equal(fs.readdirSync(path.join(data, "runtime")).length, 3);
});

test("a copy that breaks off leaves nothing that looks whole", () => {
  const data = path.join(folder(), "data");
  const { own } = packed("one");
  fs.writeFileSync(path.join(own, "VERSION"), "one\nnot a digest\n");
  assert.throws(() => runtime.settle(own, data), /damaged/);
  assert.ok(!fs.existsSync(path.join(data, "runtime/current")));
});

test("the data folder is the one Math Factory uses", () => {
  assert.equal(
    runtime.dataHome({}, "/h", "linux"),
    "/h/.local/share/mathfactory",
  );
  assert.equal(
    runtime.dataHome({ XDG_DATA_HOME: "/x" }, "/h", "linux"),
    "/x/mathfactory",
  );
  // A relative value is invalid and is ignored.
  assert.equal(
    runtime.dataHome({ XDG_DATA_HOME: "x" }, "/h", "linux"),
    "/h/.local/share/mathfactory",
  );
  assert.equal(
    runtime.dataHome({}, "/h", "darwin"),
    "/h/Library/Application Support/mathfactory",
  );
  assert.equal(runtime.dataHome({ MF_DATA: "~/d" }, "/h", "linux"), "/h/d");
});

test("the terminal gets the commands, and none that is there is replaced", () => {
  const { own } = packed("ours");
  const home = folder();
  const env = { PATH: "/nonexistent" };
  // Only the PATH given here, not what this computer has in /usr/local/bin.
  const look = (name, { PATH }) => {
    const file = path.join(PATH, name);
    return fs.existsSync(file) ? file : null;
  };
  const states = () =>
    runtime.terminal(own, env, home, look).commands.map((c) => c.state);
  assert.deepEqual(states(), ["none", "none"]);
  // `mh` from uv is the person's own.
  const bin = path.join(home, ".local/bin");
  fs.mkdirSync(bin, { recursive: true });
  fs.writeFileSync(path.join(bin, "mh"), "#!/bin/sh\necho theirs\n", {
    mode: 0o755,
  });
  runtime.forTerminal(own, env, home, look);
  assert.deepEqual(states(), ["other", "ours"]);
  assert.equal(says(path.join(bin, "mh")), "theirs");
  assert.equal(says(path.join(bin, "mathfactory")), "mathfactory ours");
  // Also one elsewhere on the PATH, and a link that leads nowhere.
  const other = folder();
  fs.writeFileSync(path.join(other, "mh"), "#!/bin/sh\n", { mode: 0o755 });
  const second = folder();
  fs.mkdirSync(path.join(second, ".local/bin"), { recursive: true });
  fs.symlinkSync("/nowhere", path.join(second, ".local/bin/mathfactory"));
  const kept = runtime.forTerminal(own, { PATH: other }, second, look);
  assert.deepEqual(
    kept.commands.map((c) => c.state),
    ["other", "other"],
  );
  assert.deepEqual(fs.readdirSync(path.join(second, ".local/bin")), [
    "mathfactory",
  ]);
  assert.equal(kept.found, false);
});

test("a command finds its Python through links and a name with a space", () => {
  const top = path.join(folder(), "Math Factory");
  fs.mkdirSync(path.join(top, "bin"), { recursive: true });
  fs.mkdirSync(path.join(top, "lib/python/bin"), { recursive: true });
  fs.writeFileSync(
    path.join(top, "lib/python/bin/python3"),
    '#!/bin/sh\nprintf "%s|" "$@"\n',
    { mode: 0o755 },
  );
  fs.writeFileSync(path.join(top, "bin/mh"), program("mh", "mathharness"), {
    mode: 0o755,
  });
  const link = path.join(folder(), "mh");
  fs.symlinkSync(path.join(top, "bin/mh"), link);
  const said = execFileSync(link, ["show", "a b"], { encoding: "utf8" });
  assert.equal(said, "-I|-B|-m|mathharness|show|a b|");
});
