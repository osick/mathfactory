"""`mathfactory open` and the window (ADR 0015, amendment of 17 December 2026).

The window is the product; the browser only with --browser. Without a window
the command says what to do and serves nothing.
"""

import sys
import time
from pathlib import Path

import pytest
import uvicorn

from mathfactory import __main__ as cli
from mathfactory import window


def executable(path: Path, body: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!{sys.executable}\nimport sys\n{body}\n")
    path.chmod(0o755)
    return path


@pytest.fixture
def bare(tmp_path, monkeypatch):
    """A computer without Math Factory: a window that is really installed on
    this one, in /opt or /Applications, is not seen."""
    real = window.installed
    monkeypatch.setattr(
        window,
        "installed",
        lambda *a: [p for p in real(*a) if p.is_relative_to(tmp_path)],
    )
    return real


def test_the_window_is_found_where_it_is_installed(tmp_path, bare):
    home = tmp_path / "home"
    nowhere = tmp_path / "checkout"
    find = lambda env={}, platform="linux": window.locate(env, home, platform, nowhere)
    assert find() is None
    # Linux: the newest AppImage in ~/Applications, before that a command.
    older = executable(home / "Applications/MathFactory-0.1.0-x86_64.AppImage")
    newer = executable(home / "Applications/MathFactory-0.2.0-x86_64.AppImage")
    (home / "Applications/MathFactory-0.3.0-x86_64.AppImage").write_text("")
    assert find() == [str(newer)]
    assert older != newer
    # The package for Ubuntu and Debian puts it into /opt.
    deb = Path("/opt/Math Factory/mathfactory-window")
    assert deb in bare(home, "linux")
    command = executable(home / ".local/bin/mathfactory-window")
    assert find() == [str(command)]
    # macOS: the application bundle.
    bundle = Path("/Applications/Math Factory.app/Contents/MacOS/Math Factory")
    assert bundle in bare(home, "darwin")
    app = executable(home / "Applications/Math Factory.app/Contents/MacOS/Math Factory")
    assert find(platform="darwin") == [str(app)]
    # MF_WINDOW names it, as an absolute path only, and wins.
    named = executable(tmp_path / "w")
    assert find({"MF_WINDOW": str(named)}) == [str(named)]
    assert find({"MF_WINDOW": "w"}) is None
    assert find({"MF_WINDOW": str(tmp_path / "absent")}) is None


def test_the_newest_version_is_chosen_not_the_last_name(tmp_path):
    names = ["0.10.0", "0.9.0", "0.9.0-rc.1", "0.9.0-beta.2", "0.9.0-alpha.10"]
    names += ["0.9.0-alpha.9"]
    files = [f"MathFactory-{n}-x86_64.AppImage" for n in names]
    files.append("MathFactory-mine.AppImage")
    for name in reversed(files):
        executable(tmp_path / "Applications" / name)
    found = window.installed(tmp_path, "linux")
    assert [p.name for p in found[2:]] == files


@pytest.mark.parametrize(
    "platform, resources, program",
    [
        ("linux", "opt/Math Factory/resources", "opt/Math Factory/mathfactory-window"),
        (
            "darwin",
            "Math Factory.app/Contents/Resources",
            "Math Factory.app/Contents/MacOS/Math Factory",
        ),
    ],
)
def test_the_installed_command_finds_the_pi_beside_it(
    tmp_path, platform, resources, program
):
    """In a terminal, and on WSL2, no window tells it where they are."""
    prefix = tmp_path / resources / "runtime/lib/python"
    prefix.mkdir(parents=True)
    assert window.beside(prefix, platform) == {}
    pi = executable(tmp_path / resources / "pi/bin/pi")
    assert window.beside(prefix, platform) == {}
    node = executable(tmp_path / program)
    assert window.beside(prefix, platform) == {
        "MF_WINDOW_PI": str(pi),
        "MF_WINDOW_NODE": str(node),
    }
    # Another Python in the same folder is not the one that was brought along.
    assert window.beside(tmp_path / resources / "venv", platform) == {}
    pi.chmod(0o644)
    assert window.beside(prefix, platform) == {}


def test_what_the_window_says_goes_before_what_lies_beside(monkeypatch):
    found = {"MF_WINDOW_PI": "/found/pi", "MF_WINDOW_NODE": "/found/node"}
    monkeypatch.setattr(window, "beside", lambda: found)
    seen = {}
    monkeypatch.setattr(
        cli.doctor, "main", lambda args: seen.update(cli.os.environ) or 0
    )
    # Set first, so that monkeypatch takes away what the command puts there.
    for name in found:
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    assert cli.main(["doctor"]) == 0
    assert {name: seen[name] for name in found} == found
    # One of the two alone is a choice as well: they belong together.
    monkeypatch.delenv("MF_WINDOW_NODE")
    monkeypatch.setenv("MF_WINDOW_PI", "/told/pi")
    seen.clear()
    assert cli.main(["doctor"]) == 0
    assert seen["MF_WINDOW_PI"] == "/told/pi" and "MF_WINDOW_NODE" not in seen


def test_a_checkout_runs_its_own_window_with_electron(tmp_path, bare):
    checkout = tmp_path / "checkout"
    (checkout / "desktop").mkdir(parents=True)
    electron = executable(checkout / "desktop/node_modules/.bin/electron")
    assert window.locate({}, tmp_path / "home", "linux", checkout) is None
    (checkout / "desktop/main.js").write_text("")
    assert window.locate({}, tmp_path / "home", "linux", checkout) == [
        str(electron),
        str(checkout / "desktop"),
    ]


def test_the_window_is_told_the_folders_and_the_choices():
    assert window.arguments([], False, None) == ["--"]
    assert window.arguments([Path("/p/-odd")], True, Path("/bin/mh")) == [
        "--partner",
        "--mh=/bin/mh",
        "--",
        "/p/-odd",
    ]


def test_the_window_outlives_the_command(tmp_path):
    seen = tmp_path / "args.txt"
    start = executable(
        tmp_path / "window",
        f"import os, time\ntime.sleep(0.3)\nopen({str(seen)!r}, 'w').write("
        "repr((sys.argv[1:], os.getsid(0) == os.getpid())))",
    )
    window.start([str(start)], ["--", "/a b"])
    for _ in range(50):
        if seen.exists() and seen.read_text():
            break
        time.sleep(0.1)
    # Its own session: closing the terminal does not close the window.
    assert seen.read_text() == repr((["--", "/a b"], True))


@pytest.fixture
def opening(tmp_path, monkeypatch):
    """`mathfactory open` with a stand-in window and no server."""
    mh = executable(tmp_path / "bin/mh")
    started: list = []
    monkeypatch.setattr(window, "start", lambda c, a: started.append((c, a)))
    monkeypatch.setattr(window, "locate", lambda: ["/opt/window"])
    monkeypatch.setattr(
        uvicorn.Server, "run", lambda *a, **k: pytest.fail("nothing is served")
    )
    monkeypatch.setenv("MF_DATA", str(tmp_path / "data"))
    return mh, started


def test_open_hands_the_folders_to_the_window(tmp_path, opening, capsys, monkeypatch):
    mh, started = opening
    project = tmp_path / "project"
    project.mkdir()
    (project / "mh.toml").write_text("")
    assert cli.main(["open", str(project), "--mh", str(mh), "--partner"]) == 0
    assert started == [
        (["/opt/window"], ["--partner", f"--mh={mh.absolute()}", "--", str(project)])
    ]
    assert "opens in its window" in capsys.readouterr().out
    # Inside a project and without a folder: that project.
    monkeypatch.chdir(project)
    assert cli.main(["open", "--mh", str(mh)]) == 0
    assert started[-1][1] == [f"--mh={mh.absolute()}", "--", str(project)]
    # Elsewhere: no folder; the window shows the projects opened before.
    monkeypatch.chdir(tmp_path)
    assert cli.main(["open", "--mh", str(mh)]) == 0
    assert started[-1][1] == [f"--mh={mh.absolute()}", "--"]


def test_without_a_window_open_says_what_to_do(tmp_path, opening, capsys, monkeypatch):
    mh, started = opening
    monkeypatch.setattr(window, "locate", lambda: None)
    assert cli.main(["open", "--mh", str(mh)]) == 1
    err = capsys.readouterr().err
    assert "window is not installed" in err and "mathfactory open --browser" in err
    assert started == []


def test_open_refuses_what_does_not_fit_the_window(tmp_path, opening, capsys):
    mh, started = opening
    assert cli.main(["open", str(tmp_path / "absent"), "--mh", str(mh)]) == 1
    assert "No such folder" in capsys.readouterr().err
    for wrong in (
        ["--port", "8800"],
        # Retired: Settings choose the providers (ADR 0019).
        ["--partner", "--providers"],
        ["--browser", "--no-browser"],
    ):
        with pytest.raises(SystemExit):
            cli.main(["open", "--mh", str(mh), *wrong])
    assert "--port goes with --browser" in capsys.readouterr().err
    assert started == []


def test_open_without_mathharness_names_the_doctor(tmp_path, opening, capsys):
    _, started = opening
    assert cli.main(["open", "--mh", str(tmp_path / "nope")]) == 1
    assert "mathfactory doctor" in capsys.readouterr().err
    assert started == []


def test_the_help_names_the_window_and_the_browser(capsys):
    with pytest.raises(SystemExit):
        cli.main(["open", "--help"])
    shown = capsys.readouterr().out
    assert "--browser" in shown and "window" in shown
    assert cli.main([]) == 0
    assert "mathfactory open --browser" in capsys.readouterr().out


def test_the_doctor_reports_the_window(monkeypatch):
    from mathfactory import doctor, local

    found: list = []
    monkeypatch.setattr(window, "locate", lambda: None)
    doctor.desktop(found, "Linux")
    (check,) = found
    assert check.state == doctor.WARNING and "--browser" in check.hint
    # A missing window is no missing requirement: the browser still works.
    assert "Missing" not in doctor.report(found, Path("/data"))
    monkeypatch.setattr(window, "locate", lambda: ["/opt/window"])
    found.clear()
    doctor.desktop(found, "macOS")
    assert (found[0].state, found[0].detail) == (doctor.OK, "/opt/window")
    found.clear()
    doctor.desktop(found, "WSL2")
    assert found[0].state == doctor.OK and "browser" in found[0].detail
    assert local.platform_name() in ("Linux", "macOS", "WSL2", "Windows")
