"""Every relative link in the Markdown documentation must resolve."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# Only this repository's own documents. CI checks other repositories out into
# the same directory, and their Markdown is not ours to verify.
OWN = ["docs", "research", "benchmarks", "contracts", "src", "tests"]
LINK = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE = re.compile(r"^(```|~~~)")


def documents():
    found = set(ROOT.glob("*.md"))
    for folder in OWN:
        found.update((ROOT / folder).rglob("*.md"))
    return sorted(found)


def prose(path):
    """Yield lines outside fenced code blocks, without inline code."""
    fenced = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if FENCE.match(line.strip()):
            fenced = not fenced
        elif not fenced:
            yield re.sub(r"`[^`]*`", "", line)


def anchors(path):
    """Heading anchors as GitHub renders them, including -1, -2 for repeats."""
    seen, found = {}, set()
    fenced = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if FENCE.match(line.strip()):
            fenced = not fenced
        match = None if fenced else re.match(r"#{1,6}\s+(.*?)\s*#*$", line)
        if not match:
            continue
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", match.group(1))
        slug = re.sub(r"[^\w\- ]", "", text.replace("`", "").lower()).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        found.add(slug if not count else f"{slug}-{count}")
    return found


def test_documents_are_found():
    names = {path.relative_to(ROOT).as_posix() for path in documents()}
    assert {"README.md", "AGENTS.md", "docs/adr/README.md"} <= names


@pytest.mark.parametrize(
    "path", documents(), ids=lambda p: p.relative_to(ROOT).as_posix()
)
def test_relative_links_resolve(path):
    broken = []
    for line in prose(path):
        for target in LINK.findall(line):
            if re.match(r"[a-z][a-z0-9+.-]*:", target):
                continue  # http, https, mailto: outside the repository
            file, _, anchor = target.partition("#")
            resolved = (path.parent / file).resolve() if file else path
            if not resolved.exists():
                broken.append(f"{target}: no such file")
            elif (
                anchor and resolved.suffix == ".md" and anchor not in anchors(resolved)
            ):
                broken.append(f"{target}: no such heading")
            elif ROOT not in resolved.parents and resolved != ROOT:
                broken.append(f"{target}: leaves the repository")
    assert not broken, f"{path.relative_to(ROOT)}: " + "; ".join(broken)


GUIDE = sorted((ROOT / "docs/guide").glob("*.md"))


@pytest.mark.parametrize("path", GUIDE, ids=lambda p: p.name)
def test_user_pages_are_for_people_with_only_the_program(path):
    """Read on the website or after an installation: no launcher, milestone or
    decision record, and no link out of the folder."""
    text = path.read_text(encoding="utf-8")
    for word in (
        r"launch\.sh",
        r"\btmp/",
        r"[Gg]upta",
        r"\bADR\b",
        r"\b(?:MG|[MRW])\d[a-z]?\b",
        r"/home/",
        r"#[A-Za-z0-9_-]{30,}",  # the secret part of a private link
    ):
        found = re.search(word, text)
        assert not found, f"{path.name}: {found[0] if found else ''}"
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        file = target.partition("#")[0]
        if not re.match(r"https://|images/[\w-]+\.png$", file):
            assert "/" not in file, f"{path.name}: {target}"
            assert (path.parent / file).exists(), f"{path.name}: {target}"
        if file.startswith("images/"):
            assert (path.parent / file).is_file(), f"{path.name}: {target}"


def test_links_from_the_program_lead_to_a_page():
    """Help and the doctor name pages of this repository."""
    static = ROOT / "src/mathfactory/static/settings.js"
    places = re.findall(r"mathfactory/blob/main/([\w./-]+)", static.read_text())
    assert len(places) >= 5
    for source in (ROOT / "src/mathfactory").rglob("*.py"):
        places += re.findall(r"See (docs/[\w./-]+\.md)", source.read_text())
    for place in places:
        assert (ROOT / place).is_file(), place


LINE = (
    "curl -fsSL https://github.com/osick/mathfactory/releases/latest/download/"
    "install.sh | sh"
)


def test_installing_is_one_line_and_the_same_everywhere():
    page = (ROOT / "docs/guide/install.md").read_text()
    blocks = re.findall(r"^```\w*\n(.*?)^```", page, re.MULTILINE | re.DOTALL)
    assert blocks[0] == LINE + "\n"
    # One screen and a half. What not everybody needs is on the other page.
    assert len(page.splitlines()) <= 70 and len(blocks) <= 4
    assert f"```bash\n{LINE}\n```" in (ROOT / "README.md").read_text()
    site = (ROOT / "docs/site/index.html").read_text()
    assert LINE in re.sub(r"\s+", " ", site)
    # The file is there under this name: Release attaches it.
    release = (ROOT / ".github/workflows/release.yml").read_text()
    assert "installer files > install.sh" in release
    script = (ROOT / "tools/install.sh").read_text()
    assert LINE in script
    details = re.search(r"^DETAILS=\$HOME_PAGE/blob/main/(\S+)$", script, re.MULTILINE)
    assert details and (ROOT / details[1]).is_file()


def test_the_program_links_to_headings_that_are_there():
    text = (ROOT / "src/mathfactory/static/setup.js").read_text()
    links = re.findall(r'GUIDE \+ "([\w-]+\.md)#([\w-]+)"', text)
    assert len(links) >= 2
    for file, anchor in links:
        assert anchor in anchors(ROOT / "docs/guide" / file), f"{file}#{anchor}"


# The other repositories of the same account, which the pages may name beside
# this one.
OTHERS = {"mathharness", "mathharness-examples"}
# Places that must carry the address: a missing one is a page without its link.
CARRY = [
    "README.md",
    "docs/guide/install.md",
    "docs/site/index.html",
    "src/mathfactory/static/settings.js",
    "desktop/package.json",
    "CITATION.cff",
]
TEXT = {".md", ".py", ".js", ".ts", ".json", ".html", ".toml", ".yml", ".sh", ".cff"}
BUILT = {"node_modules", "tmp", "dist", "pi", "runtime", ".git", ".superpowers"}


def texts():
    yield from [*ROOT.glob("*.md"), ROOT / "pyproject.toml", ROOT / "CITATION.cff"]
    for folder in ("docs", "src", "tests", "tools", "desktop", "pi-math"):
        for path in (ROOT / folder).rglob("*"):
            if path.suffix in TEXT and not BUILT & set(path.relative_to(ROOT).parts):
                yield path
    for folder in (".github", ".claude"):
        yield from (p for p in (ROOT / folder).rglob("*") if p.suffix in TEXT)


def test_the_repository_has_one_address():
    """`[project.urls]` in pyproject.toml is the source. Every other place names
    the same repository, with or without `github.com/` before it."""
    import tomllib

    urls = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["urls"]
    found = re.fullmatch(r"https://github\.com/([\w-]+)/([\w-]+)", urls["Repository"])
    assert found, urls["Repository"]
    owner, name = found.groups()
    for path in texts():
        text = path.read_text(encoding="utf-8", errors="replace")
        for other in re.findall(rf"\b{owner}/([A-Za-z0-9_-]+)", text):
            assert other == name or other in OTHERS, f"{path}: {owner}/{other}"
    for place in CARRY:
        assert f"{owner}/{name}" in (ROOT / place).read_text(), place


def test_the_contacts_need_no_address():
    for name in ("SECURITY.md", "CODE_OF_CONDUCT.md", "CONTRIBUTING.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "INSERT" not in text
        assert not re.search(r"[\w.+-]+@[\w-]+\.\w+", text), name


def test_pinned_revisions_agree_everywhere():
    """CI and the setup guide install exactly the revisions of MathHarness and
    of the examples that the setup script names."""
    setup = (ROOT / "tools/dev-setup.sh").read_text()
    pins = dict(re.findall(r"^(harness|examples)=([0-9a-f]{40})$", setup, re.MULTILINE))
    assert set(pins) == {"harness", "examples"}
    for path in (".github/workflows/ci.yml", "docs/dev/setup.md"):
        text = (ROOT / path).read_text()
        assert set(re.findall(r"\b[0-9a-f]{40}\b", text)) == set(pins.values()), path
        for folder in ("erdos-straus", "five-over-n"):
            assert folder in text, f"{path} does not name {folder}"


# The contract's one sentence for a checkout that carries more names these two.
WHERE_THERE = {"docs/kb/README.md", "docs/kb/working-agreement.md"}


def test_the_contract_names_only_pages_that_everybody_has():
    """AGENTS.md is one text for the public repository and for the one its
    maintainers work in. It speaks of nobody and sends nobody to a page that
    only one of the two has."""
    text = (ROOT / "AGENTS.md").read_text()
    assert not re.search(r"\bthe owner\b|\bowner's\b|\bowner-", text, re.IGNORECASE)
    named = set(re.findall(r"`([\w./-]+(?:/|\.(?:md|py|js|html|toml|sh)))`", text))
    named |= {link.partition("#")[0] for link in re.findall(r"\]\(([^)]+)\)", text)}
    assert len(named) >= 8, named
    for name in sorted(named - WHERE_THERE):
        assert (ROOT / name).exists(), name
    # The two pages of a fuller checkout are named in plain words, not linked.
    for name in WHERE_THERE:
        assert f"`{name}`" in text and f"({name}" not in text


def test_the_contract_keeps_the_rule_on_addresses():
    """Codex and pi read AGENTS.md and nothing beside it, so the rule on
    addresses stands there, whatever else moves."""
    text = (ROOT / "AGENTS.md").read_text()
    section = text.partition("## Commits and addresses")[2].partition("\n## ")[0]
    for must in (
        "users.noreply.github.com",
        "never a private one",
        "git config user.email",
        "git log --all --format='%ae%n%ce'",
        "do not push",
        "Signed-off-by",
    ):
        assert must in section, must
    # No push or paid run without a word, and never a commit to main.
    for must in ("without explicit authorization", "never commit to `main`"):
        assert must in text, must


def test_the_contract_holds_the_rules_that_contributing_names():
    """CONTRIBUTING.md says AGENTS.md holds all of its rules, for people and
    for agents. An agent reads AGENTS.md and nothing beside it."""
    assert "holds all of these rules" in (ROOT / "CONTRIBUTING.md").read_text()
    text = (ROOT / "AGENTS.md").read_text()
    section = text.partition("## What the product is")[2].partition("\n## ")[0]
    for must in (
        "No rankings, scores or model guesses",
        "Plain mathematical words",
        "No default model",
        "Only the mathematician",
        "docs/adr/0020-workbench.md",
        "docs/adr/0022-partner-works.md",
        "docs/adr/0025-pi-everywhere.md",
    ):
        assert must in section, must


def test_the_index_of_the_records_says_where_their_design_pages_are():
    text = (ROOT / "docs/adr/README.md").read_text()
    assert "kept outside the public repository" in text


def test_the_program_the_website_and_the_icon_have_one_accent_colour():
    def accents(name):
        text = (ROOT / name).read_text()
        return re.findall(r"--accent: (#[0-9a-f]{6});", text)

    light, dark = accents("src/mathfactory/static/workspace.css")
    assert accents("docs/site/style.css") == [light, dark]
    mark = (ROOT / "docs/site/mark.svg").read_text()
    assert set(re.findall(r"#[0-9a-f]{6}", mark)) == {light, dark}
    assert dark in (ROOT / "desktop/build/icon.svg").read_text()
    assert dark in (ROOT / "desktop/build/mark.py").read_text()
