#!/bin/bash
# Starts a packed window as a person would who has nothing yet: an empty home
# folder and no tools on the search path. Waits until its page is loaded, then
# stops it and everything it started.
#
#   desktop/test/started.sh PROGRAM [ARGUMENT...]
#
# On Linux the window gets a display of its own (Xvfb), never a person's. On
# macOS it is started as it is. Run by window.yml after electron-builder.
set -uo pipefail
[ $# -ge 1 ] || { echo "Usage: started.sh PROGRAM [ARGUMENT...]" >&2; exit 2; }
wait_for=${MF_STARTED_WAIT:-60}
home=$(mktemp -d)
# A temporary folder of its own: an AppImage unpacks itself there and clears
# it only when it ends by itself. Left behind in the shared one, it would keep
# another user from starting the same AppImage.
tmp=$(mktemp -d)
log=$(mktemp)
display=
xvfb=
window=

stop() {
  if [ -n "$window" ]; then
    # The window first, so that it can close its server itself. Then the
    # rest: the window and what it started are one group of processes.
    kill -TERM "$window" 2> /dev/null
    for _ in $(seq 1 25); do
      kill -0 -- "-$window" 2> /dev/null || break
      sleep 0.2
    done
    kill -KILL -- "-$window" 2> /dev/null
    wait "$window" 2> /dev/null
    # What left the group all the same: it still names the home folder.
    pkill -KILL -f "$home" 2> /dev/null
  fi
  [ -n "$xvfb" ] && kill "$xvfb" 2> /dev/null
  rm -rf "$home" "$tmp" "$log"
}
trap stop EXIT

if [ "$(uname)" = Linux ]; then
  number=$(mktemp)
  Xvfb -displayfd 3 -screen 0 1280x800x24 -nolisten tcp 3> "$number" 2> /dev/null &
  xvfb=$!
  for _ in $(seq 1 50); do
    [ -s "$number" ] && break
    sleep 0.1
  done
  display=":$(cat "$number")"
  rm -f "$number"
  [ "$display" != : ] || { echo "Xvfb did not start" >&2; exit 1; }
fi

ulimit -c 0 # a window that is stopped leaves no dump behind
set -m # the window in a group of its own, so that all of it can be stopped
env -i HOME="$home" TMPDIR="$tmp" USER="${USER:-trial}" LANG=C.UTF-8 PATH=/usr/bin:/bin \
  ${display:+DISPLAY="$display"} MF_DESKTOP_TRACE=1 "$@" > "$log" 2>&1 &
window=$!
set +m

loaded=1
for _ in $(seq 1 "$wait_for"); do
  if grep -q "^\[window\] page loaded" "$log"; then
    loaded=0
    break
  fi
  kill -0 "$window" 2> /dev/null || break
  sleep 1
done
grep -q "^\[window\] page loaded" "$log" && loaded=0

# The steps of the start, without the private part of the link.
grep "^\[window\]" "$log" | sed 's/#.*//'
if [ "$loaded" != 0 ]; then
  echo "The page was not loaded. What the window said:"
  tail -30 "$log" | sed 's/#.*//'
fi
exit "$loaded"
