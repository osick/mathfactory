import assert from "node:assert/strict";
import { test } from "node:test";
import * as gate from "../lib/gate.js";

const root = "/home/someone/odd";
const at = { root, cwd: root };
const run = (command, allowed = []) =>
  gate.command(command, { ...at, allowed });

test("a command line is split into simple commands, quotes kept together", () => {
  const { segments, unclear } = gate.split(
    `mh log --dead-end "a; b && c" --why 'd | e' && git status; ls`,
  );
  assert.equal(unclear, "");
  assert.deepEqual(
    segments.map((s) => s.words),
    [
      ["mh", "log", "--dead-end", "a; b && c", "--why", "d | e"],
      ["git", "status"],
      ["ls"],
    ],
  );
});

test("redirections are told from words, and streams from files", () => {
  const { segments, unclear } = gate.split(
    "python3 run.py > out.txt 2>&1 && mh check 2>/dev/null &> all.log",
  );
  assert.equal(unclear, "");
  assert.deepEqual(segments[0], {
    words: ["python3", "run.py"],
    redirects: ["out.txt"],
  });
  assert.deepEqual(segments[1], {
    words: ["mh", "check"],
    redirects: ["/dev/null", "all.log"],
  });
});

test("what is not followed is named", () => {
  assert.match(gate.split("echo $(mh sign)").unclear, /command inside/);
  assert.match(gate.split("echo `id`").unclear, /command inside/);
  assert.match(gate.split('echo "$(id)"').unclear, /command inside/);
  assert.match(gate.split("cat $HOME/x").unclear, /variable/);
  assert.match(gate.split("( cd checks; ls )").unclear, /group/);
  assert.match(
    gate.split("python3 - <<'EOF'\nprint(1)\nEOF").unclear,
    /here-document/,
  );
  assert.match(gate.split("echo 'open").unclear, /open quote/);
  assert.equal(
    gate.split("mh log --why '$5 and (more) `ticks`' # a comment $(x)").unclear,
    "",
  );
});

test("a command has a name under which it can be allowed", () => {
  assert.equal(gate.key(["python3", "-c", "print(1)"]), "python3");
  assert.equal(gate.key(["git", "commit", "-m", "x"]), "git commit");
  assert.equal(gate.key(["git", "-C", "/elsewhere", "push"]), "");
  assert.equal(gate.key(["mh", "check"]), "mh check");
  assert.equal(gate.key(["mh", "-C", "sub", "status"]), "mh status");
  assert.equal(gate.key(["mathharness", "run"]), "mh run");
  assert.equal(
    gate.key(["mh", "review", "step", "--via", "claude"]),
    "mh review --via",
  );
  assert.equal(
    gate.key(["mh", "review", "step", "--via=codex"]),
    "mh review --via",
  );
  assert.equal(gate.key(["MH_HEADLESS=", "mh", "sign"]), "");
  assert.equal(gate.key(["./tool.sh"]), "");
  assert.equal(gate.key([]), "");
});

test("MathHarness and reading run without a question", () => {
  for (const c of [
    "mh check",
    "mh status --json",
    "mh log --dead-end 'x' --why 'y'",
    "mh review step --verdict pass --report r.md",
    "git status",
    "git diff HEAD~1",
    "ls -la blueprint",
    "cat blueprint/step.md | head -20",
    "cd blueprint && ls",
    "grep -rn lemma blueprint 2>/dev/null",
  ])
    assert.deepEqual(run(c), { action: "allow" }, c);
});

test("what is not on the list is asked, by name", () => {
  assert.deepEqual(run("python3 experiments/try.py"), {
    action: "ask",
    why: "`python3` is not on the list",
    keys: ["python3"],
  });
  assert.deepEqual(run("git add -A && git commit -m x").keys, [
    "git add",
    "git commit",
  ]);
  assert.deepEqual(run("mh check && curl -s https://example.org").keys, [
    "curl",
  ]);
  assert.deepEqual(run("lake build | tail -5").keys, ["lake"]);
  assert.deepEqual(run("sh -c 'mh check'").keys, ["sh"]);
  assert.deepEqual(run("mhx check").keys, ["mhx"]);
});

test("mh asks where it starts a program or sends the packet to a provider", () => {
  assert.deepEqual(run("mh run --host claude").keys, ["mh run"]);
  assert.deepEqual(run("mh review step --via claude").keys, [
    "mh review --via",
  ]);
  assert.deepEqual(run("mh upgrade").keys, ["mh upgrade"]);
  assert.deepEqual(run("mh init other").keys, ["mh init"]);
});

test("what was allowed is not asked again, and nothing else is", () => {
  assert.deepEqual(
    run("python3 a.py && git commit -m x", ["python3", "git commit"]),
    { action: "allow" },
  );
  assert.deepEqual(run("python3 a.py && lake build", ["python3"]).keys, [
    "lake",
  ]);
  assert.deepEqual(run("mh review step --via claude", ["mh review --via"]), {
    action: "allow",
  });
  assert.deepEqual(run("mh run", ["mh review --via"]).keys, ["mh run"]);
});

test("an allowed program is still asked when the command does more than run it", () => {
  const allowed = ["python3"];
  for (const c of [
    "python3 a.py > /tmp/out",
    "python3 a.py > ~/out",
    "python3 $(cat x)",
    "X=1 python3 a.py",
    "python3 /etc/passwd",
    "python3 ../other/a.py",
    "python3 a.py > .git/hooks/pre-commit",
    "python3 --in=/etc/hosts",
    "cd .. && python3 a.py",
    "cd && python3 a.py",
  ]) {
    const verdict = run(c, allowed);
    assert.equal(verdict.action, "ask", c);
    assert.deepEqual(verdict.keys, [], c);
  }
  assert.deepEqual(run("python3 a.py > out/result.txt 2>&1", allowed), {
    action: "allow",
  });
  assert.deepEqual(run(`python3 ${root}/experiments/a.py`, allowed), {
    action: "allow",
  });
});

test("checks/ is not written through the shell, whichever way", () => {
  for (const c of [
    "echo pass > checks/step/forged.md",
    "cd checks && echo x > f",
    "cd blueprint/../checks/step; ls",
    "mh check > ./checks/x",
    `ls > ${root}/checks/x`,
  ])
    assert.equal(run(c).action, "block", c);
  assert.deepEqual(run("ls checks && cat checks/step/review.md"), {
    action: "allow",
  });
});

test("a path is inside, protected, in checks, or outside", () => {
  const place = (name, cwd = root) => gate.place(root, cwd, name);
  assert.equal(place("blueprint/step.md"), "inside");
  assert.equal(place("@blueprint/step.md"), "inside");
  assert.equal(place(`${root}/PROBLEM.md`), "inside");
  assert.equal(place("checks/step/x.md"), "checks");
  assert.equal(place("../checks/x", `${root}/blueprint`), "checks");
  assert.equal(place(".git/hooks/pre-commit"), "protected");
  assert.equal(place(".pi/extensions/x.ts"), "protected");
  assert.equal(place(".claude/settings.json"), "protected");
  assert.equal(place(".."), "outside");
  assert.equal(place("../odd-other/x"), "outside");
  assert.equal(place("/etc/passwd"), "outside");
  assert.equal(place("~/.ssh/id_ed25519"), "outside");
  assert.equal(place("$HOME/x"), "outside");
});

test("file tools: reading is free inside, writing goes to MathHarness, the rest is asked", () => {
  assert.deepEqual(gate.file(false, "blueprint/step.md", at), {
    action: "allow",
  });
  assert.deepEqual(gate.file(false, ".git/config", at), { action: "allow" });
  assert.equal(gate.file(false, "~/.ssh/id_ed25519", at).action, "ask");
  assert.deepEqual(gate.file(true, "blueprint/step.md", at), {
    action: "harness",
  });
  assert.deepEqual(gate.file(true, "PROBLEM.md", at), { action: "harness" });
  assert.equal(gate.file(true, "checks/step/forged.md", at).action, "block");
  assert.equal(gate.file(true, ".pi/extensions/open.ts", at).action, "ask");
  assert.equal(gate.file(true, "/tmp/x", at).action, "ask");
});

test("both streams into a file is a redirection too", () => {
  const { segments, unclear } = gate.split(
    "echo pass >&checks/f.md; ls >&2; mh check 2>&1 >&-",
  );
  assert.equal(unclear, "");
  assert.deepEqual(segments, [
    { words: ["echo", "pass"], redirects: ["checks/f.md"] },
    { words: ["ls"], redirects: [] },
    { words: ["mh", "check"], redirects: [] },
  ]);
});

test("checks/ stays closed to the forms a reader of commands overlooks", () => {
  for (const c of [
    "echo pass >&checks/step/f.md",
    "git diff --output=checks/step/f.md",
    "git log --output checks/step/f.md",
    "cp notes/draft.md checks",
    "mv a.md checks/step",
    "tee checks < a.md",
  ])
    assert.equal(run(c).action, "block", c);
});

test("mh.toml is not written through the shell", () => {
  for (const c of [
    "echo 'name = 1' > mh.toml",
    "mh status >& ./mh.toml",
    "git diff --output=mh.toml",
    "cd blueprint && ls > ../mh.toml",
  ])
    assert.deepEqual(
      run(c),
      {
        action: "block",
        reason:
          "mh.toml is changed with the edit tool only, where it is checked that the question stays as it was accepted.",
      },
      c,
    );
  assert.deepEqual(run("cat mh.toml && grep sha256 mh.toml"), {
    action: "allow",
  });
  assert.deepEqual(gate.file(true, "mh.toml", at), {
    action: "ask",
    why: "it changes mh.toml, the project's settings",
    then: "settings",
  });
  assert.deepEqual(gate.file(false, "mh.toml", at), { action: "allow" });
  assert.equal(gate.place(root, root, "blueprint/mh.toml"), "inside");
});

test("a reading command is asked when it would write or start a program", () => {
  assert.deepEqual(run("git diff --output=patch.txt"), {
    action: "ask",
    why: "it writes a file (--output)",
    keys: [],
  });
  assert.equal(run("git log --ext-diff").action, "ask");
  assert.equal(run("git diff --textconv").action, "ask");
  // rg can run a program for every file (--pre), so it is not on the list.
  assert.deepEqual(run("rg --pre ./script.sh lemma").keys, ["rg"]);
});

test("mh asks where it runs what is written in the project", () => {
  // `mh verify` runs the commands named in the statements, and Lean.
  assert.deepEqual(run("mh verify").keys, ["mh verify"]);
  assert.deepEqual(run("mh verify step", ["mh verify"]), { action: "allow" });
  assert.deepEqual(run("mh view").keys, ["mh view"]);
});
