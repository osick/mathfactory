#!/bin/bash
# The packages as a person gets them (ADR 0027), on a Linux with apt: installed
# by the system, started by a new user who has no Python tools, no `mh` and no
# pi. Then the sandbox, with the very lines that the window's button runs. Run
# by window.yml after electron-builder. It adds a user and packages, so run it
# only on a computer made for tests. Needs sudo, Xvfb and node.
set -euo pipefail
cd "$(dirname "$0")/.."
user=mf-trial
resources="/opt/Math Factory/resources"

# By the install script, through a pipe, as the line on the install page does it.
files=$(mktemp -d)
cp dist/MathFactory-*-amd64.deb "$files"
(cd "$files" && sha256sum MathFactory-* > SHA256SUMS)
chmod 755 "$files"
cat ../tools/install.sh | sh -s -- --from "$files"
rm -rf "$files"
sudo useradd -m "$user" 2> /dev/null || true

as_user() {
  sudo -u "$user" env -i -C "/home/$user" HOME="/home/$user" USER="$user" LANG=C.UTF-8 \
    PATH=/usr/bin:/bin "$@"
}

# Starts a window and waits until its page is loaded.
starts() {
  local log
  log=$(mktemp)
  chmod 666 "$log"
  as_user MF_DESKTOP_TRACE=1 xvfb-run -a "$@" > "$log" 2>&1 &
  for _ in $(seq 1 60); do
    grep -q "page loaded" "$log" && break
    sleep 1
  done
  sudo pkill -u "$user" || true
  wait || true
  # A window that said nothing must not end the script here, before its log is shown.
  grep "^\[window\]" "$log" | sed 's/#.*//' || true
  grep -q "page loaded" "$log" || { tail -30 "$log" | sed 's/#.*//'; return 1; }
}

doctor() {
  as_user "$resources/runtime/bin/mathfactory" doctor "$@" || true
}
state() {
  doctor --json | node -e '
    const found = JSON.parse(require("fs").readFileSync(0, "utf8")).checks;
    console.log(found.find((c) => c.name === process.argv[1])?.state);' "$1"
}

echo "== The window from the .deb, with Chromium's own sandbox on"
starts mathfactory-window

echo "== The doctor"
for name in Git Python Window MathHarness "pi, for the Partner"; do
  test "$(state "$name")" = ok || { echo "$name is not there"; doctor; exit 1; }
done

echo "== The sandbox"
lines=$(node -p 'require("./sandbox").plan()?.lines ?? ""')
if [ -n "$lines" ]; then
  echo "before: $(state 'Sandbox for the Partner')"
  echo "$lines" | sudo sh > /dev/null
fi
test "$(state 'Sandbox for the Partner')" = ok || { doctor; exit 1; }
test -z "$(node -p 'require("./sandbox").plan()?.lines ?? ""')"
echo "it holds"

echo "== The AppImage"
# FUSE 2 is not on every system; the AppImage can also unpack itself. Ubuntu
# keeps Chromium's sandbox from an AppImage, which is why there is a .deb.
appimage=/tmp/MathFactory-trial.AppImage
sudo cp dist/MathFactory-*-x86_64.AppImage "$appimage"
sudo chmod 755 "$appimage"
starts "$appimage" --appimage-extract-and-run --no-sandbox
as_user "/home/$user/.local/share/mathfactory/runtime/current/bin/mh" --version

sudo apt-get remove -y mathfactory > /dev/null
test ! -e "$resources"
sudo rm -f "$appimage"
echo "Installed, started, removed."
