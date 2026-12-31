"""The local application: data folder, `mathfactory open` and `mathfactory doctor`.
The server itself is never started."""

import json
import os
import re
import socket
import subprocess
import sys
import threading
from pathlib import Path

import pytest
import uvicorn

from mathfactory import __main__ as cli
from mathfactory import doctor, local

SNAPSHOT = (Path(__file__).parent / "fixtures/erdos-excerpt.json").read_text()


def project(root, folder, name=None, lean=None):
    path = root / folder
    path.mkdir(parents=True)
    (path / "mh.toml").write_text((f'name = "{name}"\n' if name else "") + (lean or ""))
    return path


def executable(folder, name, body):
    folder.mkdir(exist_ok=True)
    script = folder / name
    script.write_text(f"#!{sys.executable}\nimport sys\n{body}\n")
    script.chmod(0o700)
    return script


@pytest.fixture
def mh(tmp_path):
    return executable(
        tmp_path / "bin",
        "mh",
        "if sys.argv[1:] == ['--version']:\n    print('mathharness 1.0.0a3')\n"
        f"else:\n    sys.stdout.write({SNAPSHOT!r})",
    )


# --- Data folder and project records -------------------------------------


def test_the_data_folder_follows_each_platform(tmp_path):
    home = tmp_path / "home"
    assert local.data_home({}, "Linux", home) == home / ".local/share/mathfactory"
    assert local.data_home({"XDG_DATA_HOME": "/srv/data"}, "Linux", home) == Path(
        "/srv/data/mathfactory"
    )
    # A relative XDG value is invalid by the specification and is ignored.
    assert (
        local.data_home({"XDG_DATA_HOME": "data"}, "Linux", home)
        == home / ".local/share/mathfactory"
    )
    assert (
        local.data_home({}, "Darwin", home)
        == home / "Library/Application Support/mathfactory"
    )
    assert local.data_home({"APPDATA": "C:/Users/a"}, "Windows", home) == Path(
        "C:/Users/a/mathfactory"
    )
    assert (
        local.data_home({"MF_DATA": "~/x"}, "Darwin", home) == Path("~/x").expanduser()
    )


def test_wsl_is_told_apart_from_linux(tmp_path):
    release = tmp_path / "osrelease"
    release.write_text("5.15.167.4-microsoft-standard-WSL2\n")
    assert local.wsl(release)
    release.write_text("5.14.21-150500.55.88-default\n")
    assert not local.wsl(release)
    assert not local.wsl(tmp_path / "absent")
    assert local.platform_name("Linux", True) == "WSL2"
    assert local.platform_name("Linux", False) == "Linux"
    assert local.platform_name("Darwin") == "macOS"


def test_project_names_are_short_safe_and_distinct(tmp_path):
    taken: set[str] = set()
    named = project(tmp_path, "a", "erdos-straus")
    other = project(tmp_path, "b/erdos-straus")
    odd = project(tmp_path, "Über Folder!")
    assert local.project_id(named, taken) == "erdos-straus"
    assert local.project_id(other, taken) == "erdos-straus-2"
    assert local.project_id(odd, taken) == "ber-Folder"
    empty = tmp_path / "---"
    empty.mkdir()
    assert local.project_id(empty, taken) == "project"
    with pytest.raises(ValueError, match="no mh.toml"):
        local.settings(empty)
    (empty / "mh.toml").write_text("name = [")
    with pytest.raises(ValueError, match="Unreadable mh.toml"):
        local.settings(empty)


def test_opened_projects_are_remembered_privately(tmp_path):
    data = tmp_path / "data"
    one, two = project(tmp_path, "one"), project(tmp_path, "two")
    place = local.remember(data, one)
    local.remember(data, two)
    assert place == local.folder(data, one) and place.name.startswith("one-")
    for step in (data, data / "projects", place):
        assert step.stat().st_mode & 0o777 == 0o700
    assert (place / "project.json").stat().st_mode & 0o777 == 0o600
    paths = [e["path"] for e in local.recent(data)]
    assert sorted(paths) == [str(one), str(two)]
    # A moved project and a damaged record are left out.
    (two / "mh.toml").unlink()
    two.rmdir()
    (data / "projects" / "broken").mkdir()
    (data / "projects" / "broken" / "project.json").write_text("{")
    assert [e["path"] for e in local.recent(data)] == [str(one)]


def test_the_trusted_executable_is_found_by_name_or_path(tmp_path, mh, monkeypatch):
    monkeypatch.setenv("PATH", str(mh.parent))
    assert local.find_mh(None, {}) == mh
    assert local.find_mh(str(mh), {}) == mh
    assert local.find_mh(None, {"MF_MH": str(mh)}) == mh
    assert local.find_mh(str(tmp_path / "absent"), {}) is None
    monkeypatch.setenv("PATH", str(tmp_path))
    assert local.find_mh(None, {}) is None
    mh.chmod(0o600)
    assert local.find_mh(str(mh), {}) is None


def test_the_forwarding_page_is_private_and_escaped(tmp_path):
    page = local.launch_page(tmp_path, 'http://127.0.0.1:1/#a"b<c')
    assert page.stat().st_mode & 0o777 == 0o600
    text = page.read_text()
    assert "a&quot;b&lt;c" in text and 'a"b' not in text
    # A second launch replaces it.
    assert local.launch_page(tmp_path, "http://x/#y").read_text().count("#y") == 2


# --- mathfactory open -----------------------------------------------------


@pytest.fixture
def opened(monkeypatch, tmp_path):
    """Run `mathfactory open` and keep what it would have served and opened."""
    monkeypatch.setenv("MF_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(local, "wsl", lambda: False)
    seen: dict = {"browsed": []}

    def run(self, sockets):
        seen["app"] = self.config.app
        seen["port"] = sockets[0].getsockname()[1]
        self.started = True
        if "thread" in seen:
            seen.pop("thread").join(timeout=5)

    real = threading.Thread

    def thread(*args, **kwargs):
        made = real(*args, **kwargs)
        seen["thread"] = made
        return made

    monkeypatch.setattr(uvicorn.Server, "run", run)
    monkeypatch.setattr(cli.threading, "Thread", thread)
    monkeypatch.setattr(
        cli.webbrowser, "open", lambda uri: seen["browsed"].append(uri) or True
    )

    def go(*argv):
        # The server and the browser; the window has tests of its own.
        argv = tuple(map(str, argv))
        shown = () if "--no-browser" in argv else ("--browser",)
        seen["code"] = cli.main(["open", *shown, *argv])
        return seen

    return go


def test_open_serves_the_project_behind_a_private_link(
    opened, tmp_path, mh, capsys, client_for
):
    repository = project(tmp_path, "work", "demo")
    seen = opened(repository, "--mh", mh)
    assert seen["code"] == 0
    out = capsys.readouterr().out
    link = next(line for line in out.splitlines() if line.startswith("http://"))
    host, token = link[len("http://") :].split("/#")
    assert host == f"127.0.0.1:{seen['port']}" and len(token) >= 40
    assert f"demo: {repository}" in out
    client = client_for(seen["app"], base_url="http://" + host)
    # The page loads, the data needs the link, and only on its own address.
    assert client.get("/").status_code == 200
    assert client.get("/api/projects").status_code == 401
    auth = {"Authorization": "Bearer " + token}
    assert client.get("/api/projects", headers=auth).json() == [{"id": "demo"}]
    assert client.get("/api/projects/demo/snapshot", headers=auth).status_code == 200
    stranger = {**auth, "Host": "attacker.example"}
    assert client.get("/api/projects", headers=stranger).status_code == 403
    elsewhere = {**auth, "Origin": "http://attacker.example"}
    assert client.get("/api/projects", headers=elsewhere).status_code == 403
    assert client.post("/api/projects/demo/snapshot", headers=auth).status_code == 405
    response = client.get("/api/projects", headers=auth)
    assert response.headers["cache-control"] == "no-store"
    # The browser got a private forwarding page, not the link, and it is gone.
    [uri] = seen["browsed"]
    assert uri.startswith("file://") and token not in uri
    assert not Path(uri[len("file://") :]).exists()
    assert local.recent(tmp_path / "data")[0]["path"] == str(repository)


def test_open_takes_the_current_folder_and_several_projects(
    opened, tmp_path, mh, monkeypatch, capsys, client_for
):
    here = project(tmp_path, "here", "same")
    there = project(tmp_path, "there", "same")
    monkeypatch.chdir(here)
    seen = opened("--mh", mh, "--no-browser")
    assert seen["browsed"] == [] and "same: " + str(here) in capsys.readouterr().out
    seen = opened(here, there, "--mh", mh, "--no-browser")
    token = capsys.readouterr().out.split("/#")[1].split()[0]
    client = client_for(seen["app"], base_url=f"http://127.0.0.1:{seen['port']}")
    listed = client.get("/api/projects", headers={"Authorization": "Bearer " + token})
    assert listed.json() == [{"id": "same"}, {"id": "same-2"}]


def test_open_on_wsl_leaves_the_browser_to_windows(
    opened, tmp_path, mh, monkeypatch, capsys
):
    monkeypatch.setattr(local, "wsl", lambda: True)
    seen = opened(project(tmp_path, "w"), "--mh", mh)
    assert seen["browsed"] == []
    assert "browser on Windows" in capsys.readouterr().out


def test_open_on_wsl_is_the_browser_with_the_partner(
    opened, tmp_path, mh, monkeypatch, capsys
):
    """The window has the Partner on unless it is switched off; so has this."""
    monkeypatch.setattr(local, "wsl", lambda: True)
    monkeypatch.setattr(cli, "open_window", lambda args: pytest.fail("no window"))
    seen = {}
    monkeypatch.setattr(cli, "open_projects", lambda args: seen.update(vars(args)) or 0)
    assert cli.main(["open", "--port", "8800"]) == 0
    assert seen["browser"] and seen["partner"] and seen["port"] == 8800
    # What was asked for by name stays as it was asked.
    for shown in ("--browser", "--no-browser"):
        assert cli.main(["open", shown]) == 0
        assert not seen["partner"]


def test_open_moves_to_a_free_port_unless_one_was_chosen(
    opened, tmp_path, mh, monkeypatch, capsys
):
    repository = project(tmp_path, "p")
    busy = socket.socket()
    busy.bind(("127.0.0.1", 0))
    busy.listen()
    port = busy.getsockname()[1]
    monkeypatch.setattr(
        cli,
        "bind",
        lambda p, fixed, real=cli.bind: real(port if p == 8765 else p, fixed),
    )
    try:
        seen = opened(repository, "--mh", mh, "--no-browser")
        assert seen["code"] == 0 and seen["port"] != port
        seen = opened(repository, "--mh", mh, "--no-browser", "--port", port)
        assert seen["code"] == 1
        assert f"Port {port} is in use" in capsys.readouterr().err
    finally:
        busy.close()


def test_the_link_works_as_soon_as_it_is_printed():
    """The desktop window follows the link at once. The place listens before
    the server runs, so the connection waits instead of being refused."""
    sock = cli.bind(0, True)
    try:
        with socket.create_connection(sock.getsockname(), timeout=2):
            pass
    finally:
        sock.close()


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["{empty}"], "no mh.toml"),
        (["{absent}"], "No such folder"),
        (["{project}", "--mh", "{absent}"], "was not found"),
    ],
)
def test_open_refuses_what_it_cannot_read(opened, tmp_path, mh, capsys, argv, message):
    (tmp_path / "empty").mkdir()
    names = {
        "empty": tmp_path / "empty",
        "absent": tmp_path / "absent",
        "project": project(tmp_path, "ok"),
    }
    argv = [a.format(**names) for a in argv]
    if "--mh" not in argv:
        argv += ["--mh", str(mh)]
    seen = opened(*argv)
    assert seen["code"] == 1 and "app" not in seen
    assert message in capsys.readouterr().err


def test_open_refuses_a_port_out_of_range(opened, tmp_path, mh):
    with pytest.raises(SystemExit) as stop:
        opened(project(tmp_path, "p"), "--mh", mh, "--port", 80)
    assert stop.value.code == 2


def test_the_command_shows_the_product_and_hides_development(monkeypatch, capsys):
    served = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **o: served.append(o))
    assert cli.main([]) == 0
    shown = capsys.readouterr().out
    assert "mathfactory open" in shown and "mathfactory doctor" in shown
    assert "--project" not in shown.split("For development")[0]
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    assert "{open,doctor}" in capsys.readouterr().out
    # The old form names its new place instead of starting a server.
    with pytest.raises(SystemExit) as stop:
        cli.main(["--project", "a=b"])
    assert stop.value.code == 2
    assert "mathfactory dev --project" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        cli.main(["dev", "--help"])
    assert "mathfactory dev" in capsys.readouterr().out
    assert served == []


def test_the_development_server_serves_named_projects(tmp_path, monkeypatch):
    served = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **o: served.append(o))
    root = project(tmp_path, "p")
    assert cli.main(["dev", "--project", f"p={root}", "--port", "8799"]) == 0
    assert served == [{"host": "127.0.0.1", "port": 8799}]


def test_a_private_link_needs_both_parts(tmp_path):
    from mathfactory.api import create_app

    with pytest.raises(ValueError, match="both"):
        create_app({}, token="x")


# --- mathfactory doctor ---------------------------------------------------


@pytest.fixture
def tools(tmp_path, monkeypatch, mh):
    """A PATH with Git, MathHarness and elan stand-ins and nothing else."""
    bin_ = mh.parent
    executable(bin_, "git", "print('git version 2.43.0')")
    executable(
        bin_,
        "elan",
        "if sys.argv[1:] == ['toolchain', 'list']:\n"
        "    print('leanprover/lean4:v4.33.1 (default)')\n"
        "    print('leanprover--lean4---v4.9.0')\n"
        "else:\n    print('elan 4.2.3')",
    )
    monkeypatch.setenv("PATH", str(bin_))
    monkeypatch.setenv("MF_DATA", str(tmp_path / "data"))
    monkeypatch.delenv("MF_MH", raising=False)
    return bin_


def checks(found):
    return {c.name: c.state for c in found}


def test_doctor_is_content_with_what_a_project_needs(tools, tmp_path, mh):
    lean = '[lean]\ndir = "formal"\n'
    repository = project(tmp_path, "p", "demo", lean)
    (repository / "formal").mkdir()
    (repository / "formal/lean-toolchain").write_text("leanprover/lean4:v4.33.1\n")
    (repository / "formal/lake-manifest.json").write_text(
        json.dumps({"packages": [{"name": "mathlib"}]})
    )
    built = repository / "formal/.lake/packages/mathlib/.lake/build/lib/lean"
    built.mkdir(parents=True)
    (built / "Mathlib.olean").write_bytes(b"")
    found = doctor.examine(repository, mh)
    states = checks(found)
    for name in ("Git", "MathHarness", "elan", "Project", "Lean toolchain"):
        assert states[name] == doctor.OK, name
    assert states["MathHarness reads it"] == doctor.OK
    assert states["Mathlib cache"] == doctor.OK
    assert states["pi, for the Partner"] == doctor.ABSENT
    # An older elan names the toolchain by its folder.
    (repository / "formal/lean-toolchain").write_text("leanprover/lean4:v4.9.0")
    assert checks(doctor.examine(repository, mh))["Lean toolchain"] == doctor.OK


def test_doctor_names_each_missing_piece_and_how_to_get_it(tools, tmp_path, mh):
    repository = project(tmp_path, "p", "demo")
    (repository / "lean").mkdir()
    (repository / "lean/lean-toolchain").write_text("leanprover/lean4:v4.40.0\n")
    (repository / "lean/lake-manifest.json").write_text(
        json.dumps({"packages": [{"name": "mathlib"}]})
    )
    (tools / "git").unlink()
    found = doctor.examine(repository, None)
    states = checks(found)
    assert states["Git"] == states["MathHarness"] == doctor.MISSING
    assert states["Lean toolchain"] == states["Mathlib cache"] == doctor.MISSING
    assert "MathHarness reads it" not in states
    text = doctor.report(found, tmp_path / "data")
    assert "elan toolchain install leanprover/lean4:v4.40.0" in text
    assert "lake exe cache get" in text
    assert "Missing: Git, MathHarness, Lean toolchain, Mathlib cache" in text
    # What only Lean proofs need is not called missing: nothing else waits for it.
    elan = doctor.Check("Lean", "elan", doctor.MISSING, "not found")
    assert doctor.summary([elan]) == [
        "Everything required is there.",
        "Only needed for Lean proofs: elan",
    ]


def test_doctor_reports_a_project_mathharness_cannot_read(tools, tmp_path):
    broken = executable(
        tools,
        "mh-broken",
        "print('mathharness 9')\nsys.exit(0 if sys.argv[1:] == ['--version'] else 3)",
    )
    repository = project(tmp_path, "p", "demo")
    states = checks(doctor.examine(repository, broken))
    assert states["MathHarness"] == doctor.OK
    assert states["MathHarness reads it"] == doctor.MISSING
    assert states["Lean toolchain"] == doctor.ABSENT
    assert checks(doctor.examine(tmp_path, broken))["Project"] == doctor.MISSING


def test_doctor_on_windows_points_to_wsl2(tools, monkeypatch):
    monkeypatch.setattr(local, "platform_name", lambda: "Windows")
    found = doctor.examine(None, None)
    platform = next(c for c in found if c.name == "Platform")
    assert platform.state == doctor.MISSING and "WSL2" in platform.hint
    assert not [c for c in found if c.name == "Sandbox for attempts"]


def test_doctor_command_reports_and_exits(tools, tmp_path, mh, monkeypatch, capsys):
    repository = project(tmp_path, "p", "demo")
    monkeypatch.chdir(repository)
    assert cli.main(["doctor", "--mh", str(mh)]) == 0
    out = capsys.readouterr().out
    assert "MathHarness reads it" in out and "Everything required is there." in out
    assert cli.main(["doctor", "--json", "--mh", str(tmp_path / "absent")]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["data"] == str(tmp_path / "data") and data["data_exists"] is False
    assert {"group", "name", "state", "detail", "hint"} <= set(data["checks"][0])
    # It installs and creates nothing.
    assert not (tmp_path / "data").exists()


def test_a_tool_that_hangs_or_fails_counts_as_absent(tmp_path):
    slow = executable(tmp_path / "bin", "slow", "sys.exit(2)")
    assert doctor.version([str(slow)]) is None
    assert doctor.version([str(tmp_path / "absent")]) is None


LINES_END_AT_CIRCLES = """() => {
  const steps = [...document.querySelectorAll(".bench-step")];
  const dot = (step) => step.querySelector(".bench-dot").getBoundingClientRect();
  return steps.slice(1).every((step, i) => {
    const line = getComputedStyle(step, "::before");
    const from = step.getBoundingClientRect().left + parseFloat(line.left);
    const to = from + parseFloat(line.width);
    return from >= dot(steps[i]).right - 1 && to <= dot(step).left + 1;
  });
}"""


@pytest.mark.skipif(
    not (os.getenv("MF_FIREFOX") and os.getenv("MF_MH") and os.getenv("MF_ERDOS")),
    reason="Opt-in: Firefox, MathHarness and the pinned example",
)
def test_an_opened_project_reads_in_the_browser_through_its_link(tmp_path):
    """The real command as a process, and a real browser on its private link."""
    from playwright.sync_api import expect, sync_playwright

    command = [sys.executable, "-m", "mathfactory", "open", os.environ["MF_ERDOS"]]
    command += ["--mh", os.environ["MF_MH"], "--no-browser"]
    source = str(Path(__file__).parents[1] / "src")
    environment = {**os.environ, "MF_DATA": str(tmp_path / "data")}
    environment["PYTHONPATH"] = os.pathsep.join(
        filter(None, [source, os.environ.get("PYTHONPATH")])
    )
    server = subprocess.Popen(
        command, stdout=subprocess.PIPE, text=True, env=environment
    )
    try:
        assert server.stdout is not None
        link = next(line.strip() for line in server.stdout if line.startswith("http"))
        home = link.split("#")[0]
        with sync_playwright() as pw:
            browser = pw.firefox.launch(executable_path=os.environ["MF_FIREFOX"])
            page = browser.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            # Without the link the page loads but gets no data.
            page.goto(home)
            expect(page.locator("#state")).to_contain_text(
                "Open the current private launch link"
            )
            page.goto(link)
            # The opened project opens in the Workbench, through the private link.
            expect(page).to_have_url(re.compile(r"#/erdos-straus/workbench/\w"))
            expect(page.locator(".bench-step")).to_have_count(7)
            expect(page.locator(".bench-step.done")).to_have_count(2)
            # The line between two stages ends at their circles, not inside one.
            assert page.evaluate(LINES_END_AT_CIRCLES)
            # The capability left the address and the tab keeps it.
            assert link.split("#")[1] not in page.url
            page.reload()
            expect(page.locator(".bench-step")).to_have_count(7)
            page.locator("#workspace").dispatch_event("click")
            expect(page).to_have_url(home + "#/erdos-straus/workspace/main")
            expect(page.locator("#reader h1")).to_have_text(
                "The Erdős–Straus conjecture"
            )
            page.click("#graph")
            page.wait_for_function(
                "() => window.graphUI && window.graphUI.cy && window.graphUI.cy.nodes().length > 0"
            )
            assert errors == []
            browser.close()
        assert (tmp_path / "data" / "projects").is_dir()
    finally:
        server.terminate()
        server.wait(timeout=10)
