"""What the tests of the working Partner need: a stand-in for a model that
answers from a script, a stand-in for pi for its bad days, and a practice
project made by `mh init`. No provider is called and nothing is paid.
"""

import json
import os
import shutil
import subprocess
import sys
import textwrap
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from mathfactory.partner import pi

ROOT = Path(__file__).parents[1]
LOCAL = ROOT / "pi-math/node_modules/.bin/pi"
PI = os.environ.get("MF_PI") or (str(LOCAL) if LOCAL.exists() else shutil.which("pi"))
MH = os.environ.get("MF_MH") or shutil.which("mh")
WHY_NOT = (
    "pi is not installed (npm ci --prefix pi-math)"
    if not PI
    else "MathHarness is not installed (MF_MH)"
    if not MH
    else ""
)


def no_fence() -> str:
    """Why the tests of the sandbox cannot run here. With MF_FENCE set, as in
    CI, they run in any case, and fail without one."""
    if WHY_NOT or os.environ.get("MF_FENCE"):
        return WHY_NOT
    found = pi.fence(PI)
    return "" if found.up else f"No sandbox here: {found.why}"


PROVIDER, MODEL = "scripted", "scripted-1"

PROBLEM = """# Sums of odd numbers

## The question

What is $1 + 3 + 5 + \\dots + (2n-1)$ for a positive integer $n$?

## What would count as an answer

A closed formula in $n$ with a proof for every $n$.
"""

STEP = """---
kind: lemma
title: From one square to the next
---
For every positive integer $n$ we have $n^2 + (2n+1) = (n+1)^2$.

## Proof
Expand the right-hand side: $(n+1)^2 = n^2 + 2n + 1$.
"""

MAIN = """---
kind: theorem
title: The sum of the first odd numbers
uses: [step]
---
For every positive integer $n$ we have $1 + 3 + \\dots + (2n-1) = n^2$.

## Proof
Induction on $n$. For $n = 1$ both sides are $1$. The step is the lemma.
"""

REPORT = """## What I read
The statement main, its proof by induction and the lemma step that it uses.

## Attempts to break it
- n = 1: both sides are 1, holds.
- n = 2: 1 + 3 = 4 = 2^2, holds.
- n = 3: 1 + 3 + 5 = 9 = 3^2, holds.
- n = 0 is not claimed: the statement begins at 1, so there is no gap there.

## Line by line
The base case is the first line. The step adds 2n+1 and uses the expansion of (n+1)^2, which is right for every positive integer n.

VERDICT: pass
"""


def _said(content):
    if isinstance(content, str):
        return content
    return " ".join(part.get("text", "") for part in content or [])


class ScriptedModel:
    """An OpenAI-compatible address on this computer. An order is recognised by
    a word in it; the steps are tool calls, then the closing words."""

    def __init__(self, plans):
        self.plans, self.requests = plans, []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"])).decode()
                )
                outer.requests.append(body)
                step = outer.step(body["messages"])
                if step is None:
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(b'{"error":{"message":"the stand-in refuses"}}')
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()

                def send(delta, finish=None):
                    chunk = {
                        "id": "c",
                        "object": "chat.completion.chunk",
                        "created": 0,
                        "model": body["model"],
                        "choices": [
                            {"index": 0, "delta": delta, "finish_reason": finish}
                        ],
                    }
                    self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")

                if isinstance(step, str):
                    send({"content": step})
                    send({}, "stop")
                else:
                    name, arguments = step
                    call = {
                        "index": 0,
                        "id": f"call_{len(outer.requests)}",
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(arguments)},
                    }
                    send({"tool_calls": [call]})
                    send({}, "tool_calls")
                usage = {
                    "prompt_tokens": 1000,
                    "completion_tokens": 500,
                    "total_tokens": 1500,
                }
                last = {
                    "id": "c",
                    "object": "chat.completion.chunk",
                    "created": 0,
                    "model": body["model"],
                    "choices": [],
                    "usage": usage,
                }
                self.wfile.write(b"data: " + json.dumps(last).encode() + b"\n\n")
                self.wfile.write(b"data: [DONE]\n\n")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def step(self, messages):
        last = max(i for i, m in enumerate(messages) if m["role"] == "user")
        order = _said(messages[last]["content"]).lower()
        plan = next(
            (steps for word, steps in self.plans.items() if word in order),
            ["I have no script for this order."],
        )
        done = sum(m["role"] == "tool" for m in messages[last:])
        return plan[min(done, len(plan) - 1)]

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def home(folder: Path, port: int = 1, *, fence=False) -> dict[str, str]:
    """An environment of its own: nothing of the person's is read or written,
    and no provider's key of this computer reaches pi. Without `fence` as on a
    computer that has no sandbox."""
    agent = folder / "agent"
    agent.mkdir(parents=True)
    (folder / ".gitconfig").write_text(
        "[user]\n\tname = Test\n\temail = test@example.invalid\n"
    )
    (agent / "models.json").write_text(
        json.dumps(
            {
                "providers": {
                    PROVIDER: {
                        "name": "Scripted (no model)",
                        "baseUrl": f"http://127.0.0.1:{port}/v1",
                        "api": "openai-completions",
                        "apiKey": "none",
                        # An invented price, so that a cost can be seen.
                        "models": [
                            {
                                "id": MODEL,
                                "name": "Scripted",
                                "cost": {
                                    "input": 1000,
                                    "output": 1000,
                                    "cacheRead": 0,
                                    "cacheWrite": 0,
                                },
                            }
                        ],
                    }
                }
            }
        )
    )
    return {
        "HOME": str(folder),
        "PATH": f"{Path(sys.executable).parent}:{os.environ['PATH']}",
        "PI_CODING_AGENT_DIR": str(agent),
        "PI_OFFLINE": "1",
        "GIT_CONFIG_GLOBAL": str(folder / ".gitconfig"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "LANG": "C.UTF-8",
        **({} if fence else {"PI_MATH_FENCE": "off"}),
    }


def practice(folder: Path, env: dict[str, str], *, accepted=True) -> Path:
    """The practice project `odd`, with one commit."""

    def run(*command, cwd):
        subprocess.run(command, cwd=cwd, env=env, check=True, capture_output=True)

    run(MH, "init", "odd", "--title", "Sums of odd numbers", cwd=folder)
    project = folder / "odd"
    (project / "PROBLEM.md").write_text(PROBLEM)
    if accepted:
        run(MH, "problem", "accept", cwd=project)
    run("git", "add", "-A", cwd=project)
    run("git", "commit", "-qm", "Start", cwd=project)
    return project


def stand_in_pi(folder: Path, body: str) -> Path:
    """A program that speaks pi's lines and then does what `body` says on the
    first order. For what the real pi does only on a bad day."""
    path = folder / "pi"
    path.write_text(
        f"#!{sys.executable}\n"
        + textwrap.dedent(
            f"""
            import json, os, sys, time
            if "--version" in sys.argv:
                print("0.0-stand-in")
                sys.exit(0)
            def say(**record):
                print(json.dumps(record), flush=True)
            def hear():
                line = sys.stdin.readline()
                if not line:
                    sys.exit(0)
                return json.loads(line)
            def ok(record, data=None):
                say(type="response", id=record["id"], command=record["type"],
                    success=True, data=data)
            MODEL = {{"provider": "{PROVIDER}", "id": "{MODEL}"}}
            def order():
                while True:
                    record = hear()
                    if record["type"] == "get_state":
                        ok(record, {{"model": MODEL}})
                    elif record["type"] == "get_available_models":
                        ok(record, {{"models": [{{**MODEL, "name": "Stand-in"}}]}})
                    elif record["type"] == "prompt":
                        ok(record)
                        return record["message"]
            """
        )
        + textwrap.dedent(body)
    )
    path.chmod(0o755)
    return path


# --- An answer without pi, for the tests of the conversation ---------------

STAND_IN = pi.Choice("/stand-in/pi", PROVIDER, MODEL)


def answers(monkeypatch, reply):
    """Stand in for pi: `reply(prompt, emit, cancelled)` writes the answer and
    returns how it ended. What pi itself does is tried in test_answer.py."""

    def answer(choice, text, cancelled, seconds=300, show=lambda result: None):
        assert choice.name == STAND_IN.name
        result = pi.Result()

        def emit(piece):
            result.text += piece
            show(result)

        result.state = reply(text, emit, cancelled)
        return result

    monkeypatch.setattr(pi, "configured", lambda provider="", model="": STAND_IN)
    monkeypatch.setattr(pi, "answer", answer)


def send(chat, turn):
    """Submit a question with the yes that the page gives."""
    secret = b"s" * 32
    turn.consent = chat.confirmation(turn, chat.preview(turn)[0], secret)
    chat.submit(turn, secret)


def ask(client, data, project=None):
    """The same over the pages' addresses: see the exact text, then send."""
    where = f"?project={project}" if project else ""
    shown = client.post("/chat/preview" + where, json=data)
    assert shown.status_code == 200, shown.text
    sent = dict(data, consent=shown.json()["consent"])
    return client.post("/chat/turns" + where, json=sent)
