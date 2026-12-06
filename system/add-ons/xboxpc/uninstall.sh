#!/bin/bash
# Removes Xbox PC. Asks first (in a terminal); --yes skips the question.
#   bash /userdata/system/add-ons/xboxpc/uninstall.sh
# Your Nexus Launcher sign-in and library (profile/), your settings
# (config.json) and your installed games are kept, so reinstalling picks
# up where you left off. --all also deletes the add-on folder
# (Nexus Launcher, profile and settings). Games are never deleted: they're
# in /userdata/system/Games (remove them from Nexus Launcher first if you
# want the space back).
FILES=/userdata/system/add-ons/xboxpc
ES=/userdata/system/configs/emulationstation
ROMS=/userdata/roms/xboxpc
LIST=/userdata/system/launchsingle.systems
LOGDIR=/userdata/system/logs
ALL=0; YES=0
for a in "$@"; do
    case "$a" in --all) ALL=1 ;; --yes|-y) YES=1 ;; esac
done

if [ "$YES" = 0 ] && [ -t 0 ]; then
    echo "You are about to remove Xbox PC from EmulationStation."
    echo "Your games and Nexus Launcher sign-in are kept unless you add --all."
    read -r -p "Are you sure? [y/N] " a
    case "$a" in y|Y|yes|YES) ;; *) echo "Nothing was removed."; [ "$1" = "--from-menu" ] && sleep 2; exit 0 ;; esac
fi
mkdir -p "$LOGDIR"
echo "$(date): removing Xbox PC" >> "$LOGDIR/xboxpc-install.log"

# our links in the system area, then the start script and service
[ -f "$FILES/xboxpc-service.sh" ] && bash "$FILES/xboxpc-service.sh" stop >/dev/null 2>&1
rm -f "$ES/scripts/start/xboxpc-theme-art.sh"
SVC=/userdata/system/services/xboxpc
if [ -f "$SVC" ]; then
    command -v batocera-services >/dev/null 2>&1 && { batocera-services stop xboxpc >/dev/null 2>&1; batocera-services disable xboxpc >/dev/null 2>&1; }
    rm -f "$SVC"
fi
CUSTOM=/userdata/system/custom.sh
if [ -f "$CUSTOM" ] && grep -q '# xboxpc-boot-restore' "$CUSTOM"; then
    grep -v '# xboxpc-boot-restore' "$CUSTOM" > "$CUSTOM.tmp" && cat "$CUSTOM.tmp" > "$CUSTOM" && rm -f "$CUSTOM.tmp"
    if [ -f "$FILES/created-custom-sh" ] && ! grep -vqE '^[[:space:]]*(#.*)?$' "$CUSTOM"; then rm -f "$CUSTOM"; fi
fi
rm -f "$FILES/created-custom-sh" "$FILES/persist-mode"

# the games in the list, then the system itself
[ -f "$FILES/Sync-GameList.py" ] && XBOXPC_HOME="$FILES" python3 "$FILES/Sync-GameList.py" off >/dev/null 2>&1
rm -f "$ES/es_systems_xboxpc.cfg" "$ROMS/Nexus Launcher.xboxpc" "$ROMS/gamelist.xml" "$ROMS/images/nexus-launcher.png"
rm -f "$FILES/gamelist-state.json"
rmdir "$ROMS/images" "$ROMS" 2>/dev/null

# Launch Single Game: only our line in its list (the scripts may serve other systems)
if [ -f "$FILES/added-to-list" ] && [ -f "$LIST" ]; then
    tr -d '\r' < "$LIST" | grep -vx '[[:space:]]*xboxpc[[:space:]]*' > "$LIST.tmp" && mv "$LIST.tmp" "$LIST"
fi
rm -f "$FILES/added-to-list"

# theme files: put back what themes had, remove what we added
if [ -f "$FILES/theme-installed.txt" ]; then
    while IFS= read -r dest; do
        [ -n "$dest" ] || continue
        if [ -f "$FILES/theme-backups$dest" ]; then cp -a "$FILES/theme-backups$dest" "$dest"; else rm -f "$dest"; fi
    done < "$FILES/theme-installed.txt"
fi
rm -rf "$FILES/theme-installed.txt" "$FILES/theme-backups"

# Nexus Launcher's labwc window rule (Batocera's Wayland desktop)
[ -f "$FILES/xboxpc-labwc.py" ] && python3 "$FILES/xboxpc-labwc.py" remove >/dev/null 2>&1

# F1 shortcuts
rm -f /userdata/system/.local/share/applications/xboxpc.desktop /userdata/system/.local/share/applications/xboxpc-uninstall.desktop \
      /usr/share/applications/xboxpc.desktop /usr/share/applications/xboxpc-uninstall.desktop \
      /userdata/.local/share/applications/xboxpc.desktop /userdata/.local/share/applications/xboxpc-uninstall.desktop
rm -rf /userdata/system/.cache/menus

if [ "$ALL" = 1 ]; then
    rm -rf "$FILES"
    echo "Removed Xbox PC, Nexus Launcher, its sign-in and settings. Your installed games are still in /userdata/system/Games."
else
    echo "Removed Xbox PC. Nexus Launcher, your sign-in and settings are still in $FILES (reinstalling uses them)."
fi
( sleep 2; curl -s http://127.0.0.1:1234/reloadgames ) >/dev/null 2>&1 &
[ "$1" = "--from-menu" ] && { echo "Restart EmulationStation to finish."; sleep 4; }
exit 0
