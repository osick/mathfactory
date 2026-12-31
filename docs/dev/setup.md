# Setup

[Overview](../../README.md) · [Development](README.md) · [Run modes and storage](operations.md)

## Prepare a checkout

`bash tools/dev-setup.sh` makes what a checkout needs under its Git-ignored `tmp/`: a Python environment with Math Factory, MathHarness at the revision the tests are written for, the two public examples as test material, and `tmp/dev-env.sh` with the variables the tests read. It says what it could not find. Then:

```bash
. tmp/dev-env.sh
tmp/venv/bin/python -m pytest -q
tmp/venv/bin/mathfactory dev --mh "$MF_MH" --project "erdos=$MF_ERDOS" --project "five=$MF_FIVE"
```

Open http://127.0.0.1:8765. Stop with Ctrl+C. The same steps by hand follow.

## Run from a clean checkout

Use Python 3.11+ and Git. Run these commands from Math Factory in a POSIX shell. The examples below use fresh temporary clones and explicit commits so existing worktrees stay untouched.

```bash
python3 -m venv .venv
. .venv/bin/activate
work=$(mktemp -d)
git clone https://github.com/osick/mathharness.git "$work/mh"
git -C "$work/mh" checkout --detach 9222912f6254cd68f6997b9bfea816e113b73c3c
git clone --filter=blob:none --sparse https://github.com/osick/mathharness-examples.git "$work/examples"
git -C "$work/examples" sparse-checkout set five-over-n
git -C "$work/examples" checkout --detach d02d08475a75589d98e11611bd069b17464b65ae
python -m pip install -e '.[dev,browser]' "$work/mh"
python -m playwright install firefox
export MF_MH="$VIRTUAL_ENV/bin/mh"
export MF_ERDOS="$work/mh/examples/erdos-straus"
export MF_FIVE="$work/examples/five-over-n"
python -m pytest -q
mathfactory dev --mh "$MF_MH" --project "erdos=$MF_ERDOS" --project "five=$MF_FIVE"
```

Open http://127.0.0.1:8765. The local API has no authentication or OS sandbox. Keep it on loopback and only admit trusted directories containing mh.toml. Never point it at untrusted projects. The raw snapshot may include confidential material. For other projects repeat `--project ID=PATH`. Use Refresh to read changes.

Keep the server on loopback. A private launch link grants owner access, so keep it secret. All commands and where they store data are in [run modes and storage](operations.md).

## Development checks

Start with [AGENTS.md](../../AGENTS.md). Work on a feature branch cut from `main`.

```bash
python -m pip install -e '.[dev,browser]'
ruff check src tests tools          # lint
ruff format --check src tests tools # formatting
mypy                                # types, including untyped function bodies
python -m pytest -q           # unit suite
node --test tests/js/*.test.js # browser script units, also run by pytest when Node is installed
node --test pi-math/test/*.test.js # the pi package; with pi itself after `npm install --ignore-scripts` in pi-math/
```

The unit suite needs no MathHarness. With `MF_MH`, `MF_ERDOS` and `MF_FIVE` exported as in the [setup guide](#run-from-a-clean-checkout) the same command also runs the live adapter, API and Firefox tests. Set `MF_FIREFOX` to a Firefox executable to include the offline demo test and to choose the browser build. Set `MF_IMAGES` to a directory to keep screenshots.

The tests of the Partner at work need pi: `npm ci --ignore-scripts --prefix pi-math`, and `MF_MH`. They drive real pi against a scripted model on this computer (`tests/bench.py`), in a home folder of their own; no provider is called. `tests/test_orders_page.py` also takes a Chromium from `MF_CHROMIUM`, and keeps its pictures in `MF_PICTURES`.

```bash
python -m pytest -q --cov --cov-report=term   # full suite with coverage
```

CI runs lint, formatting, types and a parse check of the browser scripts, the unit suite on Python 3.11 to 3.13, and the full suite with Firefox under an 80% coverage gate.

The static client renders Markdown headings, lists, emphasis, links, tables and code using local markdown-it 14.3.0. Embedded HTML stays inert and remote images are suppressed. Math uses locally bundled KaTeX 0.16.22 with trust disabled. The graph cockpit is drawn by locally bundled Cytoscape.js 3.35.1. No JavaScript build tool is required. The v1 [snapshot schema](../../contracts/snapshot-v1.schema.json) describes the fields consumed by the application. Unknown fields pass through. The adapter additionally rejects duplicate node IDs. The abbreviated test fixture comes from the pinned Erdős–Straus example with one node and one check retained and long bodies omitted. Never use it as live data.
