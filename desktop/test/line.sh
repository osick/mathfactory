#!/bin/bash
# The install script (tools/install.sh) on a bare system, through a pipe, as
# the line on the install page runs it, but with the packages of desktop/dist:
#
#   desktop/test/line.sh IMAGE...      for example ubuntu:24.04 fedora:41
#
# Each image is a container of its own, with nothing but what the system
# brings. No window: a container has no display. Needs docker or podman.
set -uo pipefail
[ $# -ge 1 ] || { echo "Usage: line.sh IMAGE..." >&2; exit 2; }
cd "$(dirname "$0")/.."
engine=$(command -v docker || command -v podman) || { echo "No docker or podman" >&2; exit 2; }
files=$(mktemp -d)
trap 'rm -rf "$files"' EXIT
ln dist/MathFactory-*-{amd64.deb,x86_64.AppImage} "$files" 2> /dev/null \
  || cp dist/MathFactory-*-{amd64.deb,x86_64.AppImage} "$files" || exit 1
cp ../tools/install.sh "$files"
(cd "$files" && sha256sum MathFactory-* > SHA256SUMS)
chmod -R a+rX "$files"

cat > "$files/inside.sh" << 'END'
set -euo pipefail
line() { cat /files/install.sh | sh -s -- --from /files; }
fail() { echo "FAILED: $*"; exit 1; }
states() { # PROGRAM NAME...: the doctor calls each of them ok
  local program=$1 told name
  shift
  told=$("$program" doctor 2>&1) || true
  for name; do
    grep -qE "^ +ok +$name" <<< "$told" || { echo "$told"; fail "$name"; }
  done
}
export -f line fail states
# As a person of their own, without the administrator's rights. Not every bare
# system has su or runuser.
person() {
  chroot --userspec=person:person / env HOME=/home/person USER=person bash -c "cd; $1"
}

if command -v apt-get > /dev/null; then
  line > /tmp/log 2>&1 || { tail -20 /tmp/log; fail "install"; }
  grep "^Done" /tmp/log
  runtime="/opt/Math Factory/resources/runtime/bin"
  window="/opt/Math Factory/mathfactory-window"
  if ldd "$window" | grep "not found"; then fail "a library is missing"; fi
  useradd -m person
  person "states '$runtime/mathfactory' Python Git Window MathHarness 'pi, for'"
  line > /tmp/log 2>&1 || { tail -20 /tmp/log; fail "a second time"; }
  apt-get remove -y mathfactory > /dev/null 2>&1
  [ ! -e "$runtime" ] || fail "remove"
else
  # Git is not there yet.
  command -v useradd > /dev/null || zypper -q -n install shadow > /dev/null
  useradd -m person
  person line > /tmp/log 2>&1 || { tail -20 /tmp/log; fail "install"; }
  command -v git > /dev/null || grep -q "Git is missing" /tmp/log || fail "Git was not named"
  grep "^Done" /tmp/log
  person line > /tmp/log 2>&1 || { tail -20 /tmp/log; fail "a second time"; }
  cat /home/person/.local/share/applications/mathfactory.desktop
  test -s /home/person/.local/share/icons/hicolor/1024x1024/apps/mathfactory-window.png || fail "icon"
  { dnf -q -y install git || zypper -q -n install git; } > /dev/null 2>&1 || fail "Git"
  person "Applications/MathFactory-*.AppImage --appimage-extract 'resources/*' > /dev/null
    states squashfs-root/resources/runtime/bin/mathfactory Python Git MathHarness"
fi
END

bad=0
for image; do
  echo "== $image"
  "$engine" run --rm -v "$files:/files:ro" "docker.io/$image" bash /files/inside.sh \
    && echo "Installed, updated, checked." || bad=1
done
exit "$bad"
