# Make a release

[Development](README.md) · [Changelog](../../CHANGELOG.md) · [Security](security.md)

For the maintainer. CI builds a release from a tag and leaves it as a **draft**, which only people with write access to the repository see. Publishing it is a separate step by hand.

## The version

It is written in `pyproject.toml`, for example `0.2.0`. The window and pi.math have the same one in `desktop/package.json`, `pi-math/package.json` and their lock files. `CITATION.cff` has it as `pyproject.toml` does. A version that turns out faulty is followed by the next number, `0.2.1`. Previews are possible but not used: `0.3.0a1` for an alpha, `b` for a beta, `rc` for a candidate; npm writes the first `0.3.0-alpha.1`.

```bash
python tools/release.py check     # do they agree?
```

## Steps

1. On a branch: set the version in `pyproject.toml` and in `CITATION.cff`, run `uv lock`, then `npm version <version> --no-git-tag-version` in `desktop/` and in `pi-math/`.
2. Look for a newer Python and MathHarness for the package: version and digests in `desktop/python.json`. The digests stand in `SHA256SUMS` of [python-build-standalone](https://github.com/astral-sh/python-build-standalone/releases) and on PyPI.
3. In `CHANGELOG.md`, replace *unreleased* by the date. This section becomes the release notes.
4. Merge it when CI is green.
5. Tag the merged commit and push the tag:

   ```bash
   git config user.email            # the noreply address?
   git tag -a v0.2.0 -m "Math Factory 0.2.0"
   git push origin v0.2.0
   ```

6. The workflow *Release* checks that tag, versions and changelog agree, builds the Python packages twice and compares them, checks the locked versions for known vulnerabilities, builds the window for Linux (`.deb` and AppImage) and macOS, fills in `install.sh` for exactly these packages, and drafts the release with one `SHA256SUMS`.
7. Read the draft and try its files, with the script that people will use:

   ```bash
   gh release download v0.2.0 -D ~/mathfactory-0.2.0
   cd ~/mathfactory-0.2.0 && sha256sum -c SHA256SUMS
   sh install.sh --from .
   ```

8. Publish it on GitHub as a full release, or delete it. The line on the install page takes `releases/latest`, which leads neither to a draft nor to a pre-release: a release marked as one is not found by it. Then run that line once on a fresh system.

## Build the same files yourself

```bash
git checkout v0.2.0
SOURCE_DATE_EPOCH=$(git log -1 --format=%ct) uv build
sha256sum dist/*
```

The wheel and the source package have the same bytes as in the release. The window's packages do not: electron-builder writes times into them.

To install exactly the tested versions, use the attached `requirements.txt`:

```bash
uv tool install --constraints requirements.txt ./mathfactory-*.whl
```
