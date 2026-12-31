"""Signing in from Settings (ADR 0025). With the real pi, but only the part
that saves a key: no provider is signed in to and none is asked."""

import json
import time

import pytest

import bench
from mathfactory.partner import pi, signin
from test_pi import alone

real = pytest.mark.skipif(bool(bench.WHY_NOT), reason=bench.WHY_NOT or "installed")
SECRET = "not-a-real-key-7f3a"


def until(sign, wanted, seconds=40):
    limit = time.monotonic() + seconds
    while time.monotonic() < limit:
        view = sign.view()
        if wanted(view):
            return view
        time.sleep(0.05)
    raise AssertionError(sign.view())


@real
def test_who_can_be_signed_in_to(tmp_path, monkeypatch):
    alone(monkeypatch, bench.home(tmp_path))
    found = {p["id"]: p["ways"] for p in signin.providers(bench.PI)}
    assert found["openai-codex"] == ["oauth"]
    assert found["deepseek"] == ["api_key"]
    # pi.math's own provider is there, and no sign-in with a Claude plan.
    assert found["openmath"] == ["api_key"]
    assert found["anthropic"] == ["api_key"]


@real
def test_a_key_goes_to_pi_and_nowhere_else(tmp_path, monkeypatch):
    env = bench.home(tmp_path)
    alone(monkeypatch, env)
    sign = signin.SignIn()
    sign.start(bench.PI, "deepseek", "api_key")
    view = until(sign, lambda v: v["question"] or v["state"] != "running")
    asked = view["question"]
    assert asked["type"] == "secret" and "key" in asked["message"].lower()
    with pytest.raises(ValueError, match="A sign-in is running"):
        sign.start(bench.PI, "openai", "api_key")
    with pytest.raises(ValueError, match="no longer open"):
        sign.answer("other", SECRET)
    sign.answer(asked["id"], SECRET)
    view = until(sign, lambda v: v["state"] != "running")
    assert view["state"] == "done", view
    assert SECRET not in json.dumps(view) and SECRET not in str(vars(sign))
    stored = tmp_path / "agent/auth.json"
    assert SECRET in stored.read_text() and stored.stat().st_mode & 0o077 == 0
    holding = [
        p
        for p in tmp_path.rglob("*")
        if p.is_file() and SECRET in p.read_text("latin1")
    ]
    assert holding == [stored]
    assert any(m["provider"] == "deepseek" for m in pi.models(bench.PI))


@real
def test_cancel_saves_nothing(tmp_path, monkeypatch):
    alone(monkeypatch, bench.home(tmp_path))
    sign = signin.SignIn()
    sign.start(bench.PI, "deepseek", "api_key")
    until(sign, lambda v: v["question"])
    sign.cancel()
    assert until(sign, lambda v: v["state"] != "running")["state"] == "cancelled"
    stored = tmp_path / "agent/auth.json"
    assert not stored.exists() or "deepseek" not in stored.read_text()


@real
def test_a_claude_plan_is_not_offered(tmp_path, monkeypatch):
    alone(monkeypatch, bench.home(tmp_path))
    sign = signin.SignIn()
    sign.start(bench.PI, "anthropic", "oauth")
    view = until(sign, lambda v: v["state"] != "running")
    assert view["state"] == "failed" and "does not offer" in view["reason"]


def test_what_is_no_provider_is_refused(tmp_path):
    sign = signin.SignIn()
    for provider, kind in (("a b", "api_key"), ("/x", "oauth"), ("openai", "other")):
        with pytest.raises(ValueError, match="Unknown sign-in"):
            sign.start(tmp_path / "pi", provider, kind)


def test_the_page_gets_words_codes_and_safe_links(tmp_path):
    body = """
order()
def tell(**e):
    say(type="extension_ui_request", id="n", method="notify", message=json.dumps(e))
tell(type="auth_url", url="https://example.invalid/a", instructions="Open it.")
tell(type="device_code", userCode="AB-12", verificationUri="javascript:alert(1)")
say(type="extension_ui_request", id="q1", method="select", options=["One", "Two"],
    title=json.dumps({"type": "select", "message": "Which?"}))
given = hear()
tell(type="end", failed="You chose " + given["value"])
hear()
"""
    program = bench.stand_in_pi(tmp_path, body)
    sign = signin.SignIn()
    sign.start(program, "openai", "oauth")
    view = until(sign, lambda v: v["question"])
    assert view["said"] == [
        {"text": "Open it.", "code": "", "url": "https://example.invalid/a"},
        {"text": "", "code": "AB-12", "url": ""},
    ]
    with pytest.raises(ValueError, match="Choose one"):
        sign.answer("q1", "Three")
    sign.answer("q1", "Two")
    view = until(sign, lambda v: v["state"] != "running")
    assert (view["state"], view["reason"]) == ("failed", "You chose Two")
