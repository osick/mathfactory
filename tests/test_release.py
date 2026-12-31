"""The release check: one version, and a changelog that speaks of it."""

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("release", ROOT / "tools/release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


@pytest.fixture
def tree(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "0.2.0a1"\n')
    for folder in ("desktop", "pi-math"):
        (tmp_path / folder).mkdir()
        for name in ("package.json", "package-lock.json"):
            (tmp_path / folder / name).write_text(
                json.dumps({"version": "0.2.0-alpha.1"})
            )
    (tmp_path / "CITATION.cff").write_text(
        'cff-version: 1.2.0\ntitle: "Math Factory"\nversion: "0.2.0a1"\n'
    )
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## 0.2.0a1 — 1 January 2027\n\nNew.\n\n## 0.1.0a0\n\nOld.\n"
    )
    return tmp_path


def test_this_repository_agrees_with_itself():
    assert release.check(ROOT) == release.version(ROOT)


@pytest.mark.parametrize(
    "python, npm",
    [("0.2.0", "0.2.0"), ("0.2.0b3", "0.2.0-beta.3"), ("1.0.0rc1", "1.0.0-rc.1")],
)
def test_the_window_has_the_same_version(python, npm):
    assert release.window(python) == npm


def test_a_release_is_accepted(tree):
    assert release.check(tree, "v0.2.0a1") == "0.2.0a1"
    assert release.notes(tree) == "New.\n"


def test_what_does_not_agree_is_refused(tree):
    with pytest.raises(ValueError, match="The tag is v0.2.0"):
        release.check(tree, "v0.2.0")
    with pytest.raises(ValueError, match="Not a version"):
        release.window("0.2")
    log = tree / "CHANGELOG.md"
    text = log.read_text()
    log.write_text(text.replace("1 January 2027", "unreleased"))
    release.check(tree)
    with pytest.raises(ValueError, match="unreleased"):
        release.check(tree, "v0.2.0a1")
    log.write_text(text.replace("New.\n", ""))
    with pytest.raises(ValueError, match="says nothing"):
        release.check(tree)
    (tree / "desktop/package.json").write_text('{"version": "0.1.0"}')
    with pytest.raises(ValueError, match=r"desktop/package.json is 0.1.0"):
        release.check(tree)


@pytest.mark.parametrize(
    "name, wrong, said",
    [
        (
            "pi-math/package.json",
            '{"version": "0.0.1"}',
            "pi-math/package.json is 0.0.1",
        ),
        (
            "pi-math/package-lock.json",
            '{"version": "0.2.0-alpha.2"}',
            "pi-math/package-lock.json is 0.2.0-alpha.2",
        ),
        (
            "CITATION.cff",
            'title: "Math Factory"\nversion: 0.1.0\n',
            "CITATION.cff is 0.1.0",
        ),
        ("CITATION.cff", 'title: "Math Factory"\n', "CITATION.cff names no version"),
        (
            "CITATION.cff",
            'cff-version: 1.2.0\nversion: "0.2.0-alpha.1"\n',
            "CITATION.cff is 0.2.0-alpha.1",
        ),
    ],
)
def test_pi_math_and_the_citation_carry_the_version(tree, name, wrong, said):
    (tree / name).write_text(wrong)
    with pytest.raises(ValueError, match=re.escape(said)):
        release.check(tree)


def test_the_citation_names_the_author_and_the_address_of_the_project():
    """No person's name and no mail address: the author is the one of pyproject.toml."""
    import tomllib

    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    text = (ROOT / "CITATION.cff").read_text()
    assert 'title: "Math Factory"' in text
    assert re.findall(r"^  - name: (.+)$", text, re.MULTILINE) == [
        author["name"] for author in project["authors"]
    ]
    assert "family-names" not in text and "@" not in text
    assert f"license: {project['license']}" in text
    assert f'repository-code: "{project["urls"]["Repository"]}"' in text


def test_the_website_goes_online_by_hand_and_only_from_a_public_repository():
    text = (ROOT / ".github/workflows/site.yml").read_text()
    head, jobs = text.split("\njobs:\n")
    assert re.search(r"^on:\n  workflow_dispatch:\n\n", head, re.MULTILINE)
    assert "push" not in head and "pull_request" not in head and "schedule" not in head
    # Every job that builds or publishes asks first.
    for job in re.split(r"\n(?=  \w[\w-]*:\n)", jobs):
        # Asked so that a value that is missing does not count as "public".
        assert "github.event.repository.private == false" in job.split("steps:")[0], (
            job[:40]
        )
    assert "node tools/site.js" in jobs
    assert "actions/upload-pages-artifact@" in jobs and "actions/deploy-pages@" in jobs
    assert set(re.findall(r"uses: ([\w-]+)/", jobs)) == {"actions"}


def test_a_run_on_the_mac_starts_with_its_label_and_another_label_does_not_stop_it():
    head, jobs = (ROOT / ".github/workflows/window.yml").read_text().split("\njobs:\n")
    assert "\n  push:" not in head and "schedule" not in head
    # Each label has a group of its own: setting a second one cancels nothing.
    group = re.search(r"^  group: (.*)$", head, re.MULTILINE).group(1)
    assert "github.event.label.name" in group
    mac = jobs.split("\n  macos:\n")[1].split("steps:")[0]
    assert "github.event.label.name == 'macos'" in mac
    # The script is tested on real systems by this workflow.
    assert "      - 'tools/install.sh'\n" in head
    wsl = (ROOT / ".github/workflows/wsl.yml").read_text()
    assert "types: [labeled]" in wsl
    assert "github.event.label.name == 'wsl'" in wsl


def test_the_deb_names_the_libraries_of_electron():
    """It links against them, and a bare system or WSL2 does not have them:
    neither the window nor pi, which runs on Electron's Node, starts then."""
    package = json.loads((ROOT / "desktop/package.json").read_text())
    needs = package["build"]["deb"]["depends"]
    assert {"libasound2t64 | libasound2", "libgbm1"} <= set(needs)
    # Some systems' tar writes a format by default that dpkg cannot read.
    assert (
        "TAR_OPTIONS=--format=gnu electron-builder"
        in (package["scripts"]["dist:linux"])
    )


@pytest.fixture
def packages(tmp_path):
    folder = tmp_path / "files"
    folder.mkdir()
    for end in ("amd64.deb", "x86_64.AppImage", "arm64.dmg", "x64.dmg"):
        (folder / f"MathFactory-0.2.0-alpha.1-{end}").write_text(end)
    (folder / "mathfactory-0.2.0a1-py3-none-any.whl").write_text("wheel")
    return folder


def test_the_install_script_is_made_for_the_packages_of_the_release(
    tree, packages, tmp_path
):
    (tree / "tools").mkdir()
    shutil.copy(ROOT / "tools/install.sh", tree / "tools")
    text = release.installer(tree, packages)
    # The tag is in Python's spelling, the packages in npm's.
    assert "\nVERSION='0.2.0a1'\n" in text
    assert not re.search(r"@[A-Z]+@", text)
    for file in packages.glob("MathFactory-*"):
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        assert f"{digest}  {file.name}" in text
    assert ".whl" not in text
    made = tmp_path / "install.sh"
    made.write_text(text)
    subprocess.run(["sh", "-n", made], check=True)


def test_no_install_script_for_a_release_with_a_package_missing(tree, packages):
    (tree / "tools").mkdir()
    shutil.copy(ROOT / "tools/install.sh", tree / "tools")
    dmg = packages / "MathFactory-0.2.0-alpha.1-arm64.dmg"
    dmg.rename(packages / "MathFactory-0.1.0-arm64.dmg")
    with pytest.raises(ValueError, match="MathFactory-0.2.0-alpha.1-arm64.dmg"):
        release.installer(tree, packages)


def test_the_release_carries_the_script_and_is_a_full_one():
    """`releases/latest` leads to no pre-release, and the line uses it."""
    job = (ROOT / ".github/workflows/release.yml").read_text().split("\n  draft:\n")[1]
    made = job.index("tools/release.py installer files > install.sh")
    assert made < job.index("sha256sum -- *")
    assert "--draft" in job and "--prerelease" not in job


def test_the_command(capsys):
    assert release.main(["check"]) == 0
    assert release.main(["check", "v9"]) == 1
    assert release.main(["notes"]) == 0
    assert release.main([]) == 2
    assert "The tag is v9" in capsys.readouterr().err
