#!/bin/bash
# Xbox PC for Batocera and HippOS: the installer. This one file is all you
# need. Run in a terminal (F1 > Applications > xterm, or SSH):
#     curl -fsSL https://raw.githubusercontent.com/rmach89/XboxPC-bato-hippos/main/install.sh | bash
# It downloads the rest of Xbox PC from GitHub, then installs it. Run it
# again to update; your settings, sign-in and games are kept.
# Options, set before "bash":
#   XBOXPC_APPIMAGE=<file>          use a Nexus Launcher AppImage you already have
#   XBOXPC_BRANCH=<branch>          install from another branch (default main)
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
    ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
else
    ROOT=/nonexistent
fi
USERDATA=/userdata
FILES=$USERDATA/system/add-ons/xboxpc
LOGDIR=$USERDATA/system/logs
REPO="${XBOXPC_REPO:-rmach89/XboxPC-bato-hippos}"
BRANCH="${XBOXPC_BRANCH:-main}"

say()  { echo "[Xbox PC] $*"; }
fail() { echo "[Xbox PC] ERROR: $*" >&2; exit 1; }

[ -d "$USERDATA/system" ] || fail "This must be run on Batocera or HippOS ($USERDATA/system not found)."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is needed and wasn't found."
OS=batocera
[ -f "${XBOXPC_HIPPOS_VERSION:-/usr/share/hippos/version}" ] && OS=hippos
case "$(uname -m)" in
    x86_64|amd64) ;;
    aarch64|arm64) say "Note: Nexus Launcher's ARM64 support is experimental (it needs FEX for Windows games)." ;;
    *) fail "Nexus Launcher has no build for this processor ($(uname -m)). Nothing was installed." ;;
esac

# on its own: download the package from GitHub, then run its installer
if [ ! -f "$ROOT/system/add-ons/xboxpc/Install-XboxPC.sh" ]; then
    command -v curl >/dev/null 2>&1 || fail "curl is needed to download Xbox PC."
    say "Downloading Xbox PC from GitHub ($REPO, $BRANCH)..."
    TMPD="$(mktemp -d "$USERDATA/.xboxpc-download.XXXXXX")" || fail "Couldn't make a folder in $USERDATA."
    curl -fL -m 900 --progress-bar -o "$TMPD/package.zip" "https://codeload.github.com/$REPO/zip/refs/heads/$BRANCH" \
        || { rm -rf "$TMPD"; fail "Couldn't download Xbox PC (no internet?). Nothing was installed."; }
    python3 -I -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$TMPD/package.zip" "$TMPD/x" \
        || { rm -rf "$TMPD"; fail "Couldn't unpack the download."; }
    PKG="$(dirname "$(find "$TMPD/x" -maxdepth 3 -name install.sh | head -n1)")"
    [ -f "$PKG/system/add-ons/xboxpc/Install-XboxPC.sh" ] || { rm -rf "$TMPD"; fail "The download doesn't look like Xbox PC."; }
    if [ ! -t 0 ] && ( : < /dev/tty ) 2>/dev/null; then bash "$PKG/install.sh" < /dev/tty; else bash "$PKG/install.sh"; fi; rc=$?
    rm -rf "$TMPD"
    exit $rc
fi

say "Installing Xbox PC $(cat "$ROOT/system/add-ons/xboxpc/VERSION" 2>/dev/null) (your Microsoft Store and PC Game Pass games) on $OS..."
mkdir -p "$FILES" "$LOGDIR" || fail "Could not create folders."
for f in "$ROOT/system/add-ons/xboxpc/"*; do
    name="$(basename "$f")"
    if [ "$name" = config.json ] && [ -f "$FILES/config.json" ]; then
        say "Keeping your existing config.json."
        continue
    fi
    cp -rf "$f" "$FILES/" || fail "Could not copy $name."
done
[ -f "$ROOT/README.md" ] && cp -f "$ROOT/README.md" "$FILES/README.md"

say "Setting up Xbox PC and downloading Nexus Launcher (about 200 MB)..."
XBOXPC_APPIMAGE="${XBOXPC_APPIMAGE:-}" bash "$FILES/Install-XboxPC.sh"
cat "$LOGDIR/xboxpc-install.log" 2>/dev/null
[ -f "$USERDATA/system/configs/emulationstation/es_systems_xboxpc.cfg" ] || fail "Xbox PC didn't install; see above."
echo
say "Done. Restart EmulationStation (Main Menu > Quit > Restart EmulationStation) to see Xbox PC."
say "Then open Nexus Launcher from the Xbox PC list, sign in, and install the Nexus Runtime from its Settings."
exit 0
