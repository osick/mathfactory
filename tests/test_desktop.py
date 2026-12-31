"""The desktop window (ADR 0015, step 2), opt-in: it needs Electron and Xvfb.

Set MF_ELECTRON to `desktop/node_modules/.bin/electron` (after `npm install`
in `desktop/`) and MF_MH to a MathHarness executable. The window runs on its
own virtual display, against this checkout's `mathfactory`.
"""

import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
pytestmark = pytest.mark.skipif(
    not (os.getenv("MF_ELECTRON") and os.getenv("MF_MH") and shutil.which("Xvfb")),
    reason="Set MF_ELECTRON and MF_MH, with Xvfb installed, for the desktop test",
)
IDENTITY = [
    "-c",
    "user.name=someone",
    "-c",
    "user.email=1+someone@users.noreply.github.com",
]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def display():
    number = 90 + os.getpid() % 9
    server = subprocess.Popen(
        ["Xvfb", f":{number}", "-screen", "0", "1440x900x24", "-nolisten", "tcp"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(0.5)
    yield f":{number}"
    server.terminate()
    server.wait(5)


@pytest.fixture
def project(tmp_path):
    """A copy of the pinned Erdős–Straus example as its own Git repository."""
    source = Path(os.getenv("MF_ERDOS") or ROOT / "tmp/projects/erdos-straus")
    if not (source / "mh.toml").is_file():
        pytest.skip("Set MF_ERDOS to the Erdős–Straus example")
    path = tmp_path / "erdos-straus"
    shutil.copytree(source, path)
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "copy"]):
        subprocess.run(
            ["git", *IDENTITY, "-C", str(path), *args], check=True, capture_output=True
        )
    return path


def test_the_window_opens_a_project(tmp_path, display, project):
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import expect, sync_playwright

    wrapper = tmp_path / "mathfactory"
    wrapper.write_text(
        f'#!/bin/sh\nPYTHONPATH="{ROOT / "src"}" exec "{sys.executable}" -m mathfactory "$@"\n'
    )
    wrapper.chmod(0o755)
    port = free_port()
    env = {
        **os.environ,
        "DISPLAY": display,
        "MF_COMMAND": str(wrapper),
        "MF_DATA": str(tmp_path / "data"),
        "MF_DESKTOP_DATA": str(tmp_path / "desktop"),
        "MF_DESKTOP_TRACE": "1",
        "MF_MH": os.environ["MF_MH"],
    }
    env.pop("WAYLAND_DISPLAY", None)
    app = subprocess.Popen(
        [
            os.environ["MF_ELECTRON"],
            "--no-sandbox",
            f"--remote-debugging-port={port}",
            str(ROOT / "desktop"),
        ],
        env={**env, "ELECTRON_ENABLE_LOGGING": "1"},
        stdout=(tmp_path / "window.log").open("w"),
        stderr=subprocess.STDOUT,
    )
    try:
        await_page(port, "http://127.0.0.1:", 60, tmp_path)
        with sync_playwright() as pw:
            for _ in range(100):
                try:
                    browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
                    break
                except PlaywrightError:
                    time.sleep(0.2)
            else:
                pytest.fail("The window did not start")
            page = None
            for _ in range(150):
                pages = [
                    p
                    for c in browser.contexts
                    for p in c.pages
                    if p.url.startswith("http://127.0.0.1:")
                ]
                if pages:
                    page = pages[0]
                    break
                time.sleep(0.2)
            assert page is not None, "The window never showed the local page"
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            # Started outside a project: the Projects area.
            expect(page.locator(".recent")).to_contain_text("Opened before")
            # The Partner switch before any project is open breaks nothing.
            page.click("#toggle")
            page.click("#toggle")
            # Only the window has a button for the system's folder dialog. It
            # is not pressed: nothing here could answer that dialog.
            page.get_by_role("button", name="New project…").click()
            asked = page.locator("dialog[open]")
            expect(asked.get_by_role("button", name="Choose a folder…")).to_be_visible()
            asked.locator(".action-close").click()
            page.fill("#recent-path", str(project))
            page.click(".recent-open button")
            expect(page.locator("#reader h1")).not_to_be_empty(timeout=30000)
            expect(page.locator("#projects")).to_have_value("erdos-straus")
            # The Partner is on by default in the window.
            expect(page.locator("#toggle")).to_be_visible()
            # The project opens in the Workbench. On every stage the window
            # itself stays put, and an item offers the window's editor and
            # the Partner. Open in editor is not pressed, as below.
            expect(page.locator("#workbench")).to_have_attribute("aria-pressed", "true")
            expect(page.locator(".bench-step")).to_have_count(7)
            for stage in page.evaluate(
                "() => [...document.querySelectorAll('[data-stage]')]"
                ".map((b) => b.dataset.stage)"
            ):
                page.click(f'[data-stage="{stage}"]')
                expect(page.locator(".bench-step.open button")).to_have_attribute(
                    "data-stage", stage
                )
                assert page.evaluate(
                    "() => document.documentElement.scrollHeight <= innerHeight"
                ), stage
            page.click('[data-stage="certificates"]')
            tools = page.locator(".bench-detail .bench-actions")
            expect(tools.get_by_text("Open in editor")).to_have_count(1)
            expect(tools.get_by_text("Ask the Partner about this")).to_have_count(1)
            # The Files area, with what only the window adds: Open in editor.
            # It is not pressed here: it would start VS Code on the real desktop.
            assert (
                page.evaluate("typeof window.mathfactoryDesktop.openInEditor")
                == "function"
            )
            assert page.evaluate("typeof window.require") == "undefined"
            page.click("#files")
            expect(page.locator(".fa-read h1").first).to_be_visible(timeout=15000)
            expect(page.locator(".fa-actions button")).to_have_text(
                ["Open in editor", "Copy path"]
            )
            # The window itself never scrolls: a formula far down in a
            # statement once made the whole page scroll, its header out of
            # sight (KaTeX's hidden copy for screen readers was placed
            # against the page instead of the reader). Chromium only.
            page.locator("#workspace").dispatch_event("click")
            taller = []
            for key in page.evaluate("() => [...nodes.keys()]"):
                page.evaluate("(key) => select(key)", key)
                expect(page.locator("#reader h1")).not_to_be_empty()
                height = page.evaluate(
                    "() => document.documentElement.scrollHeight - innerHeight"
                )
                if height > 0:
                    taller.append((key, height))
            assert taller == []
            # Help in the window also names the window's own shortcuts.
            page.click("#help")
            expect(page.locator(".help-keys")).to_contain_text("Open a project folder")
            # The page cannot navigate the window elsewhere.
            page.evaluate("location.href = 'https://example.org/'")
            time.sleep(0.5)
            assert page.url.startswith("http://127.0.0.1:")
            assert errors == []
            browser.close()
    finally:
        app.terminate()
        try:
            app.wait(10)
        except subprocess.TimeoutExpired:
            app.kill()
    # The server stopped with the window.
    assert not any(
        "mathfactory open" in line
        for line in subprocess.run(
            ["ps", "-eo", "args"], capture_output=True, text=True, check=False
        ).stdout.splitlines()
        if str(tmp_path) in line
    )


def await_page(port, prefix, timeout, tmp_path):
    """Wait until the window shows a page whose address starts with prefix,
    by the DevTools list itself. Playwright (1.66) does not list a page that
    loads only after it connected."""
    import json
    import urllib.request

    end = time.time() + timeout
    targets = []
    while time.time() < end:
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/json/list", timeout=2
            ) as answer:
                targets = json.load(answer)
        except OSError:
            targets = []
        if any(
            t.get("type") == "page" and t.get("url", "").startswith(prefix)
            for t in targets
        ):
            return
        time.sleep(0.2)
    pytest.fail(
        f"The window never showed {prefix}…; it showed "
        + repr([t.get("url", "")[:60] for t in targets])
        + told(tmp_path)
    )


def told(tmp_path):
    """The end of what the window wrote, for the failure message."""
    log = tmp_path / "window.log"
    return "\nwindow.log:\n" + log.read_text()[-6000:] if log.is_file() else ""


def attach(port, tmp_path, timeout=30.0, local=True):
    """Connect to a running window once it shows its page, and return
    (playwright, browser, page)."""
    await_page(port, "http://127.0.0.1:" if local else "file:", timeout, tmp_path)
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    end = time.time() + timeout
    while True:
        try:
            browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
            break
        except PlaywrightError:
            if time.time() > end:
                pw.stop()
                pytest.fail("The window did not start")
            time.sleep(0.2)
    while time.time() < end:
        pages = [
            p
            for c in browser.contexts
            for p in c.pages
            if p.url.startswith("http://127.0.0.1:" if local else "file:")
        ]
        if pages:
            return pw, browser, pages[0]
        time.sleep(0.2)
    pw.stop()
    pytest.fail("The window never showed its page")


def stop_pid(file):
    """Stop the window started through `mathfactory open` by the PID its
    starter wrote, and wait until it is gone."""
    pid = int(file.read_text())
    try:
        os.kill(pid, 15)
    except ProcessLookupError:
        return
    for _ in range(100):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    os.kill(pid, 9)


def test_open_hands_a_project_to_the_window(tmp_path, display, project):
    """`mathfactory open PROJECT` as a user types it: the command returns, and
    the window shows that project."""
    from playwright.sync_api import expect

    port = free_port()
    pid = tmp_path / "window.pid"
    starter = tmp_path / "window"
    starter.write_text(
        f'#!/bin/sh\necho $$ > "{pid}"\nexec "{os.environ["MF_ELECTRON"]}" '
        f'--no-sandbox --remote-debugging-port={port} "{ROOT / "desktop"}" "$@" '
        f'> "{tmp_path / "window.log"}" 2>&1\n'
    )
    starter.chmod(0o755)
    wrapper = tmp_path / "mathfactory"
    wrapper.write_text(
        f'#!/bin/sh\nPYTHONPATH="{ROOT / "src"}" exec "{sys.executable}" -m mathfactory "$@"\n'
    )
    wrapper.chmod(0o755)
    env = {
        **os.environ,
        "DISPLAY": display,
        "MF_WINDOW": str(starter),
        "MF_COMMAND": str(wrapper),
        "MF_DATA": str(tmp_path / "data"),
        "MF_DESKTOP_DATA": str(tmp_path / "desktop"),
        "MF_DESKTOP_TRACE": "1",
    }
    env.pop("WAYLAND_DISPLAY", None)
    done = subprocess.run(
        [str(wrapper), "open", str(project), "--mh", os.environ["MF_MH"]],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert "opens in its window" in done.stdout
    try:
        pw, browser, page = attach(port, tmp_path, 60)
        try:
            expect(page.locator("#projects")).to_have_value(
                "erdos-straus", timeout=30000
            )
            expect(page.locator("#reader h1")).not_to_be_empty()
        finally:
            browser.close()
            pw.stop()
    finally:
        stop_pid(pid)


def test_the_window_says_what_is_missing(tmp_path, display):
    """A server that cannot start: the window shows why and what the doctor
    says, and stays open to try again."""
    from playwright.sync_api import expect

    broken = tmp_path / "mathfactory"
    broken.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = doctor ]; then echo "Math Factory doctor"; '
        'echo "  MISSING  MathHarness"; exit 1; fi\n'
        'echo "mathfactory: MathHarness (mh) was not found." >&2\nexit 1\n'
    )
    broken.chmod(0o755)
    port = free_port()
    env = {
        **os.environ,
        "DISPLAY": display,
        "MF_COMMAND": str(broken),
        "MF_DESKTOP_DATA": str(tmp_path / "desktop"),
        "MF_DESKTOP_TRACE": "1",
    }
    env.pop("WAYLAND_DISPLAY", None)
    app = subprocess.Popen(
        [
            os.environ["MF_ELECTRON"],
            "--no-sandbox",
            f"--remote-debugging-port={port}",
            str(ROOT / "desktop"),
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        pw, browser, page = attach(port, tmp_path, 60, local=False)
        try:
            expect(page.locator("#title")).to_have_text("Math Factory did not start")
            expect(page.locator("#detail")).to_contain_text("(mh) was not found")
            expect(page.locator("#doctor")).to_contain_text("MISSING  MathHarness")
            # Trying again runs it again and lands on the same page.
            page.click("#retry")
            expect(page.locator("#doctor")).to_contain_text("MISSING", timeout=15000)
            assert app.poll() is None, "the window stays open"
        finally:
            browser.close()
            pw.stop()
    finally:
        app.terminate()
        try:
            app.wait(10)
        except subprocess.TimeoutExpired:
            app.kill()


@pytest.mark.skipif(
    not (ROOT / "desktop/pi/bin/pi").is_file(),
    reason="Run npm ci --prefix pi-math and node desktop/bring-pi.js",
)
def test_the_window_answers_with_the_pi_it_brings_along(tmp_path, display):
    """No Node and no pi on the PATH: the window's pi runs on the window's own
    Node. The model is a script on this computer (tests/bench.py)."""
    from playwright.sync_api import expect

    import bench

    folder = tmp_path / "bin"
    folder.mkdir()
    for name in ("git", "sh", "dirname", "env", "bash", "ps", "which"):
        (folder / name).symlink_to(shutil.which(name))
    fence = not bench.no_fence()
    for name in ("bwrap", "socat", "rg") if fence else ():
        (folder / name).symlink_to(shutil.which(name))
    wrapper = folder / "mathfactory"
    wrapper.write_text(
        f'#!/bin/sh\nPYTHONPATH="{ROOT / "src"}" exec "{sys.executable}" -m mathfactory "$@"\n'
    )
    wrapper.chmod(0o755)
    scripted = bench.ScriptedModel({"square": ["Because $n^2 - (n-1)^2 = 2n - 1$."]})
    home = tmp_path / "home"
    own = bench.home(home, scripted.port, fence=fence)
    port = free_port()
    env = {
        **own,
        "PATH": str(folder),
        "DISPLAY": display,
        "MF_COMMAND": str(wrapper),
        "MF_DATA": str(tmp_path / "data"),
        "MF_DESKTOP_DATA": str(tmp_path / "desktop"),
        "MF_DESKTOP_TRACE": "1",
        "MF_MH": os.environ["MF_MH"],
    }
    electron = ROOT / "desktop/node_modules/electron/dist/electron"
    project = bench.practice(tmp_path, {**own, "PATH": os.environ["PATH"]})
    app = subprocess.Popen(
        [
            str(electron),
            "--no-sandbox",
            f"--remote-debugging-port={port}",
            str(ROOT / "desktop"),
            "--",
            str(project),
        ],
        env=env,
        stdout=(tmp_path / "window.log").open("w"),
        stderr=subprocess.STDOUT,
    )
    try:
        pw, browser, page = attach(port, tmp_path, 60)
        try:
            expect(page.locator("#projects")).to_have_value("odd", timeout=30000)
            expect(page.locator(".bench-step")).to_have_count(7)
            page.click("#settings")
            model = page.get_by_role("group", name="Model", exact=True)
            model.get_by_role("button", name="Show the models").click()
            result = model.locator(".settings-result")
            expect(result).to_contain_text("pi offers", timeout=30000)
            page.get_by_text("More", exact=True).click()
            page.get_by_role("button", name="Check", exact=True).click()
            part = page.locator(".settings-part").first
            expect(part).to_contain_text("pi 1.11.0, Node v24", timeout=30000)
            expect(part).to_contain_text("desktop/pi/bin/pi")
            model.locator("select").select_option('["scripted","scripted-1"]')
            page.get_by_role("button", name="Save", exact=True).click()
            expect(page.locator(".settings-status")).to_contain_text("Saved")
            page.evaluate("location.hash = '#/odd/workbench'")
            page.get_by_role("button", name="Partner", exact=True).last.click()
            page.fill("#question", "Why is it a square?")
            page.click("#send")
            expect(page.locator("#messages .katex").first).to_be_visible(timeout=30000)
            expect(page.locator("#messages")).to_contain_text("scripted/scripted-1")
            # The sandbox comes along too, and goes up on the window's Node.
            page.click("#mode-work")
            expect(page.locator("#work-first")).to_contain_text(
                "run in a sandbox" if fence else "There is no sandbox"
            )
        finally:
            browser.close()
            pw.stop()
    finally:
        scripted.close()
        app.terminate()
        try:
            app.wait(10)
        except subprocess.TimeoutExpired:
            app.kill()


@pytest.mark.skipif(
    not (ROOT / "desktop/runtime/x64/bin/mathfactory").is_file(),
    reason="Run node desktop/bring-python.js",
)
def test_the_window_needs_nothing_but_its_package(tmp_path, display):
    """No Python, no `mathfactory` and no `mh` on the PATH: the package's own
    run, as from an AppImage. The first page says what is still missing, puts
    `mh` in the terminal on a click, and is gone once it was read."""
    from playwright.sync_api import expect

    resources, home, folder = (tmp_path / n for n in ("resources", "home", "bin"))
    shutil.copytree(ROOT / "desktop/runtime/x64", resources / "runtime", symlinks=True)
    home.mkdir()
    folder.mkdir()
    for name in ("git", "sh", "dirname", "readlink", "env"):
        (folder / name).symlink_to(shutil.which(name))
    port = free_port()
    env = {
        "HOME": str(home),
        "PATH": str(folder),
        "DISPLAY": display,
        "MF_RUNTIME": str(resources),
        "APPIMAGE": str(tmp_path / "MathFactory.AppImage"),
        "MF_DATA": str(tmp_path / "data"),
        "MF_DESKTOP_DATA": str(tmp_path / "desktop"),
        "MF_DESKTOP_TRACE": "1",
    }
    app = subprocess.Popen(
        [
            str(ROOT / "desktop/node_modules/electron/dist/electron"),
            "--no-sandbox",
            f"--remote-debugging-port={port}",
            str(ROOT / "desktop"),
        ],
        env=env,
        stdout=(tmp_path / "window.log").open("w"),
        stderr=subprocess.STDOUT,
    )
    try:
        pw, browser, page = attach(port, tmp_path, 60)
        try:
            panel = page.locator(".setup")
            expect(panel).to_contain_text("Ready to work", timeout=30000)
            expect(panel).to_contain_text("A model")
            expect(panel).not_to_contain_text("needed")
            if pictures := os.getenv("MF_PICTURES"):
                page.screenshot(path=Path(pictures) / "setup.png")
            panel.get_by_role("button", name="Make it available").click()
            expect(panel).to_contain_text("export PATH", timeout=30000)
            expect(panel.locator("dt", has_text="in the terminal")).to_have_count(0)
            # What the terminal finds works without the window's folder.
            # (`mh` is linked too, unless this computer has one already.)
            links = home / ".local/bin"
            assert (links / "mathfactory").is_symlink()
            said = subprocess.run(
                [str(links / "mathfactory"), "doctor"],
                env={"PATH": str(folder), "HOME": str(home)},
                capture_output=True,
                text=True,
                check=False,
            )
            assert said.stdout.startswith("Math Factory doctor")
            runtime = (links / "mathfactory").resolve().parent
            assert runtime.is_relative_to(tmp_path / "data/runtime")
            panel.get_by_role("button", name="Go on").click()
            expect(panel).to_have_count(0)
            # Settings lists what is left; the first page does not come back.
            page.click("#settings")
            expect(page.locator(".doctor .setup-rows")).to_contain_text(
                "A model", timeout=30000
            )
            expect(page.locator(".doctor")).to_contain_text(
                str(tmp_path / "data/runtime")
            )
            page.click("#dashboard")
            expect(page.locator(".recent")).to_contain_text("Opened before")
            page.wait_for_timeout(1000)
            expect(panel).to_have_count(0)
        finally:
            browser.close()
            pw.stop()
    finally:
        app.terminate()
        try:
            app.wait(10)
        except subprocess.TimeoutExpired:
            app.kill()


STARTED = ROOT / "desktop/test/started.sh"


# Stands for the display of the person at the computer. Not a number, because
# on a computer without a display the window's own one is number 0.
PERSONS = ":person"


def started(tmp_path, body, **more):
    """Runs started.sh on a stand-in for the packed window: a shell script."""
    program = tmp_path / "window"
    program.write_text("#!/bin/sh\n" + body)
    program.chmod(0o755)
    return subprocess.run(
        ["bash", str(STARTED), str(program), "--flag"],
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "DISPLAY": PERSONS, **more},
        check=False,
    )


def gone(pid):
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return True
    return False


def test_started_waits_for_the_page_and_stops_the_window(tmp_path):
    seen = tmp_path / "seen"
    done = started(
        tmp_path,
        f'echo "$HOME|$DISPLAY|$MF_DESKTOP_TRACE|$1|$$" > {seen}\n'
        f'ls -A "$HOME" >> {seen}\n'
        f"sleep 300 &\necho $! >> {seen}\n"
        'sleep 1\necho "[window] page loaded #secret" >&2\nsleep 300\n',
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "[window] page loaded" in done.stdout
    assert "secret" not in done.stdout  # the private part of the link is not shown
    first, *rest = seen.read_text().splitlines()
    home, shown, trace, flag, pid = first.split("|")
    assert (trace, flag) == ("1", "--flag")
    assert re.fullmatch(r":\d+", shown)  # a display of its own, never a person's
    assert home != os.environ["HOME"] and not Path(home).exists()
    assert len(rest) == 1  # the home folder was empty
    assert gone(pid) and gone(rest[0])  # the window and what it started


def test_started_leaves_nothing_behind_in_the_shared_temporary_folder(tmp_path):
    # An AppImage unpacks itself into the temporary folder and clears it only
    # when it ends by itself. Left behind, the folder belongs to this user, and
    # the same AppImage cannot be started by another one.
    seen = tmp_path / "seen"
    done = started(
        tmp_path,
        f'echo "$TMPDIR" > {seen}\n'
        'mkdir "$TMPDIR/unpacked"\n'
        'echo "[window] page loaded" >&2\nsleep 300\n',
        TMPDIR=str(tmp_path),
    )
    assert done.returncode == 0, done.stdout + done.stderr
    own = Path(seen.read_text().strip())
    assert own.is_absolute() and own != tmp_path
    assert not own.exists()
    assert not (tmp_path / "unpacked").exists()


def test_started_fails_when_the_page_never_loads(tmp_path):
    seen = tmp_path / "seen"
    done = started(
        tmp_path,
        f'echo $$ > {seen}\necho "[window] starting"\nsleep 300\n',
        MF_STARTED_WAIT="2",
    )
    assert done.returncode == 1
    assert "[window] starting" in done.stdout
    assert gone(seen.read_text().strip())


def test_started_fails_at_once_when_the_window_ends(tmp_path):
    began = time.monotonic()
    done = started(tmp_path, 'echo "cannot start" >&2\nexit 3\n')
    assert done.returncode == 1 and "cannot start" in done.stdout
    assert time.monotonic() - began < 20
