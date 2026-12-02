#!/bin/bash
# Downloads the latest Nexus Launcher AppImage from its GitHub releases
# (github.com/domsvoboda/nexus-launcher), checks it against the release's
# SHA-512 checksum, and puts it at nexus/Nexus-Launcher.AppImage.
#   Fetch-Nexus.sh              download the latest release
#   Fetch-Nexus.sh --if-missing only when no AppImage is there yet
# After that, Nexus Launcher updates itself from its own Settings.
# XBOXPC_APPIMAGE=<file> installs a local AppImage instead (no download).
FILES="${XBOXPC_HOME:-/userdata/system/add-ons/xboxpc}"
DEST="$FILES/nexus"
TARGET="$DEST/Nexus-Launcher.AppImage"
REPO="${XBOXPC_NEXUS_REPO:-domsvoboda/nexus-launcher}"

say() { echo "[Xbox PC] $*"; }

if [ "$1" = "--if-missing" ] && [ -x "$TARGET" ]; then
    exit 0
fi
mkdir -p "$DEST" || { say "Couldn't create $DEST."; exit 1; }

case "$(uname -m)" in
    x86_64|amd64)  ARCH=x86_64 ;;
    aarch64|arm64) ARCH=aarch64 ;;
    *) say "Nexus Launcher has no build for this processor ($(uname -m))."; exit 1 ;;
esac

if [ -n "$XBOXPC_APPIMAGE" ]; then
    [ -f "$XBOXPC_APPIMAGE" ] || { say "XBOXPC_APPIMAGE points to a missing file: $XBOXPC_APPIMAGE"; exit 1; }
    cp -f "$XBOXPC_APPIMAGE" "$TARGET.new" && chmod 0755 "$TARGET.new" && mv -f "$TARGET.new" "$TARGET" \
        || { say "Couldn't copy $XBOXPC_APPIMAGE."; exit 1; }
    echo "local $(basename "$XBOXPC_APPIMAGE")" > "$DEST/version"
    say "Installed the local AppImage $(basename "$XBOXPC_APPIMAGE")."
    exit 0
fi

command -v curl >/dev/null 2>&1 || { say "curl is needed to download Nexus Launcher."; exit 1; }
command -v sha512sum >/dev/null 2>&1 || { say "sha512sum is needed to check the download."; exit 1; }

say "Looking up the latest Nexus Launcher release..."
JSON="$(curl -fsSL -m 30 "https://api.github.com/repos/$REPO/releases/latest")" \
    || { say "Couldn't reach GitHub (no internet?). Nexus Launcher will be downloaded the next time you open Xbox PC."; exit 1; }
TAG="$(printf '%s' "$JSON" | python3 -I -c 'import json,sys; print(json.load(sys.stdin).get("tag_name",""))' 2>/dev/null)"
# the asset for this processor; prefer the current name over the older "Xodus-Nexus" one
URL="$(printf '%s' "$JSON" | python3 -I -c '
import json, re, sys
arch = sys.argv[1]
assets = [a.get("browser_download_url", "") for a in json.load(sys.stdin).get("assets", [])]
pick = [u for u in assets if re.search(r"/Nexus-Launcher-[0-9]+\.[0-9]+\.[0-9]+-%s\.AppImage$" % arch, u)] \
    or [u for u in assets if re.search(r"/Xodus-Nexus-[0-9]+\.[0-9]+\.[0-9]+-%s\.AppImage$" % arch, u)]
print(pick[0] if pick else "")' "$ARCH" 2>/dev/null)"
[ -n "$URL" ] || { say "The latest release ($TAG) has no AppImage for $ARCH."; exit 1; }
NAME="$(basename "$URL")"
if [ -f "$DEST/version" ] && [ "$(cat "$DEST/version")" = "$NAME" ] && [ -x "$TARGET" ]; then
    say "Nexus Launcher is already the latest ($NAME)."
    exit 0
fi

TMP="$DEST/.download"
rm -rf "$TMP"; mkdir -p "$TMP"
say "Downloading $NAME..."
curl -fL --retry 3 -m 900 --progress-bar -o "$TMP/image" "$URL" \
    || { rm -rf "$TMP"; say "The download failed. Nothing was changed."; exit 1; }
curl -fsSL -m 30 -o "$TMP/image.sha512sum" "$URL.sha512sum" \
    || { rm -rf "$TMP"; say "The release has no SHA-512 checksum for $NAME, so it wasn't installed."; exit 1; }
read -r expected expected_name _ < "$TMP/image.sha512sum"
expected="$(printf '%s' "$expected" | tr 'A-F' 'a-f' | tr -d '\r')"
expected_name="$(printf '%s' "${expected_name#\*}" | tr -d '\r')"
actual="$(sha512sum < "$TMP/image" | awk '{print $1}')"
if ! printf '%s' "$expected" | grep -qE '^[0-9a-f]{128}$' || [ "$expected_name" != "$NAME" ]; then
    rm -rf "$TMP"; say "The release's checksum file doesn't match $NAME, so it wasn't installed."; exit 1
fi
if [ "$actual" != "$expected" ]; then
    rm -rf "$TMP"; say "$NAME failed its SHA-512 check, so it wasn't installed."; exit 1
fi
chmod 0755 "$TMP/image" && mv -f "$TMP/image" "$TARGET" || { rm -rf "$TMP"; say "Couldn't put the AppImage in place."; exit 1; }
rm -rf "$TMP"
echo "$NAME" > "$DEST/version"
say "Installed $NAME (SHA-512 checked)."
# Nexus Launcher only updates itself when its file isn't writable by others
# (a /userdata on exFAT or NTFS ignores that, and in-app updates won't work)
mode="$(stat -c %a "$TARGET" 2>/dev/null)"
case "$mode" in
    *[2367]?|*?[2367]) say "Note: this drive doesn't keep file permissions (mode $mode), so Nexus Launcher can't update itself. Run Fetch-Nexus.sh again to update it." ;;
esac
exit 0
