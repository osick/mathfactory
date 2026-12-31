"""The install script (tools/install.sh), run through a pipe as the page says.

Nothing here touches this computer: the script sees a folder with a few small
programs of the system and stand-ins that write down how they were called, a
home folder of its own, and `MF_INSTALL_ROOT` in place of the root folder.
"""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
TEMPLATE = (ROOT / "tools/install.sh").read_text()
# Another shell for the same tests: MF_TEST_SHELL=dash, or "busybox sh".
SHELL = os.environ.get("MF_TEST_SHELL", "sh").split()
SHELL[0] = shutil.which(SHELL[0]) or SHELL[0]
NAMES = {
    "deb": "MathFactory-9.8.7-amd64.deb",
    "appimage": "MathFactory-9.8.7-x86_64.AppImage",
    "arm": "MathFactory-9.8.7-arm64.dmg",
    "intel": "MathFactory-9.8.7-x64.dmg",
}
REAL = "cat chmod cp cut env grep head ln ls mkdir mktemp mv readlink rm sed sh"
REAL += " sha256sum touch true"
OS = {
    "ubuntu": 'NAME="Ubuntu"\nPRETTY_NAME="Ubuntu 24.04 LTS"\nID=ubuntu\nID_LIKE=debian\n',
    "debian": 'PRETTY_NAME="Debian 12"\nID=debian\n',
    "mint": 'PRETTY_NAME="Linux Mint"\nID=linuxmint\nID_LIKE="ubuntu debian"\n',
    "fedora": 'PRETTY_NAME="Fedora 41"\nID=fedora\n',
    "suse": 'PRETTY_NAME="openSUSE"\nID="opensuse-leap"\nID_LIKE="suse opensuse"\n',
    "alpine": 'PRETTY_NAME="Alpine"\nID=alpine\n',
}
# An AppImage that can give its icon, as a real one does.
APPIMAGE = """#!/bin/sh
echo "appimage $*" >> "$CALLS"
mkdir -p squashfs-root && echo picture > squashfs-root/.DirIcon
"""


class Computer:
    def __init__(self, tmp: Path, system="Linux", machine="x86_64", distro="ubuntu"):
        self.tmp = tmp
        self.home = tmp / "a home"
        self.root = tmp / "root"
        self.bin = tmp / "bin"
        self.files = tmp / "the files"
        self.calls = tmp / "calls"
        for folder in (self.home, self.root / "etc", self.bin, self.files):
            folder.mkdir(parents=True)
        self.calls.write_text("")
        for name in REAL.split():
            real = shutil.which(name)
            assert real, name
            (self.bin / name).symlink_to(real)
        for name in NAMES.values():
            body = APPIMAGE if name.endswith("AppImage") else f"{name}\n"
            (self.files / name).write_text(body)
        self.program("uname", f'[ "$1" = -m ] && echo {machine} || echo {system}')
        self.program("id", "echo 1000")
        self.program("curl", self.fetch("-o"))
        self.program("git", "exit 0")
        if system == "Linux":
            (self.root / "etc/os-release").write_text(OS[distro])
            self.kernel("6.8.0-generic")
            self.program("sudo", 'exec "$@"')
            self.program("apt-get", "exit 0")
            (self.root / "usr/lib64").mkdir(parents=True)
            (self.root / "usr/lib64/libfuse.so.2").write_text("")
            self.program("fusermount", "exit 0")
        else:
            (self.root / "Applications").mkdir()
            self.program("sw_vers", "echo 14.5")
            self.program("sysctl", "echo 0")
            self.program("pgrep", "exit 1")
            self.program("xcode-select", "exit 0")
            self.program(
                "hdiutil",
                'if [ "$1" = attach ]; then\n'
                '  while [ "$1" != -mountpoint ]; do shift; done\n'
                '  mkdir -p "$2/Math Factory.app/Contents"\n'
                '  echo new > "$2/Math Factory.app/Contents/it"\n'
                "fi",
            )
            self.program("ditto", 'cp -R "$1" "$2"')

    def program(self, name: str, body: str) -> None:
        path = self.bin / name
        path.unlink(missing_ok=True)
        path.write_text(f'#!/bin/sh\necho "{name} $*" >> "$CALLS"\n{body}\n')
        path.chmod(0o755)

    def fetch(self, option: str) -> str:
        """A stand-in that takes the file named at the end of the address."""
        return (
            f'to=; for a in "$@"; do [ "$last" = {option} ] && to=$a; last=$a; done\n'
            f'cp "{self.files}/${{last##*/}}" "$to"'
        )

    def without(self, *names: str) -> None:
        for name in names:
            (self.bin / name).unlink()

    def kernel(self, release: str) -> None:
        place = self.root / "proc/sys/kernel/osrelease"
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_text(release + "\n")

    def sums(self) -> str:
        return "\n".join(
            f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}"
            for f in sorted(self.files.glob("MathFactory-*"))
        )

    def script(self) -> str:
        return TEMPLATE.replace("@VERSION@", "9.8.7").replace("@SUMS@", self.sums())

    def run(self, *options, script=None, **env):
        self.calls.write_text("")
        done = subprocess.run(
            [*SHELL, "-s", "--", *map(str, options)],
            input=self.script() if script is None else script,
            text=True,
            capture_output=True,
            cwd=self.tmp,
            timeout=30,
            check=False,
            env={
                "PATH": f"{self.bin}",
                "HOME": str(self.home),
                "TMPDIR": str(self.tmp),
                "CALLS": str(self.calls),
                "MF_INSTALL_ROOT": str(self.root),
                **env,
            },
        )
        # Whatever happened, nothing is left in the folder for temporary files.
        assert not list(self.tmp.glob("mathfactory.*")), done.stderr
        return done

    def called(self, name: str) -> list[str]:
        lines = self.calls.read_text().splitlines()
        return [line for line in lines if line.split()[0] == name]

    @property
    def entry(self) -> Path:
        return self.home / ".local/share/applications/mathfactory.desktop"


def refused(done, *words: str) -> None:
    assert done.returncode == 1, done.stdout + done.stderr
    assert "Nothing was changed." in done.stderr
    for word in words:
        assert word in done.stderr, done.stderr


@pytest.mark.parametrize("distro", ["ubuntu", "debian", "mint"])
def test_a_debian_system_gets_the_deb_through_apt(tmp_path, distro):
    pc = Computer(tmp_path, distro=distro)
    done = pc.run()
    assert done.returncode == 0, done.stderr
    [fetched] = pc.called("curl")
    assert (
        "https://github.com/osick/mathfactory/releases/download/v9.8.7/" + NAMES["deb"]
    ) in fetched
    installed = [c for c in pc.called("apt-get") if " install " in f"{c} "]
    assert len(installed) == 1 and installed[0].endswith("/" + NAMES["deb"])
    assert " -y " in installed[0]
    # What will happen is said before the password is asked for.
    order = [c.split()[0] for c in pc.calls.read_text().splitlines()]
    assert order.index("curl") < order.index("sudo") < order.index("apt-get")
    assert done.stdout.index(NAMES["deb"]) < done.stdout.index("password")
    assert "Start Math Factory from your applications" in done.stdout
    # Administrator's rights for apt only.
    for call in pc.called("sudo"):
        assert call == "sudo true" or "apt-get" in call
    # A fresh system updates itself first: wait for it.
    assert "DPkg::Lock::Timeout=" in installed[0]
    assert not (pc.home / ".local").exists()


def test_the_administrator_needs_no_sudo(tmp_path):
    pc = Computer(tmp_path)
    pc.program("id", "echo 0")
    pc.without("sudo")
    assert pc.run().returncode == 0
    assert pc.called("apt-get")


def test_wsl2_gets_the_commands_and_no_window(tmp_path):
    pc = Computer(tmp_path)
    pc.kernel("5.15.167.4-microsoft-standard-WSL2")
    done = pc.run()
    assert done.returncode == 0, done.stderr
    bin = "/opt/Math Factory/resources/runtime/bin/"
    for name in ("mathfactory", "mh"):
        assert os.readlink(pc.home / ".local/bin" / name) == bin + name
    assert "mathfactory open" in done.stdout and "new terminal" in done.stdout
    assert "from your applications" not in done.stdout
    # Once more, with the folder on the PATH.
    again = pc.run(PATH=f"{pc.bin}:{pc.home}/.local/bin")
    assert again.returncode == 0 and "new terminal" not in again.stdout


@pytest.mark.parametrize("kind", ["file", "link", "elsewhere"])
def test_a_command_from_elsewhere_stays(tmp_path, kind):
    pc = Computer(tmp_path)
    pc.kernel("5.15.167.4-microsoft-standard-WSL2")
    own = pc.home / ".local/bin/mathfactory"
    own.parent.mkdir(parents=True)
    if kind == "file":
        own.write_text("mine")
    elif kind == "link":
        own.symlink_to("/nowhere/mathfactory")
    else:
        pc.program("mathfactory", "exit 0")
    done = pc.run()
    assert done.returncode == 0
    assert "stays" in done.stdout
    if kind == "file":
        assert own.read_text() == "mine"
    elif kind == "link":
        assert os.readlink(own) == "/nowhere/mathfactory"
    # The line at the end starts this one, not the other.
    started = done.stdout.split("Done")[1]
    assert '"/opt/Math Factory/resources/runtime/bin/mathfactory" open' in started
    # The other command is not concerned.
    assert (pc.home / ".local/bin/mh").is_symlink()


def test_wsl2_where_the_commands_cannot_be_put(tmp_path):
    pc = Computer(tmp_path)
    pc.kernel("5.15.167.4-microsoft-standard-WSL2")
    (pc.home / ".local").write_text("in the way")
    done = pc.run()
    assert done.returncode == 0
    started = done.stdout.split("Done")[1]
    assert '"/opt/Math Factory/resources/runtime/bin/mathfactory" open' in started


@pytest.mark.parametrize(
    "kernel, distro", [("4.4.0-19041-Microsoft", "ubuntu"), ("5.1-WSL2", "ubuntu")]
)
def test_wsl1_is_refused(tmp_path, kernel, distro):
    pc = Computer(tmp_path, distro=distro)
    pc.kernel(kernel)
    done = pc.run()
    if kernel.endswith("Microsoft"):
        refused(done, "WSL2")
        assert not pc.called("curl")
    else:
        # A kernel somebody built and named, on ordinary Linux.
        assert done.returncode == 0


def test_another_linux_under_windows_is_told_to_take_ubuntu(tmp_path):
    pc = Computer(tmp_path, distro="fedora")
    pc.kernel("5.15.167.4-microsoft-standard-WSL2")
    refused(pc.run(), "Ubuntu")


@pytest.mark.parametrize("distro", ["fedora", "suse"])
def test_another_linux_gets_the_appimage_and_a_menu_entry(tmp_path, distro):
    pc = Computer(tmp_path, distro=distro)
    done = pc.run()
    assert done.returncode == 0, done.stderr
    file = pc.home / "Applications" / NAMES["appimage"]
    assert os.access(file, os.X_OK)
    assert [p.name for p in file.parent.iterdir()] == [file.name]
    entry = pc.entry.read_text()
    assert f'\nExec="{file}"\n' in entry
    icon = pc.home / ".local/share/icons/hicolor/1024x1024/apps/mathfactory-window.png"
    assert f"\nIcon={icon}\n" in entry and icon.read_text() == "picture\n"
    # Chromium's own sandbox is never switched off from here.
    assert "no-sandbox" not in TEMPLATE and "no-sandbox" not in entry
    assert not pc.called("sudo")


@pytest.mark.parametrize("missing", ["library", "program"])
def test_without_fuse_the_entry_starts_it_in_the_other_way(tmp_path, missing):
    pc = Computer(tmp_path, distro="fedora")
    if missing == "library":
        (pc.root / "usr/lib64/libfuse.so.2").unlink()
    else:
        pc.without("fusermount")
    assert pc.run().returncode == 0
    file = pc.home / "Applications" / NAMES["appimage"]
    entry = pc.entry.read_text()
    assert f'\nExec="{file}" --appimage-extract-and-run\n' in entry


def test_without_git_it_is_installed_and_git_is_named(tmp_path):
    pc = Computer(tmp_path, distro="fedora")
    pc.without("git")
    done = pc.run()
    assert done.returncode == 0 and "Git" in done.stdout.split("Done")[1]
    pc.program("git", "exit 0")
    assert "Git" not in pc.run().stdout.split("Done")[1]


def test_an_update_takes_away_its_own_earlier_file_only(tmp_path):
    pc = Computer(tmp_path, distro="fedora")
    folder = pc.home / "Applications"
    assert pc.run().returncode == 0
    own = folder / "MathFactory-9.8.6-x86_64.AppImage"
    (folder / NAMES["appimage"]).rename(own)
    pc.entry.write_text(pc.entry.read_text().replace("9.8.7", "9.8.6"))
    persons = folder / "MathFactory-9.8.5-x86_64.AppImage"
    persons.write_text("put here by hand")
    assert pc.run().returncode == 0
    assert not own.exists() and persons.exists()
    assert (folder / NAMES["appimage"]).exists()
    # The same version once more: the file is not taken away after all.
    assert pc.run().returncode == 0
    assert (folder / NAMES["appimage"]).exists()


def test_a_menu_entry_of_the_persons_own_stays(tmp_path):
    pc = Computer(tmp_path, distro="fedora")
    pc.entry.parent.mkdir(parents=True)
    pc.entry.write_text("[Desktop Entry]\nExec=/mine\n")
    done = pc.run()
    assert done.returncode == 0 and "stays" in done.stdout
    assert pc.entry.read_text() == "[Desktop Entry]\nExec=/mine\n"


@pytest.mark.parametrize("broken", ["entry", "folder"])
def test_a_menu_entry_that_cannot_be_written(tmp_path, broken):
    """The old entry still starts the old file, so that one stays."""
    pc = Computer(tmp_path, distro="fedora")
    folder = pc.home / "Applications"
    assert pc.run().returncode == 0
    old = folder / "MathFactory-9.8.6-x86_64.AppImage"
    (folder / NAMES["appimage"]).rename(old)
    before = pc.entry.read_text().replace("9.8.7", "9.8.6")
    pc.entry.write_text(before)
    real = os.readlink(pc.bin / "mv")
    if broken == "entry":
        pc.program("mv", f'case "$*" in *desktop*) exit 1;; esac; exec {real} "$@"')
    else:
        pc.entry.parent.chmod(0o555)
    done = pc.run()
    pc.entry.parent.chmod(0o755)
    assert done.returncode == 0 and old.exists()
    assert pc.entry.read_text() == before
    assert [p.name for p in pc.entry.parent.iterdir()] == [pc.entry.name]
    assert f"Start it: {folder / NAMES['appimage']}" in done.stdout


def test_a_home_folder_that_a_menu_entry_cannot_name(tmp_path):
    pc = Computer(tmp_path, distro="fedora")
    pc.home = tmp_path / "50% $HOME"
    pc.home.mkdir()
    done = pc.run()
    assert done.returncode == 0 and not pc.entry.exists()
    assert str(pc.home / "Applications" / NAMES["appimage"]) in done.stdout


@pytest.mark.parametrize(
    "machine, translated, kind",
    [("arm64", 1, "arm"), ("x86_64", 0, "intel"), ("x86_64", 1, "arm")],
)
def test_a_mac_gets_its_dmg(tmp_path, machine, translated, kind):
    pc = Computer(tmp_path, "Darwin", machine)
    pc.program("sysctl", f"echo {translated}")
    app = pc.root / "Applications/Math Factory.app"
    (app / "Contents").mkdir(parents=True)
    (app / "Contents/old").write_text("old")
    done = pc.run()
    assert done.returncode == 0, done.stderr
    assert NAMES[kind] in pc.called("curl")[0]
    # The new one takes the old one's place, it is not mixed with it.
    assert [p.name for p in (app / "Contents").iterdir()] == ["it"]
    assert [p.name for p in app.parent.iterdir()] == [app.name]
    attach, detach = pc.called("hdiutil")
    assert "attach" in attach and "-readonly" in attach and "-nobrowse" in attach
    assert "detach" in detach
    assert not any("--install" in c for c in pc.called("xcode-select"))
    assert "not signed" in done.stdout


def test_a_mac_without_the_right_to_applications(tmp_path):
    pc = Computer(tmp_path, "Darwin", "arm64")
    (pc.root / "Applications").rmdir()
    assert pc.run().returncode == 0
    assert (pc.home / "Applications/Math Factory.app/Contents/it").exists()


def test_a_mac_unmounts_and_keeps_the_old_after_a_failure(tmp_path):
    pc = Computer(tmp_path, "Darwin", "arm64")
    old = pc.root / "Applications/Math Factory.app"
    old.mkdir()
    pc.program("ditto", "exit 1")
    refused(pc.run())
    assert len(pc.called("hdiutil")) == 2
    assert [p.name for p in old.parent.iterdir()] == [old.name]


def test_a_mac_gets_the_old_one_back_when_the_last_step_fails(tmp_path):
    pc = Computer(tmp_path, "Darwin", "arm64")
    old = pc.root / "Applications/Math Factory.app"
    old.mkdir()
    (old / "old").write_text("old")
    real = os.readlink(pc.bin / "mv")
    pc.program("mv", f'case "$1" in *new.app) exit 1;; esac; exec {real} "$@"')
    refused(pc.run())
    assert (old / "old").exists()


def test_a_mac_with_math_factory_open_is_asked_to_quit_it(tmp_path):
    pc = Computer(tmp_path, "Darwin", "arm64")
    pc.program("pgrep", "exit 0")
    refused(pc.run(), "Quit")
    assert not pc.called("curl")


def test_a_mac_where_math_factory_is_opened_during_the_download(tmp_path):
    pc = Computer(tmp_path, "Darwin", "arm64")
    app = pc.root / "Applications/Math Factory.app"
    app.mkdir()
    pc.program("pgrep", 'grep -q "^curl" "$CALLS"')
    refused(pc.run(), "Quit")
    assert [p.name for p in app.parent.iterdir()] == [app.name]
    assert not list(app.iterdir())


def test_a_mac_that_does_not_let_go_of_the_volume(tmp_path):
    pc = Computer(tmp_path, "Darwin", "arm64")
    body = (pc.bin / "hdiutil").read_text().split("\n", 2)[2]
    pc.program("hdiutil", body + 'if [ "$1" = detach ]; then [ "$2" = -force ]; fi')
    done = pc.run()
    assert done.returncode == 0 and "cannot remove" not in done.stderr
    assert "-force" in pc.called("hdiutil")[-1]


def test_a_mac_without_apples_tools_is_offered_them_last(tmp_path):
    pc = Computer(tmp_path, "Darwin", "arm64")
    pc.program("xcode-select", '[ "$1" = --install ]')
    done = pc.run()
    assert done.returncode == 0 and "Git" in done.stdout
    calls = [c for c in pc.calls.read_text().splitlines() if "detach" not in c]
    assert calls[-1] == "xcode-select --install"


def test_an_old_macos_is_refused(tmp_path):
    pc = Computer(tmp_path, "Darwin", "arm64")
    pc.program("sw_vers", "echo 12.7.1")
    refused(pc.run(), "macOS 13")


@pytest.mark.parametrize(
    "system, machine, distro",
    [
        ("Linux", "aarch64", "ubuntu"),
        ("FreeBSD", "amd64", "ubuntu"),
        ("Linux", "x86_64", "alpine"),
    ],
)
def test_no_package_for_this_computer(tmp_path, system, machine, distro):
    pc = Computer(tmp_path, "Linux", machine, distro)
    pc.program("uname", f'[ "$1" = -m ] && echo {machine} || echo {system}')
    refused(pc.run(), "install-details.md")
    assert not pc.called("curl") and not pc.called("sudo")


@pytest.mark.parametrize("distro", ["ubuntu", "fedora"])
def test_a_wrong_file_is_not_installed(tmp_path, distro):
    pc = Computer(tmp_path, distro=distro)
    script = pc.script()
    for file in pc.files.iterdir():
        file.write_text(file.read_text() + "more")
    refused(pc.run(script=script), "checksum")
    assert not pc.called("sudo") and not list(pc.home.iterdir())


def test_a_release_without_the_file_is_refused(tmp_path):
    pc = Computer(tmp_path)
    (pc.files / NAMES["deb"]).unlink()
    refused(pc.run())
    assert not pc.called("curl")


def test_wget_where_there_is_no_curl(tmp_path):
    pc = Computer(tmp_path)
    pc.without("curl")
    pc.program("wget", pc.fetch("-O"))
    assert pc.run().returncode == 0
    assert pc.called("wget") and pc.called("apt-get")
    pc.without("wget")
    refused(pc.run(), "curl")


def test_wget_where_curl_fails(tmp_path):
    """The curl of a snap sees another /tmp and cannot write the file."""
    pc = Computer(tmp_path)
    pc.program("curl", "exit 23")
    pc.program("wget", pc.fetch("-O"))
    assert pc.run().returncode == 0
    assert pc.called("curl") and pc.called("wget")


def test_no_network(tmp_path):
    pc = Computer(tmp_path)
    pc.program("curl", 'touch "$TMPDIR/half"; exit 6')
    refused(pc.run(), "could not be downloaded")
    # Afterwards it starts clean.
    pc.program("curl", pc.fetch("-o"))
    assert pc.run().returncode == 0


def test_no_password_or_no_sudo_changes_nothing(tmp_path):
    pc = Computer(tmp_path)
    pc.program("sudo", "exit 1")
    refused(pc.run(), "password")
    assert not pc.called("apt-get")
    pc.without("sudo")
    refused(pc.run(), "sudo")
    # Known before the download.
    assert not pc.called("curl")


def test_the_whole_script_under_sudo_is_refused(tmp_path):
    """`curl … | sudo sh`: it would all go into the administrator's home."""
    for distro in ("ubuntu", "fedora"):
        pc = Computer(tmp_path / distro, distro=distro)
        pc.program("id", "echo 0")
        if distro == "ubuntu":
            # The .deb goes to the same place either way; the commands do not.
            assert pc.run(SUDO_USER="person").returncode == 0
            pc.kernel("5.15.167.4-microsoft-standard-WSL2")
        refused(pc.run(SUDO_USER="person"), "without sudo")
        # Somebody who is the administrator all the time.
        assert pc.run(SUDO_USER="root").returncode == 0


def test_an_interrupt_leaves_nothing_behind(tmp_path):
    stopping = 'case "$2" in *{end}) echo half > "$2"; kill -INT $PPID; exit 1;; esac'
    pc = Computer(tmp_path / "linux", distro="fedora")
    real = os.readlink(pc.bin / "cp")
    pc.program("cp", stopping.format(end=".part") + f'; exec {real} "$@"')
    done = pc.run()
    assert done.returncode == 1 and "Stopped." in done.stderr
    assert not list((pc.home / "Applications").iterdir())
    pc = Computer(tmp_path / "mac", "Darwin", "arm64")
    pc.program("ditto", 'mkdir "$2"; kill -INT $PPID; exit 1')
    refused(pc.run(), "Stopped.")
    assert not list((pc.root / "Applications").iterdir())


def test_apt_fails(tmp_path):
    pc = Computer(tmp_path)
    pc.program("apt-get", 'case "$*" in *install*) exit 100;; esac')
    done = pc.run()
    assert done.returncode == 1 and "apt" in done.stderr
    assert "Done" not in done.stdout


@pytest.mark.parametrize("part", [25, 50, 75, 99])
def test_a_script_that_arrives_cut_off_does_nothing(tmp_path, part):
    pc = Computer(tmp_path)
    whole = pc.script().rstrip()
    pc.run(script=whole[: len(whole) * part // 100])
    assert pc.calls.read_text() == ""
    # Up to the very last word.
    pc.run(script=whole[: whole.rindex("main")])
    assert pc.calls.read_text() == ""


def test_a_folder_in_place_of_the_net(tmp_path):
    pc = Computer(tmp_path)
    for script in (pc.script(), TEMPLATE):
        (pc.files / "SHA256SUMS").write_text(pc.sums() + "\n")
        done = pc.run("--from", pc.files, script=script)
        assert done.returncode == 0, done.stderr
        assert "9.8.7" in done.stdout
        assert pc.called("apt-get") and not pc.called("curl")
    # A relative name is meant from where the person is.
    assert pc.run("--from", pc.files.name).returncode == 0
    refused(pc.run("--from", tmp_path / "absent"))


def test_the_unfilled_script_needs_a_folder(tmp_path):
    refused(Computer(tmp_path).run(script=TEMPLATE), "--from")


def test_help_and_what_it_does_not_know(tmp_path):
    pc = Computer(tmp_path)
    done = pc.run("--help")
    assert done.returncode == 0 and "--from" in done.stdout
    refused(pc.run("--fast"), "--fast")
    refused(pc.run("--from"))
    assert not pc.called("curl")
