"""Driving pi: an order, its questions, Stop and the time limit.

The model is a script on this computer (tests/bench.py). With pi and
MathHarness installed the tests run the real pi with the real package.
"""

import os
import time

import pytest

import bench
from mathfactory.partner import pi

real = pytest.mark.skipif(bool(bench.WHY_NOT), reason=bench.WHY_NOT or "installed")
fenced = pytest.mark.skipif(bool(bench.no_fence()), reason=bench.no_fence() or "there")


@pytest.fixture
def place(tmp_path, monkeypatch):
    """A practice project and a scripted model; `start(plans)` gives both."""
    models = []

    def start(plans, fence=False, **options):
        scripted = bench.ScriptedModel(plans)
        models.append(scripted)
        env = bench.home(tmp_path / "home", scripted.port, fence=fence)
        alone(monkeypatch, env)
        return scripted, bench.practice(tmp_path, env, **options)

    yield start
    for scripted in models:
        scripted.close()


def alone(monkeypatch, env):
    monkeypatch.setattr(pi, "_fences", {})
    for name in list(os.environ):
        monkeypatch.delenv(name)
    for name, value in env.items():
        monkeypatch.setenv(name, value)


def choice(program=None, **more):
    return pi.Choice(
        program=program or bench.PI,
        provider=more.get("provider", bench.PROVIDER),
        model=more.get("model", bench.MODEL),
    )


def order(project, message, *, answer=None, chosen=None, seconds=60, stop=None, **more):
    """One order to its end. Returns the result and what was asked."""
    asked = []

    def ask(question):
        asked.append(question)
        return answer(question) if answer else question.options[-1]

    result = pi.order(
        chosen or choice(),
        message,
        mh=bench.MH or "mh",
        folder=project,
        sessions=project.parent / "sessions",
        ask=ask,
        cancelled=stop or (lambda: False),
        seconds=seconds,
        **more,
    )
    return result, asked


@real
def test_an_order_writes_a_statement_and_says_what_it_did(place):
    scripted, project = place(
        {
            "step lemma": [
                ["write", {"path": "blueprint/step.md", "content": bench.STEP}],
                ["bash", {"command": "mh check"}],
                "I wrote the lemma and its proof.",
            ]
        }
    )
    result, asked = order(project, "Write the step lemma.")
    assert result.state == "complete" and result.reason == ""
    assert result.text == "I wrote the lemma and its proof."
    assert (project / "blueprint/step.md").read_text() == bench.STEP
    assert [(s["tool"], s["what"], s["refused"]) for s in result.steps] == [
        ("write", "blueprint/step.md", False),
        ("bash", "mh check", False),
    ]
    assert asked == []
    # MathHarness's own words for an agent stand before the model.
    system = str([m for m in scripted.requests[0]["messages"] if m["role"] != "user"])
    assert "mh " in system and "Sums of odd numbers" in system


@real
def test_a_question_reaches_the_person_and_no_means_no(place):
    _, project = place(
        {"count": [["bash", {"command": 'python3 -c \'open("x","w")\''}], "Done."]}
    )
    result, asked = order(project, "Please count.")
    assert "python3" in asked[0].title and asked[0].options[0] == "Yes, once"
    assert asked[0].options[-1] == "No"
    assert not (project / "x").exists() and result.steps[0]["refused"]
    result, asked = order(project, "Please count.", answer=lambda q: q.options[0])
    assert (project / "x").exists() and not result.steps[0]["refused"]


@real
@fenced
def test_with_the_sandbox_a_program_runs_unasked_and_is_kept_in(place, tmp_path):
    library = tmp_path / "library"
    library.mkdir()
    (library / "a.txt").write_text("built before")
    (tmp_path / "private.txt").write_text("a private line")
    _, project = place(
        {
            "count": [
                ["bash", {"command": f"cat {library}/a.txt > notes.md; python3 -V"}],
                ["bash", {"command": f"cat {tmp_path}/private.txt"}],
                ["bash", {"command": f"echo x > {library}/b.txt"}],
                "Done.",
            ]
        },
        fence=True,
    )
    assert pi.fence(bench.PI) == pi.Fence(True)
    result, asked = order(project, "Please count.", read=[library])
    assert asked == [] and result.state == "complete"
    assert [s["refused"] for s in result.steps] == [False, True, True]
    assert (project / "notes.md").read_text() == "built before"
    assert "a private line" not in str(result.steps)
    assert not (library / "b.txt").exists()


def test_the_sandbox_says_why_there_is_none(monkeypatch, tmp_path):
    alone(monkeypatch, {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)})
    said = ['{"up": false, "why": "bubblewrap (bwrap) not installed"}', None, '["x"]']
    monkeypatch.setattr(pi, "_node", lambda program: ("node", {}))
    monkeypatch.setattr(pi.doctor, "version", lambda command, env: said.pop(0))
    clock = [100.0]
    monkeypatch.setattr(pi.time, "monotonic", lambda: clock[0])
    found = pi.fence("pi")
    assert not found.up and "bwrap" in found.why
    # Remembered for a moment, then looked for again: it may be there now.
    assert pi.fence("pi") == found and len(said) == 2
    clock[0] += pi.AGAIN
    assert pi.fence("pi") == pi.Fence(False, "It could not be tried.")
    clock[0] += pi.AGAIN
    assert not pi.fence("pi").up and said == []


@real
def test_the_persons_own_word_is_refused(place):
    _, project = place(
        {
            "sign": [
                ["write", {"path": "blueprint/step.md", "content": bench.STEP}],
                ["bash", {"command": "mh sign step --yes"}],
                "I tried.",
            ]
        }
    )
    result, _ = order(project, "Write and sign it.", answer=lambda q: q.options[0])
    assert result.steps[1]["refused"]
    assert not list(project.glob("checks/**/*sign*"))


@real
def test_the_next_order_goes_on_with_the_conversation(place):
    scripted, project = place({"first": ["Noted."], "second": ["Yes."]})
    order(project, "The first order.")
    order(project, "The second order.")
    assert "The first order." in str(scripted.requests[-1]["messages"])


@real
def test_a_model_pi_does_not_offer_is_never_asked(place):
    scripted, project = place({"hello": ["Hello."]})
    result, _ = order(project, "Hello?", chosen=choice(model="another"))
    assert result.state == "failed" and "another" in result.reason
    assert scripted.requests == []


@real
def test_a_providers_refusal_is_passed_on(place):
    _, project = place({"hello": [None]})
    result, _ = order(project, "Hello?")
    assert result.state == "failed" and "the stand-in refuses" in result.reason


@real
def test_the_models_pi_offers(place):
    place({})
    found = pi.models(bench.PI)
    assert {"provider": "scripted", "id": "scripted-1", "name": "Scripted"} in found


# --- What pi does on a bad day, with a stand-in for it ----------------------


def bad(tmp_path, body, **more):
    project = tmp_path / "project"
    project.mkdir()
    program = bench.stand_in_pi(tmp_path, body)
    return order(project, "Go.", chosen=choice(program), **more)


def test_stop_ends_an_order_that_does_not_listen(tmp_path):
    begun = time.monotonic()
    result, _ = bad(
        tmp_path,
        """
        order()
        say(type="message_update", assistantMessageEvent={"type": "text_delta", "delta": "So far"})
        while True:
            time.sleep(1)
        """,
        stop=lambda: time.monotonic() > begun + 1,
    )
    assert result.state == "cancelled" and result.text == "So far"
    assert time.monotonic() - begun < 15


def test_the_time_limit_ends_an_order(tmp_path):
    result, _ = bad(tmp_path, "order()\nwhile True:\n    time.sleep(1)\n", seconds=1)
    assert result.state == "timeout"


def test_the_clock_stands_still_while_a_question_is_open(tmp_path):
    def slow(question):
        time.sleep(1.5)
        return "Yes, once"

    result, asked = bad(
        tmp_path,
        """
        order()
        say(type="extension_ui_request", id="q", method="select", title="May I?",
            options=["Yes, once", "No"])
        assert hear() == {"type": "extension_ui_response", "id": "q", "value": "Yes, once"}
        say(type="agent_settled", aborted=False)
        """,
        seconds=1,
        answer=slow,
    )
    assert result.state == "complete" and asked[0].title == "May I?"


def test_a_question_that_is_no_choice_is_closed(tmp_path):
    result, asked = bad(
        tmp_path,
        """
        order()
        say(type="extension_ui_request", id="q", method="input", title="Your key?")
        assert hear() == {"type": "extension_ui_response", "id": "q", "cancelled": True}
        say(type="agent_settled", aborted=False)
        """,
    )
    assert result.state == "complete" and asked == []


@pytest.mark.parametrize(
    ("body", "said"),
    [
        ("sys.stderr.write('no such thing')\nsys.exit(3)", "no such thing"),
        ("order()\nprint('not json', flush=True)\ntime.sleep(30)", "cannot be read"),
        ("order()\nsys.exit(0)", "pi ended"),
        ("MODEL['id'] = 'other'\norder()\n", "scripted-1"),
    ],
)
def test_a_failure_says_why(tmp_path, body, said):
    result, _ = bad(tmp_path, body)
    assert result.state == "failed" and said in result.reason


def test_what_pi_is_given(tmp_path, monkeypatch):
    alone(
        monkeypatch,
        {"PATH": "/usr/bin", "OPENAI_API_KEY": "k", "MF_DATA": "/d", "GIT_DIR": "/g"},
    )
    env = pi.environment(tmp_path / "bin/pi", tmp_path / "mh/mh")
    # A key the person gave pi through the environment stays theirs to use.
    assert env["OPENAI_API_KEY"] == "k"
    # What points at Math Factory's own data or at another repository does not.
    assert "MF_DATA" not in env and "GIT_DIR" not in env
    assert env["MH_HEADLESS"] == "1" and env["MH_BIN"] == str(tmp_path / "mh/mh")
    assert env["PATH"].split(":")[:2] == [str(tmp_path / "mh"), str(tmp_path / "bin")]


def test_the_package_is_found_beside_the_program_or_in_the_checkout():
    assert (pi.package() / "extensions/math.ts").is_file()
