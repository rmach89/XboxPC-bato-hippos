#!/bin/bash
# Xbox PC for Batocera and HippOS: the installer, run by install.sh after it
# copies the package into /userdata/system/add-ons/xboxpc.
# Adds the "xboxpc" system (under Microsoft in the carousel), Nexus
# Launcher's entry and your installed games in its list, the carousel art,
# F1 shortcuts (Batocera), optional Launch Single Game, and downloads Nexus
# Launcher itself. Built the same way as Xbox Cloud Gaming for Batocera.
LOGDIR=/userdata/system/logs
LOG=$LOGDIR/xboxpc-install.log
mkdir -p "$LOGDIR"
exec > "$LOG" 2>&1

FILES=/userdata/system/add-ons/xboxpc
ES=/userdata/system/configs/emulationstation
ROMS=/userdata/roms/xboxpc
LIST=/userdata/system/launchsingle.systems
LS_DIR="$ES/scripts"
LS_ARM="$LS_DIR/system-selected/launchsingle-arm.sh"
LS_SCRIPT="$LS_DIR/game-selected/launchsingle-launch.sh"
THEMES=/usr/share/emulationstation/themes
APPS=/userdata/system/.local/share/applications
SYSAPPS=/usr/share/applications
DESK_APPS=/userdata/.local/share/applications
LAUNCHER_ENTRY="Nexus Launcher.xboxpc"
OS=batocera
[ -f "${XBOXPC_HIPPOS_VERSION:-/usr/share/hippos/version}" ] && OS=hippos

echo "$(date): installing Xbox PC $(cat "$FILES/VERSION" 2>/dev/null)"
if [ "$OS" = hippos ]; then
    echo "System: HippOS $(head -n1 "${XBOXPC_HIPPOS_VERSION:-/usr/share/hippos/version}" 2>/dev/null)"
else
    echo "System: Batocera $(head -n1 /usr/share/batocera/batocera.version 2>/dev/null)"
fi

missing=""
for f in VERSION config.json es_systems_xboxpc.cfg gamelist.xml xboxpc.png xboxpc-stacked.png xboxpc-icon.png \
         xboxpc-uninstall-icon.png Fetch-Nexus.sh Fetch-Mesa.sh Launch-XboxPC.sh xboxpc-helper.py Sync-GameList.py gamebox3d.py \
         Return-To-Carousel.py xboxpc-service.sh xboxpc-theme-art.sh uninstall.sh Uninstall-From-Menu.sh \
         launchsingle/launchsingle-arm.sh launchsingle/launchsingle-launch.sh xboxpc-keyring.py standins/busctl \
         dbus-session.conf libs/python/jeepney/__init__.py Setup-Runtime.py xboxpc-labwc.py; do
    [ -s "$FILES/$f" ] || missing="$missing $f"
done
if [ -n "$missing" ]; then
    echo "Install failed: missing from $FILES:$missing"
    exit 1
fi
mkdir -p "$ES" "$ROMS/images" "$FILES/custom" || { echo "Install failed: could not create folders."; exit 1; }

# Before 0.4.0 Xbox PC had "bin" and "lib" folders. BUA links every add-on's
# bin/ and lib/ files into /usr/bin and /usr/lib, which would have made the
# busctl stand-in system-wide: remove those folders and any links BUA made.
for old in "$FILES/bin/busctl:/usr/bin/busctl" "$FILES/lib/cups-stub.c:/usr/lib/cups-stub.c"; do
    src="${old%%:*}"; link="${old#*:}"
    [ -L "$link" ] && [ "$(readlink "$link")" = "$src" ] && rm -f "$link" && echo "Removed BUA's link $link to Xbox PC's old $src."
done
rm -rf "$FILES/bin" "$FILES/lib"

# settings from older versions: 3D game boxes are on by default from
# config_version 2 (there's no settings screen to turn them on), and new
# settings get their defaults. Your other choices are kept.
python3 -I - "$FILES/config.json" <<'CONFIG_EOF' || echo "Note: couldn't update config.json; using it as it is."
import json, sys
p = sys.argv[1]
c = json.load(open(p, encoding="utf-8"))
changed = False
if c.get("config_version", 1) < 2:
    c["game_list_3d"] = True
    c.setdefault("close_after_game", True)
    c["config_version"] = 2
    changed = True
if c.get("config_version", 1) < 3:
    # Hotkey + Start exits at once, like Batocera's emulators; Esc keeps its hold
    if c.get("exit_hold_seconds", 2) == 2:
        c["exit_hold_seconds"] = 0.5
    c.setdefault("esc_hold_seconds", 2)
    c["config_version"] = 3
    changed = True
if c.get("config_version", 1) < 4:
    # games crashed in vkEndCommandBuffer on AMD (RADV) with vkd3d-proton's
    # new descriptor heap path: games use the long-tested one instead
    ge = c.get("game_env") if isinstance(c.get("game_env"), dict) else {}
    ge.setdefault("VKD3D_DISABLE_EXTENSIONS", "VK_EXT_descriptor_heap")
    c["game_env"] = ge
    c["config_version"] = 4
    changed = True
if c.get("config_version", 1) < 5:
    # the crash tests (descriptor heap/buffer off, Proton's Wayland driver)
    # didn't help: taken back out; games get Xbox PC's AMD driver instead
    ge = c.get("game_env") if isinstance(c.get("game_env"), dict) else {}
    if ge.get("VKD3D_DISABLE_EXTENSIONS") in ("VK_EXT_descriptor_heap", "VK_EXT_descriptor_heap,VK_EXT_descriptor_buffer"):
        del ge["VKD3D_DISABLE_EXTENSIONS"]
    if ge.get("PROTON_ENABLE_WAYLAND") == "1":
        del ge["PROTON_ENABLE_WAYLAND"]
    c["game_env"] = ge
    c.setdefault("game_mesa", "auto")
    # Retro Classics: crashes with Batocera 44's AMD driver
    c.setdefault("mesa_games", ["15539133ef4e1d0d"])
    c["config_version"] = 5
    changed = True
if changed:
    with open(p, "w", encoding="utf-8") as f:
        f.write(json.dumps(c, indent=2) + "\n")
    print(f"Updated config.json to settings version {c['config_version']} (your other choices are kept).")
CONFIG_EOF

# Windows line endings from copying on a PC, then permissions
chmod +x "$FILES"/libs/*/libcups.so.2 2>/dev/null
for f in xboxpc-labwc.py Setup-Runtime.py xboxpc-keyring.py standins/busctl dbus-session.conf es_systems_xboxpc.cfg gamelist.xml config.json Fetch-Nexus.sh Fetch-Mesa.sh Launch-XboxPC.sh xboxpc-helper.py Sync-GameList.py \
         gamebox3d.py Return-To-Carousel.py xboxpc-service.sh xboxpc-theme-art.sh uninstall.sh Uninstall-From-Menu.sh \
         launchsingle/launchsingle-arm.sh launchsingle/launchsingle-launch.sh; do
    tr -d '\r' < "$FILES/$f" > "$FILES/$f.tmp" && mv "$FILES/$f.tmp" "$FILES/$f"
done
chmod +x "$FILES"/*.sh "$FILES"/*.py "$FILES/standins/busctl"

# --- Launch Single Game (optional; install.sh asks: XBOXPC_SINGLE_LAUNCH=yes/no) ---
SINGLE="${XBOXPC_SINGLE_LAUNCH:-no}"
LS_WAS_INSTALLED=0
[ -f "$LS_SCRIPT" ] && [ -f "$LS_ARM" ] && LS_WAS_INSTALLED=1
if [ "$SINGLE" = yes ]; then
    mkdir -p "$LS_DIR/system-selected" "$LS_DIR/game-selected"
    # the same scripts Xbox Cloud Gaming installs: updating them is harmless
    cp -f "$FILES/launchsingle/launchsingle-arm.sh" "$LS_ARM"
    cp -f "$FILES/launchsingle/launchsingle-launch.sh" "$LS_SCRIPT"
    chmod +x "$LS_ARM" "$LS_SCRIPT"
    if [ -f "$LIST" ]; then
        if ! tr -d '\r' < "$LIST" | grep -qx '[[:space:]]*xboxpc[[:space:]]*'; then
            [ -n "$(tail -c 1 "$LIST")" ] && echo >> "$LIST"
            echo xboxpc >> "$LIST"
            touch "$FILES/added-to-list"
            echo "Added xboxpc to $LIST."
        fi
    elif [ "$LS_WAS_INSTALLED" = 0 ]; then
        printf '%s\n' "# Launch Single Game: systems that open their only game straight away." \
            "# One system short name per line. Delete this file to allow every system." xboxpc > "$LIST"
        touch "$FILES/added-to-list"
        echo "Created $LIST with xboxpc."
    fi
    echo "Launch Single Game: on for Xbox PC (only while its list holds just Nexus Launcher)."
else
    if [ -f "$FILES/added-to-list" ] && [ -f "$LIST" ]; then
        tr -d '\r' < "$LIST" | grep -vx '[[:space:]]*xboxpc[[:space:]]*' > "$LIST.tmp" && mv "$LIST.tmp" "$LIST"
        rm -f "$FILES/added-to-list"
        echo "Took xboxpc out of $LIST."
    fi
    echo "Launch Single Game: off for Xbox PC."
fi

# --- the system and Nexus Launcher's entry ---
cp -f "$FILES/es_systems_xboxpc.cfg" "$ES/es_systems_xboxpc.cfg"
echo launcher > "$ROMS/$LAUNCHER_ENTRY"
if [ ! -f "$ROMS/gamelist.xml" ]; then
    cp "$FILES/gamelist.xml" "$ROMS/gamelist.xml"
else
    python3 - "$ROMS/gamelist.xml" "$FILES/gamelist.xml" <<'GAMELIST_EOF' || cp -f "$FILES/gamelist.xml" "$ROMS/gamelist.xml"
import re, sys
mine, ours = sys.argv[1], sys.argv[2]
text = open(mine, encoding="utf-8", errors="replace").read()
entries = "".join(re.findall(r"[ \t]*<game>.*?</game>\s*", open(ours, encoding="utf-8").read(), re.S))
if "</gameList>" not in text:
    raise SystemExit(1)
text = re.sub(r"[ \t]*<game>(?:(?!</game>).)*?<path>\./Nexus Launcher\.xboxpc</path>.*?</game>\s*", "", text, flags=re.S)
text = text.replace("</gameList>", entries + "</gameList>", 1)
open(mine, "w", encoding="utf-8").write(text)
GAMELIST_EOF
fi
cp -f "$FILES/xboxpc-icon.png" "$ROMS/images/nexus-launcher.png"

# --- carousel art in themes (logo; background only if you put one in custom/) ---
BG="$FILES/custom/xboxpc-background.jpg"
# a background dropped in the top of the share folder is picked up too
for drop in /userdata/xboxpc-background.jpg /userdata/xboxpc-background.png; do
    if [ -f "$drop" ]; then
        python3 -I -c 'import sys
from PIL import Image
Image.open(sys.argv[1]).convert("RGB").resize((1920, 1080)).save(sys.argv[2], quality=92)' "$drop" "$BG" 2>/dev/null \
            || cp -f "$drop" "$BG"
        echo "Picked up your carousel background from $drop."
        break
    fi
done
if [ -f "$BG" ]; then echo "Using your own carousel background: $BG"
else BG="$FILES/xboxpc-background.jpg"; echo "Using Xbox PC's carousel background."; fi
[ "$OS" = batocera ] && bash "$FILES/xboxpc-service.sh" stop >/dev/null 2>&1   # never touches HippOS's system area
[ -f "$FILES/theme-installed.txt" ] || : > "$FILES/theme-installed.txt"
theme_put() {   # theme_put <source> <destination>: backs up a theme's own file once
    local src="$1" dest="$2"
    [ -f "$src" ] || return 0
    if [ -e "$dest" ] && [ ! -e "$FILES/theme-backups$dest" ] && ! grep -qxF "$dest" "$FILES/theme-installed.txt"; then
        mkdir -p "$(dirname "$FILES/theme-backups$dest")"
        cp -a "$dest" "$FILES/theme-backups$dest"
    fi
    # the system area (/usr) gets a link to the file in /userdata, put back at
    # every boot by the xboxpc service; themes in /userdata get a copy
    case "$dest" in
        /usr/*) put() { ln -sfn "$src" "$dest"; } ;;
        *)      put() { rm -f "$dest"; cp -f "$src" "$dest"; } ;;
    esac
    if put 2>/dev/null; then
        grep -qxF "$dest" "$FILES/theme-installed.txt" || echo "$dest" >> "$FILES/theme-installed.txt"
    else
        echo "Could not copy to $dest"
    fi
}
count=0
THEME_DIRS=("$THEMES"/* /userdata/themes/*)
[ "$OS" = hippos ] && THEME_DIRS=(/userdata/themes/*)
for theme in "${THEME_DIRS[@]}"; do
    [ -d "$theme" ] || continue
    touched=0
    if [ -d "$theme/art" ]; then
        mkdir -p "$theme/art/logos" 2>/dev/null || continue
        for dir in "$theme/art/logos" "$theme/art/logos/br" "$theme/art/logos/jp" "$theme/art/logos/us"; do
            [ -d "$dir" ] || continue
            theme_put "$FILES/xboxpc.png" "$dir/xboxpc.png"
            theme_put "$FILES/xboxpc.png" "$dir/xboxpc-w.png"
        done
        for dir in "$theme/art/background" "$theme/art/background/br" "$theme/art/background/jp" "$theme/art/background/us"; do
            [ -d "$dir" ] || continue
            theme_put "$BG" "$dir/xboxpc.jpg"
        done
        touched=1
    fi
    while IFS= read -r ref; do
        dir="$(dirname "$ref")"
        case "$dir" in "$theme/art/logos"|"$theme/art/logos/"*) continue ;; esac
        theme_put "$FILES/xboxpc.png" "$dir/xboxpc.png"
        touched=1
    done < <(find "$theme" -maxdepth 6 -type f -iname 'snes.png' 2>/dev/null | grep -i 'logo')
    [ "$touched" = 1 ] && count=$((count+1))
done
echo "Put the Xbox PC logo (and background, where the theme has them) into $count theme(s)."
if [ "$OS" = hippos ]; then
    # HippOS's built-in themes are in its system area, which belongs to HippOS
    # and is replaced by its updates: nothing is put there. Themes in
    # /userdata/themes got the art above; ones added later get it when
    # EmulationStation starts.
    echo "HippOS: nothing is changed in HippOS's system area; its built-in themes show the system's name or their own art."
    mkdir -p "$ES/scripts/start" && cp -f "$FILES/xboxpc-theme-art.sh" "$ES/scripts/start/xboxpc-theme-art.sh" \
        && chmod +x "$ES/scripts/start/xboxpc-theme-art.sh"
else
    rm -f "$ES/scripts/start/xboxpc-theme-art.sh"
fi

# --- Nexus Launcher itself ---
# a sign-in from the test script (Nexus Launcher's default folder) is
# carried over to Xbox PC's own profile, once
PROFILE="$FILES/profile"
# (HOME is /userdata/system on Batocera and /userdata on HippOS)
for OLD in /userdata/system/.config/xodus-nexus /userdata/.config/xodus-nexus; do
    if [ ! -d "$PROFILE" ] && [ -f "$OLD/launcher-state.json" ]; then
        cp -a "$OLD" "$PROFILE" && echo "Carried over Nexus Launcher's library and settings from $OLD."
    fi
done
mkdir -p "$PROFILE" && chmod 700 "$PROFILE"
bash "$FILES/Fetch-Nexus.sh" || echo "Note: Nexus Launcher isn't downloaded yet; it will be the first time you open Xbox PC."
bash "$FILES/Fetch-Mesa.sh" || echo "Note: the AMD game driver isn't downloaded yet; it will be the first time you open Xbox PC."
# test-script leftovers in Ports
rm -f "/userdata/roms/ports/Nexus Launcher.sh"

# --- F1 shortcuts ---
mkdir -p "$APPS"
cat > "$APPS/xboxpc.desktop" <<DESKTOP_EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Xbox PC
Comment=Nexus Launcher: your Microsoft Store and PC Game Pass games
Exec=/bin/bash $FILES/Launch-XboxPC.sh
Icon=$FILES/xboxpc-icon.png
Terminal=false
Categories=Game;batocera.linux;
DESKTOP_EOF
# Installed through BUA (XBOXPC_BUA=1, remembered for later updates): BUA
# handles uninstalling, so there's no uninstaller shortcut of our own
[ "${XBOXPC_BUA:-}" = 1 ] && touch "$FILES/installed-by-bua"
if [ -f "$FILES/installed-by-bua" ]; then
    rm -f "$APPS/xboxpc-uninstall.desktop" "$DESK_APPS/xboxpc-uninstall.desktop"
    [ -L "$SYSAPPS/xboxpc-uninstall.desktop" ] && rm -f "$SYSAPPS/xboxpc-uninstall.desktop"
    echo "Installed through BUA: no Xbox PC Uninstaller shortcut (uninstall from BUA)."
else
cat > "$APPS/xboxpc-uninstall.desktop" <<DESKTOP_EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Xbox PC Uninstaller
Comment=Remove Xbox PC (asks first)
Exec=/bin/bash $FILES/Uninstall-From-Menu.sh
Icon=$FILES/xboxpc-uninstall-icon.png
Terminal=false
Categories=Utility;batocera.linux;
DESKTOP_EOF
fi
chmod 755 "$APPS"/xboxpc*.desktop
if [ "$OS" = hippos ]; then
    mkdir -p "$DESK_APPS"
    for f in xboxpc.desktop xboxpc-uninstall.desktop; do
        [ -f "$APPS/$f" ] || continue
        sed 's/;batocera\.linux;/;/' "$APPS/$f" > "$DESK_APPS/$f" && chmod 755 "$DESK_APPS/$f"
    done
    echo "Added \"Xbox PC\" and \"Xbox PC Uninstaller\" to the desktop's applications menu."
elif mkdir -p "$SYSAPPS" 2>/dev/null && ln -sfn "$APPS/xboxpc.desktop" "$SYSAPPS/xboxpc.desktop" 2>/dev/null \
     && { [ ! -f "$APPS/xboxpc-uninstall.desktop" ] || ln -sfn "$APPS/xboxpc-uninstall.desktop" "$SYSAPPS/xboxpc-uninstall.desktop" 2>/dev/null; }; then
    echo "Added \"Xbox PC\" and \"Xbox PC Uninstaller\" to F1 > Applications (linked from $APPS)."
fi
rm -rf /userdata/system/.cache/menus

# --- Batocera: put the shortcuts and theme art back after each reboot ---
SVC_DIR=/userdata/system/services
CUSTOM=/userdata/system/custom.sh
MODE=none
if [ "$OS" = batocera ]; then
    MODE=custom
    if command -v batocera-services >/dev/null 2>&1 && mkdir -p "$SVC_DIR" \
       && cp -f "$FILES/xboxpc-service.sh" "$SVC_DIR/xboxpc" && chmod +x "$SVC_DIR/xboxpc"; then
        MODE=service
        batocera-services enable xboxpc >/dev/null 2>&1 || echo "Note: turn on the xboxpc service in System settings > Services."
        batocera-services start xboxpc >/dev/null 2>&1 || bash "$SVC_DIR/xboxpc" start
        echo "Keeping the shortcuts and carousel art with the xboxpc service."
    else
        LINE='[ "$1" = "stop" ] || bash /userdata/system/add-ons/xboxpc/xboxpc-service.sh start >/dev/null 2>&1 &  # xboxpc-boot-restore'
        if [ -f "$CUSTOM" ]; then
            grep -q '# xboxpc-boot-restore' "$CUSTOM" || printf '%s\n' "$LINE" >> "$CUSTOM"
        else
            printf '#!/bin/bash\n%s\n' "$LINE" > "$CUSTOM"
            touch "$FILES/created-custom-sh"
        fi
        chmod +x "$CUSTOM" 2>/dev/null
        bash "$FILES/xboxpc-service.sh" start
        echo "Keeping the shortcuts and carousel art with a line in $CUSTOM."
    fi
fi
echo "$MODE" > "$FILES/persist-mode"

# --- your installed games (if Nexus Launcher already has some) ---
XBOXPC_HOME="$FILES" python3 "$FILES/Sync-GameList.py" sync >/dev/null 2>&1 || true

# --- HippOS: the files belong to the user who runs EmulationStation ---
if [ "$OS" = hippos ] && [ "$(id -u)" = 0 ]; then
    OWNER="${XBOXPC_OWNER:-$(stat -c '%u:%g' /userdata/system 2>/dev/null)}"
    if [ -z "$OWNER" ] || [ "$OWNER" = "0:0" ]; then
        OWNER="$(id -u hippos 2>/dev/null):$(id -g hippos 2>/dev/null)"
    fi
    if [ "$OWNER" != ":" ] && [ "$OWNER" != "0:0" ]; then
        for p in "$FILES" "$ROMS" "$ES/es_systems_xboxpc.cfg" "$LS_SCRIPT" "$LS_ARM" "$LIST" "$LOGDIR"/xboxpc*.log \
                 "$ES/scripts/start/xboxpc-theme-art.sh" "$APPS"/xboxpc*.desktop "$DESK_APPS"/xboxpc*.desktop \
                 /userdata/themes/*/art/logos/xboxpc* /userdata/themes/*/art/background/xboxpc*; do
            [ -e "$p" ] && chown -R "$OWNER" "$p" 2>/dev/null
        done
        # folders made along the way for them, if they came out as root's
        for d in /userdata/system/add-ons "$LOGDIR" "$ES" "$ES/scripts" "$ES/scripts/start" "$LS_DIR/game-selected" \
                 "$LS_DIR/system-selected" /userdata/system/.local /userdata/system/.local/share "$APPS" \
                 /userdata/.local /userdata/.local/share "$DESK_APPS"; do
            [ -d "$d" ] && [ "$(stat -c %u "$d" 2>/dev/null)" = 0 ] && chown "$OWNER" "$d" 2>/dev/null
        done
        echo "HippOS: Xbox PC's files belong to the HippOS user ($OWNER), who runs EmulationStation."
    else
        echo "HippOS: couldn't tell which user runs EmulationStation; the files stay root's."
    fi
fi

echo "Installed. Restart EmulationStation to see Xbox PC in the carousel."
( sleep 2; curl -s http://127.0.0.1:1234/reloadgames ) >/dev/null 2>&1 &
exit 0
