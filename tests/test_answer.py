"""Questions through pi (ADR 0025): the exact text, no tools, the chosen model."""

import time

import pytest

import bench
from mathfactory.partner import pi
from test_pi import alone, choice, place  # noqa: F401 - a fixture

real = pytest.mark.skipif(bool(bench.WHY_NOT), reason=bench.WHY_NOT or "installed")


@real
def test_the_model_gets_the_text_and_no_tool(place):  # noqa: F811
    scripted, _ = place({"why": ["Because consecutive squares differ so."]})
    seen = []
    result = pi.answer(
        choice(),
        "Why is it a square?",
        cancelled=lambda: False,
        show=lambda r: seen.append(r.text),
    )
    assert (result.state, result.reason) == ("complete", "")
    assert result.text == "Because consecutive squares differ so." and seen
    assert result.usd == 1.5
    (request,) = scripted.requests
    assert not request.get("tools")
    system, user = request["messages"]
    assert user["content"][0]["text"] == "Why is it a square?"
    # Our one line, the name of the model and the empty folder. No project.
    assert system["content"].startswith(pi.ANSWERING)
    assert "Sums of odd numbers" not in str(request) and len(system["content"]) < 400


@real
def test_another_model_is_never_used(place):  # noqa: F811
    scripted, _ = place({"why": ["No."]})
    result = pi.answer(choice(model="scripted"), "why", cancelled=lambda: False)
    assert result.state == "failed" and "does not offer the model" in result.reason
    assert scripted.requests == []


def test_stop_and_the_limit_end_an_answer(tmp_path):
    slow = bench.stand_in_pi(tmp_path, "order()\ntime.sleep(60)\n")
    start = time.monotonic()
    result = pi.answer(
        choice(slow), "why", cancelled=lambda: time.monotonic() - start > 0.5
    )
    assert result.state == "cancelled"
    result = pi.answer(choice(slow), "why", cancelled=lambda: False, seconds=0.5)
    assert result.state == "timeout"


def test_keys_of_the_shell_do_not_reach_a_claude_plan(monkeypatch, tmp_path):
    for name in pi.KEYS:
        monkeypatch.setenv(name, "x")
    assert not set(pi.KEYS) & set(pi.environment("/a/pi", "mh", pi.BRIDGE))
    assert set(pi.KEYS) <= set(pi.environment("/a/pi", "mh", "anthropic"))


def test_the_extension_is_loaded_beside_pi_math(tmp_path):
    body = "message = order()\n"
    told = tmp_path / "told"
    program = bench.stand_in_pi(
        tmp_path, f"open({str(told)!r},'w').write(' '.join(sys.argv))\n{body}"
    )
    chosen = pi.Choice(
        program, bench.PROVIDER, bench.MODEL, extension=tmp_path / "bridge"
    )
    pi.answer(chosen, "why", cancelled=lambda: False, seconds=1)
    words = told.read_text()
    assert f"-e {tmp_path / 'bridge'}" in words and "--no-extensions" in words


def test_the_pi_of_the_window_runs_on_its_own_node(monkeypatch, tmp_path):
    program = tmp_path / "pi"
    program.write_text('#!/bin/sh\necho "9.9 on $MF_WINDOW_NODE"\n')
    program.chmod(0o755)
    node = tmp_path / "window"
    node.write_text(
        '#!/bin/sh\n[ "$ELECTRON_RUN_AS_NODE" = 1 ] && echo v24.1.0 || echo window\n'
    )
    node.chmod(0o755)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv(pi.WINDOW, str(program))
    monkeypatch.setenv(pi.WINDOW_NODE, str(node))
    assert pi.versions(program) == f"pi 9.9 on {node}, Node v24.1.0"
    # Another pi does not learn of it.
    assert pi.WINDOW_NODE not in pi.environment("/other/pi", "mh")
