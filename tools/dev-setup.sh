#!/usr/bin/env bash
# Prepare a fresh checkout for the full test suite, the way CI does it (.github/workflows/ci.yml).
#
#   bash tools/dev-setup.sh
#
# Everything goes under the Git-ignored tmp/ of this checkout, where the documented commands expect it. It can be run again; what is there is kept. Needs python3 (3.11 or newer), git and, for pi.math and
# the window, npm. Root is not needed. It fetches from PyPI, npm and GitHub, and Firefox from Playwright's server.
#
# A part that cannot be installed is said and skipped: its tests are then skipped too, and CI stays the verdict
# for them. At the end it writes tmp/dev-env.sh with the variables the tests read.

set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
mkdir -p tmp/projects tmp/upstream
python="$root/tmp/venv/bin/python"
missing=()

say() { printf '== %s\n' "$*"; }

say "Python environment in tmp/venv"
[ -x "$python" ] || python3 -m venv tmp/venv
"$python" -m pip install -q --upgrade pip
"$python" -m pip install -q -e '.[dev,browser]'

# The revisions of MathHarness and of the examples that the tests are written for.
# CI and docs/dev/setup.md name the same ones (tests/test_docs.py compares them).
harness=9222912f6254cd68f6997b9bfea816e113b73c3c
examples=d02d08475a75589d98e11611bd069b17464b65ae

fetch() { # <folder> <address> <commit> [sparse folder]
  if [ ! -d "$1/.git" ]; then
    if [ -n "${4:-}" ]; then
      git clone -q --filter=blob:none --sparse "$2" "$1"
      git -C "$1" sparse-checkout set "$4"
    else
      git clone -q "$2" "$1"
    fi
  fi
  git -C "$1" fetch -q origin
  git -C "$1" checkout -q --detach "$3"
}

say "MathHarness at $harness"
fetch tmp/upstream/mathharness https://github.com/osick/mathharness.git "$harness"
"$python" -m pip install -q ./tmp/upstream/mathharness
say "The two pinned examples"
fetch tmp/upstream/examples https://github.com/osick/mathharness-examples.git "$examples" five-over-n
[ -d tmp/projects/erdos-straus ] || cp -R tmp/upstream/mathharness/examples/erdos-straus tmp/projects/
[ -d tmp/projects/five-over-n ] || cp -R tmp/upstream/examples/five-over-n tmp/projects/

say "Firefox for the browser tests"
firefox=""
if "$python" -m playwright install firefox >/dev/null 2>&1; then
  firefox="$("$python" -c 'from playwright.sync_api import sync_playwright as s; p = s().start(); print(p.firefox.executable_path); p.stop()' 2>/dev/null || true)"
fi
[ -n "$firefox" ] && [ -x "$firefox" ] || { firefox=""; missing+=("Firefox (the browser tests are skipped)"); }

electron=""
if command -v npm >/dev/null 2>&1; then
  say "pi for the pi.math tests"
  npm ci --ignore-scripts --no-audit --no-fund --prefix pi-math >/dev/null 2>&1 || missing+=("pi (the pi.math tests with pi are skipped)")
  say "Electron for the window tests"
  if npm ci --no-audit --no-fund --prefix desktop >/dev/null 2>&1 && [ -x desktop/node_modules/.bin/electron ]; then
    electron="$root/desktop/node_modules/.bin/electron"
  else
    missing+=("Electron (the window tests are skipped)")
  fi
else
  missing+=("npm (the pi.math tests with pi and the window tests are skipped)")
fi
command -v Xvfb >/dev/null 2>&1 || missing+=("Xvfb (the window tests are skipped; it needs root: apt-get install xvfb)")

{
  echo "export MF_MH=\"$root/tmp/venv/bin/mh\""
  echo "export MF_ERDOS=\"$root/tmp/projects/erdos-straus\""
  echo "export MF_FIVE=\"$root/tmp/projects/five-over-n\""
  [ -n "$firefox" ] && echo "export MF_FIREFOX=\"$firefox\""
  [ -n "$electron" ] && echo "export MF_ELECTRON=\"$electron\""
  echo "export PATH=\"$root/tmp/venv/bin:\$PATH\""
} >tmp/dev-env.sh

say "Ready. Before the tests:  . tmp/dev-env.sh"
"$root/tmp/venv/bin/mh" --version 2>/dev/null | sed 's/^/   /' || true
if [ "${#missing[@]}" -gt 0 ]; then
  say "Not installed:"
  printf '   %s\n' "${missing[@]}"
fi
