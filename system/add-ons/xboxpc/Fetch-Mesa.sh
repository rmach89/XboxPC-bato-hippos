#!/bin/bash
# Downloads Xbox PC's own AMD Vulkan driver (RADV from Mesa 25.0.7, the
# Ubuntu 25.04 build) for games on Batocera, checks it against its SHA-256,
# and unpacks it to mesa/xboxpc-mesa. Only on x86_64 Batocera with an AMD
# graphics chip, and not when config.json says "game_mesa": "system".
# (Used for the games in "mesa_games", or all with "game_mesa": "always".)
# Batocera 44's own driver (Mesa 26.2) crashed games on their first frame
# on RX 9000 cards; HippOS's Mesa 25.0.7 runs them.
#   Fetch-Mesa.sh   download it if it's needed and not there yet
FILES="${XBOXPC_HOME:-/userdata/system/add-ons/xboxpc}"
DEST="$FILES/mesa"
PACK_VERSION="25.0.7-0ubuntu0.25.04.2"
NAME="xboxpc-mesa-25.0.7-x86_64.tar.xz"
SHA256="cb4e43e87ee5c7f7d9d02c6d6b3969c54f34a1f5a42e945b34729ea1dbec44e6"
URL="${XBOXPC_MESA_URL:-https://github.com/rmach89/XboxPC-bato-hippos/releases/download/mesa-25.0.7/$NAME}"

say() { echo "[Xbox PC] $*"; }

[ -f "${XBOXPC_HIPPOS_VERSION:-/usr/share/hippos/version}" ] && exit 0
case "$(uname -m)" in x86_64|amd64) ;; *) exit 0 ;; esac
grep -q '"game_mesa": *"system"' "$FILES/config.json" 2>/dev/null && exit 0
grep -qx 0x1002 /sys/class/drm/card[0-9]*/device/vendor 2>/dev/null || exit 0
if [ "$(cat "$DEST/xboxpc-mesa/VERSION" 2>/dev/null)" = "$PACK_VERSION" ] && [ -f "$DEST/xboxpc-mesa/radeon_icd.x86_64.json" ]; then
    exit 0
fi

command -v curl >/dev/null 2>&1 || { say "curl is needed to download the AMD game driver."; exit 1; }
mkdir -p "$DEST" || { say "Couldn't create $DEST."; exit 1; }
TMP="$DEST/.download"
rm -rf "$TMP"; mkdir -p "$TMP"
say "Downloading the AMD game driver (Mesa 25.0.7, about 32 MB)..."
if ! curl -fL -m 900 --progress-bar -o "$TMP/$NAME" "$URL"; then
    rm -rf "$TMP"; say "Couldn't download the AMD game driver; games use Batocera's own. It's tried again next time."; exit 1
fi
if [ "$(sha256sum "$TMP/$NAME" | cut -d' ' -f1)" != "$SHA256" ]; then
    rm -rf "$TMP"; say "The AMD game driver download didn't match its checksum; not using it."; exit 1
fi
python3 -I - "$TMP/$NAME" "$TMP/x" <<'PY_EOF' || { rm -rf "$TMP"; say "Couldn't unpack the AMD game driver."; exit 1; }
import sys, tarfile
with tarfile.open(sys.argv[1]) as t:
    for m in t.getmembers():
        if m.name.startswith("/") or ".." in m.name.split("/"):
            sys.exit("unsafe path in archive: " + m.name)
    try:
        t.extractall(sys.argv[2], filter="data")
    except TypeError:
        t.extractall(sys.argv[2])
PY_EOF
[ -f "$TMP/x/xboxpc-mesa/radeon_icd.x86_64.json" ] || { rm -rf "$TMP"; say "The AMD game driver download looks wrong."; exit 1; }
rm -rf "$DEST/xboxpc-mesa" && mv "$TMP/x/xboxpc-mesa" "$DEST/xboxpc-mesa"
rm -rf "$TMP"
say "AMD game driver ready (Mesa $PACK_VERSION)."
