#!/bin/sh
# Installs Math Factory, or updates it. The same line does both:
#
#   curl -fsSL https://github.com/osick/mathfactory/releases/latest/download/install.sh | sh
#
# It takes the package for this computer from the release this script came with,
# compares its SHA-256, and installs it: the .deb through apt on Ubuntu, Debian
# and WSL2, the AppImage on other Linux systems, the application on a Mac. It
# asks for the administrator's password for apt only, and touches no project.
# The .deb brings the exception that Ubuntu's AppArmor needs for the window, and
# takes it away when it is removed. This script adds no other.
#
# In the repository this file is a template: tools/release.py fills in the two
# values below. Everything is in functions, and the last line starts it, so a
# script that arrives cut off does nothing.
set -u

VERSION='@VERSION@'
SUMS='@SUMS@'

HOME_PAGE=https://github.com/osick/mathfactory
DETAILS=$HOME_PAGE/blob/main/docs/guide/install-details.md

# For the tests: a folder that stands in for the root folder.
ROOT=${MF_INSTALL_ROOT:-}

from=
work=
mounted=
part=
aside=
changed=

say() { printf '%s\n' "$*"; }

stop() {
  printf '\n%s\n' "$*" >&2
  [ -n "$changed" ] || printf '%s\n' "Nothing was changed." >&2
  exit 1
}

has() { command -v "$1" > /dev/null 2>&1; }

clean() {
  # A replaced application goes back when the new one did not arrive.
  if [ -n "$aside" ] && [ -e "$aside" ] && [ ! -e "$app" ]; then mv "$aside" "$app"; fi
  # A copy that did not become whole.
  [ -z "$part" ] || rm -rf "$part"
  if [ -n "$mounted" ]; then
    hdiutil detach -quiet "$mounted" > /dev/null 2>&1 < /dev/null \
      || hdiutil detach -force -quiet "$mounted" > /dev/null 2>&1 < /dev/null \
      || return
  fi
  [ -z "$work" ] || rm -rf "$work"
}

usage() {
  say "Installs Math Factory, or updates it."
  say ""
  say "  sh install.sh                 from the release on GitHub"
  say "  sh install.sh --from FOLDER   from files that are already here"
  say ""
  say "More: $DETAILS"
}

# --- What this computer is -------------------------------------------------

# Sets: system (what it is called), kind (deb, wsl, appimage or mac) and
# suffix (the end of the package's name).
look() {
  case $(uname -s) in
    Linux) look_linux ;;
    Darwin) look_mac ;;
    *) no_package "this system" ;;
  esac
}

no_package() {
  stop "There is no package for $1. Other ways: $DETAILS"
}

look_linux() {
  case $(uname -m) in
    x86_64 | amd64) ;;
    *) no_package "Linux on this processor ($(uname -m))" ;;
  esac
  system=$(. "$ROOT/etc/os-release" 2> /dev/null; printf '%s' "${PRETTY_NAME:-Linux}")
  family=$(. "$ROOT/etc/os-release" 2> /dev/null; printf '%s' "${ID:-} ${ID_LIKE:-}")
  system=${system:-Linux}
  kernel=$(cat "$ROOT/proc/sys/kernel/osrelease" 2> /dev/null)
  case " $family " in
    *" debian "* | *" ubuntu "*) kind=deb suffix=amd64.deb ;;
    # They have another C library, or no usual place for programs.
    *" alpine "* | *" nixos "*) no_package "$system" ;;
    *) kind=appimage suffix=x86_64.AppImage ;;
  esac
  case $kernel in
    *-Microsoft) stop "This is WSL 1. Math Factory needs WSL2: in PowerShell, wsl --set-version Ubuntu 2" ;;
    *microsoft*)
      [ "$kind" = deb ] || stop "Under Windows, use Ubuntu: in PowerShell, wsl --install -d Ubuntu"
      kind=wsl
      ;;
  esac
}

look_mac() {
  release=$(sw_vers -productVersion)
  system="macOS $release"
  [ "${release%%.*}" -ge 13 ] 2> /dev/null || stop "Math Factory needs macOS 13 or later. This is $release."
  kind=mac
  suffix=x64.dmg
  # A terminal under Rosetta calls an Apple processor x86_64.
  if [ "$(uname -m)" = arm64 ] || [ "$(sysctl -n hw.optional.arm64 2> /dev/null)" = 1 ]; then
    suffix=arm64.dmg
  fi
  closed
}

closed() {
  if pgrep -f "Math Factory.app/Contents/MacOS/Math Factory" > /dev/null 2>&1; then
    stop "Math Factory is open. Quit it, then run this again."
  fi
}

# --- The package -----------------------------------------------------------

# Sets: name, the package's, from the list of checksums.
choose() {
  case $VERSION in
    @*)
      [ -n "$from" ] || stop "This is the template of the script. Use the one of a release, or --from FOLDER."
      SUMS=$(cat "$from/SHA256SUMS" 2> /dev/null) || stop "There is no SHA256SUMS in $from."
      ;;
  esac
  name=$(printf '%s\n' "$SUMS" \
    | sed -n "s/^[0-9a-f]\{64\} [ *]\(MathFactory-[0-9A-Za-z.-]*-$suffix\)\$/\1/p" | head -n 1)
  [ -n "$name" ] || stop "This release has no package for $system."
  number=${name#MathFactory-}
  number=${number%-"$suffix"}
}

# Sets: file, the package on this computer, compared with its checksum.
bring() {
  if [ -n "$from" ]; then
    file=$from/$name
    [ -f "$file" ] || stop "There is no $name in $from."
  else
    file=$work/$name
    address=$HOME_PAGE/releases/download/v$VERSION/$name
    say "Downloading ..."
    # The curl of a snap cannot write here; then wget may.
    { has curl && curl -fL --retry 2 --progress-bar -o "$file" "$address" < /dev/null; } \
      || { has wget && wget -O "$file" "$address" < /dev/null; } \
      || stop "$name could not be downloaded. Is there a network? $address"
  fi
  wanted=$(printf '%s\n' "$SUMS" | grep "[ *]$name\$" | cut -c 1-64)
  if has sha256sum; then
    found=$(sha256sum < "$file" | cut -c 1-64)
  else
    found=$(shasum -a 256 < "$file" | cut -c 1-64)
  fi
  [ "$wanted" = "$found" ] || stop "$name does not have the checksum of the release. Try again later."
}

# --- Ubuntu, Debian, WSL2 --------------------------------------------------

install_deb() {
  if [ -n "$admin" ]; then
    say "Your system may ask for your password now."
    # sudo asks on the terminal itself, also when this script comes through a
    # pipe. Not `sudo -v`, which asks also those who need no password.
    sudo true < /dev/null || stop "Without the administrator's password the package cannot be installed."
  fi
  changed=1
  # A fresh system does not know yet where its packages are.
  apt_get -q -o DPkg::Lock::Timeout=600 update || say "apt could not read all of its sources. Going on."
  # apt reads the file as a user of its own.
  chmod 755 "$work"
  # A fresh system updates itself first: wait for that.
  apt_get -q -y -o DPkg::Lock::Timeout=600 install "$file" || stop "apt could not install the package. Its reason stands above."
}

apt_get() {
  $admin env DEBIAN_FRONTEND=noninteractive NEEDRESTART_SUSPEND=1 apt-get "$@" < /dev/null
}

# On WSL2 no window starts it, so the terminal needs the two commands.
link_commands() {
  bin=$HOME/.local/bin
  mkdir -p "$bin" 2> /dev/null
  start_with="Start it with:  mathfactory open"
  case ":$PATH:" in
    *":$bin:"*) ;;
    *) start_with="Open a new terminal, then start it with:  mathfactory open" ;;
  esac
  for command in mathfactory mh; do
    target="/opt/Math Factory/resources/runtime/bin/$command"
    link=$bin/$command
    [ "$(readlink "$link" 2> /dev/null)" != "$target" ] || continue
    other=$(command -v "$command" 2> /dev/null)
    if [ -e "$link" ] || [ -L "$link" ]; then other=$link; fi
    if [ -n "$other" ]; then
      say "You have a $command already, $other. It stays. This one is $target"
    elif ln -s "$target" "$link" 2> /dev/null; then
      continue
    else
      say "$link could not be made."
    fi
    [ "$command" = mh ] || start_with="Start it with:  \"$target\" open"
  done
}

# --- Other Linux -----------------------------------------------------------

install_appimage() {
  folder=$HOME/Applications
  place=$folder/$name
  mkdir -p "$folder" || stop "$folder could not be made."
  # Whole or not at all: a new name first, then the right one.
  part=$place.part
  { cp "$file" "$part" && chmod 755 "$part" && mv -f "$part" "$place"; } \
    || stop "$place could not be written."
  part=
  changed=1
  menu_entry
}

menu_entry() {
  data=${XDG_DATA_HOME:-$HOME/.local/share}
  entry=$data/applications/mathfactory.desktop
  # The mark of an entry that this script wrote, with the file it starts.
  mark=X-MathFactory-File=
  before=
  if [ -e "$entry" ]; then
    before=$(sed -n "s/^$mark//p" "$entry" | head -n 1)
    if [ -z "$before" ]; then
      say "Your own menu entry stays: $entry"
      start_with="Start it: $place"
      return
    fi
  fi
  # Signs that mean something else in a menu entry.
  case $place in
    *[\"\`\$\\%]*)
      start_with="Start it: $place"
      return
      ;;
  esac
  icon=$data/icons/hicolor/1024x1024/apps/mathfactory-window.png
  mkdir -p "$data/applications" "${icon%/*}" 2> /dev/null
  (cd "$work" && "$place" --appimage-extract .DirIcon && "$place" --appimage-extract 'usr/share/icons/*') \
    > /dev/null 2>&1 < /dev/null
  cp "$work/squashfs-root/.DirIcon" "$icon" 2> /dev/null
  way=
  fuse || way=" --appimage-extract-and-run"
  cat > "$work/mathfactory.desktop" << END
[Desktop Entry]
Type=Application
Name=Math Factory
Comment=A workbench for mathematical research
Exec="$place"$way
Icon=$icon
Terminal=false
Categories=Science;
StartupWMClass=mathfactory
$mark$place
END
  # Whole or not at all, here too. The entry of before still starts the version
  # of before, so both stay when the new one cannot be written.
  part=$entry.part
  if ! { cp "$work/mathfactory.desktop" "$part" && mv -f "$part" "$entry"; } 2> /dev/null; then
    say "The menu entry could not be written: $entry"
    start_with="Start it: $place"
    return
  fi
  part=
  if has update-desktop-database; then update-desktop-database "$data/applications" > /dev/null 2>&1; fi
  # The version before, if this script put it there.
  case $before in
    "$place") ;;
    "$folder"/MathFactory-*-x86_64.AppImage) rm -f "$before" ;;
  esac
}

# Whether an AppImage can open itself: it needs FUSE 2.
fuse() {
  has fusermount || return 1
  for lib in /lib64 /usr/lib64 /lib /usr/lib /lib/x86_64-linux-gnu /usr/lib/x86_64-linux-gnu; do
    [ ! -e "$ROOT$lib/libfuse.so.2" ] || return 0
  done
  return 1
}

# --- macOS -----------------------------------------------------------------

install_mac() {
  folder=$ROOT/Applications
  [ -w "$folder" ] || folder=$HOME/Applications
  app="$folder/Math Factory.app"
  mkdir -p "$folder" "$work/dmg"
  mounted=$work/dmg
  hdiutil attach -quiet -nobrowse -readonly -noautoopen -mountpoint "$mounted" "$file" < /dev/null \
    || stop "$name could not be opened."
  new="$folder/.Math Factory.new.app"
  rm -rf "$new"
  part=$new
  ditto "$mounted/Math Factory.app" "$new" || stop "Math Factory could not be copied to $folder."
  closed
  if [ -e "$app" ]; then
    aside="$folder/.Math Factory.old.app"
    rm -rf "$aside"
    mv "$app" "$aside" || stop "The earlier Math Factory could not be replaced."
  fi
  mv "$new" "$app" || stop "Math Factory could not be put into $folder."
  part=
  changed=1
  [ -z "$aside" ] || rm -rf "$aside"
}

# ---------------------------------------------------------------------------

main() {
  while [ $# -gt 0 ]; do
    case $1 in
      --from)
        [ $# -ge 2 ] || stop "--from needs a folder."
        from=$(cd "$2" 2> /dev/null && pwd) || stop "There is no folder $2."
        shift 2
        ;;
      -h | --help)
        usage
        exit 0
        ;;
      *) stop "Not known: $1. See --help." ;;
    esac
  done
  look
  choose
  # Under sudo the home folder is the administrator's.
  if [ "$kind" != deb ] && [ "$(id -u)" = 0 ] && [ "${SUDO_USER:-root}" != root ]; then
    stop "Run this without sudo. It asks for the password itself where it needs one."
  fi
  admin=
  case $kind in
    deb | wsl)
      if [ "$(id -u)" != 0 ]; then
        has sudo || stop "Installing needs the administrator, and sudo is not here."
        admin=sudo
      fi
      ;;
  esac
  [ -n "$from" ] || has curl || has wget || stop "Downloading needs curl or wget."

  say "Math Factory $number for $system"
  say "  package    $name"
  case $kind in
    deb) say "  installs   it, with Git and the programs of the sandbox, through apt" ;;
    wsl)
      say "  installs   it, with Git and the programs of the sandbox, through apt"
      say "  adds       the commands mathfactory and mh in ~/.local/bin"
      ;;
    appimage) say "  puts       it into ~/Applications, with an entry in your menu" ;;
    mac) say "  puts       Math Factory into Applications. It is not signed by Apple." ;;
  esac
  say ""

  trap clean EXIT
  trap 'stop "Stopped."' HUP INT TERM
  work=$(mktemp -d "${TMPDIR:-/tmp}/mathfactory.XXXXXX") || stop "There is no place for temporary files."
  bring
  case $kind in
    deb)
      install_deb
      start_with="Start Math Factory from your applications."
      ;;
    wsl)
      install_deb
      link_commands
      ;;
    appimage)
      start_with="Start Math Factory from your applications."
      install_appimage
      ;;
    mac)
      install_mac
      start_with="Start Math Factory from Applications."
      ;;
  esac
  say ""
  say "Done. $start_with"
  case $kind in
    appimage) has git || say "Git is missing. Install the package git of your system first." ;;
    mac)
      if ! xcode-select -p > /dev/null 2>&1; then
        say "Git is missing. macOS offers Apple's command line tools now, which bring it."
        xcode-select --install > /dev/null 2>&1
      fi
      ;;
  esac
  exit 0
}

main "$@"
