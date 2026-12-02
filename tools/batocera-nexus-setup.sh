#!/bin/bash
# Nexus Launcher setup for Batocera (unofficial, best effort)
# Run over SSH as root:  bash /userdata/batocera-nexus-setup.sh
set -e

APP_DIR=/userdata/system/apps
PORT_SH="/userdata/roms/ports/Nexus Launcher.sh"
REPO=domsvoboda/nexus-launcher

echo "== Checking system =="
[ "$(uname -m)" = "x86_64" ] || { echo "Needs an x86_64 PC. This is $(uname -m)."; exit 1; }

GLIBC=$(ldd --version 2>&1 | head -1 | grep -oE '[0-9]+\.[0-9]+$')
echo "glibc: $GLIBC (needs 2.38+)"
if [ "$(printf '%s\n2.38\n' "$GLIBC" | sort -V | head -1)" != "2.38" ]; then
  echo "glibc is too old for Nexus Launcher. Update Batocera and try again."; exit 1
fi

if command -v vulkaninfo >/dev/null && vulkaninfo --summary >/dev/null 2>&1; then
  echo "Vulkan: OK"
else
  echo "WARNING: Vulkan not detected. Games need a Vulkan-capable GPU/driver."
fi

echo "== Downloading latest Nexus Launcher AppImage =="
mkdir -p "$APP_DIR"
URL=$(curl -fsSL "https://api.github.com/repos/$REPO/releases/latest" \
  | grep -oE "https://github.com/$REPO/releases/download/[^\"]+-x86_64\.AppImage" | head -1)
[ -n "$URL" ] || { echo "Could not find the AppImage in the latest release."; exit 1; }
echo "$URL"
curl -fL --progress-bar -o "$APP_DIR/NexusLauncher.AppImage" "$URL"
chmod +x "$APP_DIR/NexusLauncher.AppImage"

echo "== Creating Ports entry =="
mkdir -p /userdata/roms/ports
cat > "$PORT_SH" <<'EOF'
#!/bin/bash
export APPIMAGE_EXTRACT_AND_RUN=1
export HOME=/userdata/system
LOG=/userdata/system/logs/nexus-launcher.log
mkdir -p /userdata/system/logs
/userdata/system/apps/NexusLauncher.AppImage --no-sandbox >"$LOG" 2>&1
EOF
chmod +x "$PORT_SH"

echo
echo "Done. In EmulationStation: Main Menu > Game Settings > Update Gamelists,"
echo "then start 'Nexus Launcher' from Ports."
echo "If it closes or sign-in fails, send me: /userdata/system/logs/nexus-launcher.log"
