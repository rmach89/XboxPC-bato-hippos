#!/bin/bash
# Starts Nexus Launcher for Xbox PC.
#   from the carousel (the xboxpc system):  Launch-XboxPC.sh --from-es <entry>
#     an entry holding "launcher" opens Nexus Launcher;
#     one holding "game <16-hex id>" starts that game straight away
#   from F1 > Applications:                 Launch-XboxPC.sh
#   one game directly:                      Launch-XboxPC.sh --game <id>
FILES="${XBOXPC_HOME:-/userdata/system/add-ons/xboxpc}"
APP="$FILES/nexus/Nexus-Launcher.AppImage"
PROFILE="$FILES/profile"
LOGDIR=/userdata/system/logs
mkdir -p "$LOGDIR"
# the launch before this one stays as xboxpc.log.1 (to compare F1 and ES)
[ -f "$LOGDIR/xboxpc.log" ] && mv -f "$LOGDIR/xboxpc.log" "$LOGDIR/xboxpc.log.1"
: > "$LOGDIR/xboxpc.log"
exec >> "$LOGDIR/xboxpc.log" 2>&1
FROM="F1 / desktop"; [ -n "$1" ] && FROM="EmulationStation ($*)"
echo "$(date): launching Xbox PC $(cat "$FILES/VERSION" 2>/dev/null) from $FROM"
echo "Started with: DISPLAY=${DISPLAY:-} WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-} XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-} PULSE_SERVER=${PULSE_SERVER:-} user=$(id -un)"
OS=batocera
[ -f "${XBOXPC_HIPPOS_VERSION:-/usr/share/hippos/version}" ] && OS=hippos

# Games run from EmulationStation but crashed in Vulkan when Nexus Launcher
# was opened from F1: the only difference is the environment each one
# passes on. EmulationStation's is saved at every launch from it; a launch
# from F1 then takes the screen and graphics settings from it, so games see
# the same as from EmulationStation (config.json "match_es_environment": false
# turns this off). Batocera only: HippOS's desktop menu is a session of its own.
ENV_ES="$FILES/env-from-es.json"
if [ "$OS" = batocera ]; then
    if [ "$1" = "--from-es" ]; then
        (umask 077; python3 -I -c 'import json, os, sys; json.dump(dict(os.environ), open(sys.argv[1], "w"))' "$ENV_ES") \
            && echo "Saved EmulationStation's environment for launches from F1"
    elif [ -f "$ENV_ES" ] && ! grep -q '"match_es_environment": *false' "$FILES/config.json" 2>/dev/null; then
        eval "$(python3 -I - "$ENV_ES" <<'ENV_EOF'
import json, os, re, shlex, sys
# the screen, the graphics driver (Vulkan/OpenGL/Mesa/NVIDIA), Wine/Proton
# and the libraries they load; nothing else is touched
KEEP = re.compile(r"^(DISPLAY|WAYLAND_DISPLAY|XAUTHORITY|XDG_RUNTIME_DIR|XDG_SESSION_TYPE"
                  r"|LD_LIBRARY_PATH|LD_PRELOAD|DRI_PRIME|GDK_BACKEND|QT_QPA_PLATFORM"
                  r"|(VK|MESA|DXVK|VKD3D|PROTON|WINE|__GL|__NV|__VK|LIBGL|GBM|EGL|SDL|RADV|ANV|AMD|NV|ENABLE|DISABLE)_\w*)$")
try:
    es = json.load(open(sys.argv[1]))
except Exception as e:
    print("echo " + shlex.quote(f"Couldn't read EmulationStation's saved environment ({e}); keeping F1's"))
    sys.exit(0)
changes = []
for k in sorted(set(es) | set(os.environ)):
    if not KEEP.match(k):
        continue
    a, b = os.environ.get(k), es.get(k)
    if a == b:
        continue
    if b is None:
        print(f"unset {k}")
        changes.append(f"  {k}: removed (was {a})")
    else:
        print(f"export {k}={shlex.quote(b)}")
        changes.append(f"  {k}: {a if a is not None else '(unset)'} -> {b}")
if changes:
    print("echo " + shlex.quote("Started from F1: using EmulationStation's screen and graphics settings:\n" + "\n".join(changes)))
else:
    print("echo " + shlex.quote("Started from F1: screen and graphics settings already match EmulationStation's"))
ENV_EOF
)"
    else
        echo "Started from F1 before any launch from EmulationStation: no saved environment to match yet"
    fi
fi

# which entry: Nexus Launcher itself, or one game
GAME_ID=""
if [ "$1" = "--from-es" ] && [ -f "$2" ]; then
    entry="$(head -c 64 "$2" | tr -d '\r' | head -n1)"
    case "$entry" in
        game\ *) GAME_ID="${entry#game }" ;;
    esac
elif [ "$1" = "--game" ]; then
    GAME_ID="$2"
fi
if [ -n "$GAME_ID" ] && ! printf '%s' "$GAME_ID" | grep -qE '^[a-f0-9]{16}$'; then
    echo "not a Nexus game ID: $GAME_ID; opening Nexus Launcher instead"
    GAME_ID=""
fi
[ -n "$GAME_ID" ] && echo "game from Batocera's list: $GAME_ID ($(basename "$2"))"

# how to get out again, as a pop-up while Nexus Launcher starts
# (EmulationStation's own notification; config.json "exit_tip": false hides it)
if ! grep -q '"exit_tip": *false' "$FILES/config.json" 2>/dev/null; then
    TIP="Hold View + Menu (or Guide + Menu) for 2 seconds to close"
    [ -n "$GAME_ID" ] && TIP="$TIP the game and Nexus Launcher" || TIP="$TIP Nexus Launcher"
    setsid curl -s -m 3 -X POST --data-binary "$TIP" http://127.0.0.1:1234/notify < /dev/null > /dev/null 2>&1 &
fi

# Nexus Launcher itself: downloaded on install, or now if that didn't happen
if [ ! -x "$APP" ]; then
    echo "Nexus Launcher isn't downloaded yet: downloading it now"
    bash "$FILES/Fetch-Nexus.sh" || { echo "Couldn't get Nexus Launcher; see above."; exit 1; }
fi

# back to the carousel afterwards: only when the list holds just Nexus
# Launcher and Launch Single Game opened it (as Xbox Cloud Gaming does)
TRIGGER=""
LS_SCRIPT=/userdata/system/configs/emulationstation/scripts/game-selected/launchsingle-launch.sh
LS_LIST=/userdata/system/launchsingle.systems
ROMS=/userdata/roms/xboxpc
entries="$(find "$ROMS" -maxdepth 1 -type f -name '*.xboxpc' 2>/dev/null | wc -l)"
SINGLE=off
if [ -f "$LS_SCRIPT" ]; then
    if [ ! -f "$LS_LIST" ] || tr -d '\r' < "$LS_LIST" | grep -qx '[[:space:]]*xboxpc[[:space:]]*'; then SINGLE=on; fi
fi
if [ "$1" = "--from-es" ] && [ -z "$GAME_ID" ] && [ "$SINGLE" = on ] && [ "$entries" -le 1 ]; then
    TRIGGER="/tmp/xboxpc-closed.$$"
    rm -f "$TRIGGER"
    XBOXPC_HOME="$FILES" setsid python3 "$FILES/Return-To-Carousel.py" --armed "$TRIGGER" < /dev/null > /dev/null 2>&1 &
fi

# F1 > Applications shortcuts live in a system folder a Batocera update
# replaces: put back any that went missing, from the copies in /userdata
if [ "$OS" = batocera ]; then
    APPS=/userdata/system/.local/share/applications
    SYSAPPS=/usr/share/applications
    restored=0
    for f in xboxpc.desktop xboxpc-uninstall.desktop; do
        if [ -f "$APPS/$f" ] && [ ! -e "$SYSAPPS/$f" ] && ln -sfn "$APPS/$f" "$SYSAPPS/$f" 2>/dev/null; then
            restored=$((restored+1))
        fi
    done
    [ "$restored" -gt 0 ] && { echo "Put back $restored F1 shortcut(s) after a Batocera update."; rm -rf /userdata/system/.cache/menus; }
fi

# HippOS turns controller combos into key presses for EmulationStation;
# switched off while Nexus Launcher is open (our View+Menu hold closes it)
HOTKEYS=""
if [ "$OS" = hippos ] && command -v hippos-hotkeys >/dev/null 2>&1; then
    HOTKEYS=hippos-hotkeys
    hippos-hotkeys --new-context xboxpc '{}' >/dev/null 2>&1 && echo "HippOS: its controller hotkeys are off while Xbox PC is open"
fi

# AppImages mount themselves with FUSE; without it they unpack and run instead
have_fuse() {
    [ -e /dev/fuse ] || return 1
    command -v fusermount >/dev/null 2>&1 || command -v fusermount3 >/dev/null 2>&1
}
if ! have_fuse; then
    export APPIMAGE_EXTRACT_AND_RUN=1
    echo "no FUSE: running the AppImage unpacked"
fi

# Batocera has no printing library (libcups), which Electron needs to start
# even though Nexus Launcher never prints. BUA's libraries if BUA is
# installed; otherwise a do-nothing stand-in (the same one Xbox Cloud Gaming
# uses), only when the system doesn't have the real library.
have_libcups() {
    ldconfig -p 2>/dev/null | grep -q 'libcups\.so\.2 ' && return 0
    for d in /usr/lib /usr/lib64 /lib /lib64 /usr/lib/x86_64-linux-gnu /usr/lib/aarch64-linux-gnu; do
        [ -e "$d/libcups.so.2" ] && return 0
    done
    return 1
}
case "$(uname -m)" in
    x86_64|amd64)  LIBARCH=x64 ;;
    aarch64|arm64) LIBARCH=arm64 ;;
    *)             LIBARCH="$(uname -m)" ;;
esac
# Only libcups is added, never all of BUA's libraries: its .dep folder also
# holds Wayland and GTK libraries that would override the system's for
# Nexus Launcher and every game. BUA links its libcups into /usr/lib, so
# with BUA the system usually has it already.
BUA_DEP=/userdata/system/add-ons/.dep
BUA_CUPS="$BUA_DEP/libcups.so.2"
[ "$LIBARCH" = arm64 ] && BUA_CUPS="$BUA_DEP/arm64/libcups.so.2"
if have_libcups; then
    :
elif [ -f "$BUA_CUPS" ]; then
    mkdir -p "$FILES/libs/bua-cups" && ln -sfn "$BUA_CUPS" "$FILES/libs/bua-cups/libcups.so.2"
    export LD_LIBRARY_PATH="$FILES/libs/bua-cups${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    echo "No libcups on this system: using BUA's ($BUA_CUPS) only"
else
    if [ -f "$FILES/libs/$LIBARCH/libcups.so.2" ]; then
        export LD_LIBRARY_PATH="$FILES/libs/$LIBARCH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
        echo "No libcups on this system: using the stand-in from $FILES/libs/$LIBARCH"
    else
        echo "No libcups on this system and no stand-in for $LIBARCH: Nexus Launcher may not start"
    fi
fi

# Batocera's Wayland desktop (labwc, Batocera 44+) opens windows without a
# rule as small floating ones: a rule makes Nexus Launcher full screen
# (the same kind of rule BUA adds for its apps; BUA's own are kept)
[ "$OS" = batocera ] && python3 "$FILES/xboxpc-labwc.py" apply

# the screen: X11 on most Batocera PCs, Wayland on some devices
if [ -z "$WAYLAND_DISPLAY" ] && [ -z "$DISPLAY" ]; then
    for dir in "$XDG_RUNTIME_DIR" /run/user/0 /var/run /run /tmp; do
        [ -n "$dir" ] || continue
        for sock in "$dir"/wayland-[0-9]; do
            if [ -S "$sock" ]; then export XDG_RUNTIME_DIR="$dir" WAYLAND_DISPLAY="$(basename "$sock")"; break 2; fi
        done
    done
fi
if [ -n "$WAYLAND_DISPLAY" ]; then
    SCREEN_ARGS=(--ozone-platform=wayland --enable-features=UseOzonePlatform)
    echo "Screen: Wayland ($WAYLAND_DISPLAY)"
    # games run in Wine/Proton, which draws through X11 (Xwayland on a
    # Wayland screen): pass that display on too, or, without Xwayland,
    # switch Proton to its own Wayland driver
    if [ -z "$DISPLAY" ]; then
        for sock in /tmp/.X11-unix/X[0-9]*; do
            [ -S "$sock" ] && { export DISPLAY=":${sock##*/X}"; break; }
        done
    fi
    if [ -n "$DISPLAY" ]; then
        echo "Games: X11 through Xwayland ($DISPLAY)"
        # Nexus Launcher itself stays a Wayland window: as an X11 window its
        # dialogs couldn't be clicked on some screens
    else
        export PROTON_ENABLE_WAYLAND=1
        echo "Games: no Xwayland found, using Proton's Wayland driver (PROTON_ENABLE_WAYLAND=1)"
    fi
else
    export DISPLAY="${DISPLAY:-:0.0}"
    SCREEN_ARGS=(--ozone-platform=x11)
    echo "Screen: X11 ($DISPLAY)"
fi
ulimit -n 819200 2>/dev/null

# the graphics card and shared memory, for crash reports
for d in /sys/class/drm/card[0-9]/device; do
    [ -f "$d/vendor" ] || continue
    echo "GPU: $(cat "$d/vendor" "$d/device" 2>/dev/null | tr '\n' ' ')driver $(basename "$(readlink "$d/driver" 2>/dev/null)" 2>/dev/null)"
done
echo "Shared memory (/dev/shm): $(df -h /dev/shm 2>/dev/null | awk 'NR==2 {print $4 " free of " $2}')"

# two graphics chips (a graphics card and the processor's own): games use
# only the one the screen is plugged into, else the card that isn't the
# processor's. A game on one chip showing on the other crashed on its first
# frame (vkEndCommandBuffer). config.json "game_env" can still override.
GPU_PICK=""; GPU_COUNT=0
for d in /sys/class/drm/card[0-9]; do
    [ -f "$d/device/vendor" ] || continue
    GPU_COUNT=$((GPU_COUNT+1))
    id="$(sed 's/^0x//' "$d/device/vendor"):$(sed 's/^0x//' "$d/device/device")"
    # (keeps counting: every chip has to be counted, not just up to the first)
    if [ -z "$GPU_PICK" ] && grep -qx connected "$d"-*/status 2>/dev/null; then
        GPU_PICK="$id"; GPU_WHY="the screen is plugged into it"
    fi
done
if [ "$GPU_COUNT" -gt 1 ] && [ -z "$GPU_PICK" ]; then
    for d in /sys/class/drm/card[0-9]; do
        [ -f "$d/device/vendor" ] || continue
        # the chip the computer starts its screen on
        if [ "$(cat "$d/device/boot_vga" 2>/dev/null)" = 1 ]; then
            GPU_PICK="$(sed 's/^0x//' "$d/device/vendor"):$(sed 's/^0x//' "$d/device/device")"; GPU_WHY="the computer starts on it"; break
        fi
    done
fi
if [ "$GPU_COUNT" -gt 1 ] && [ -n "$GPU_PICK" ]; then
    export MESA_VK_DEVICE_SELECT="$GPU_PICK" MESA_VK_DEVICE_SELECT_FORCE_DEFAULT_DEVICE=1 DRI_PRIME="$GPU_PICK"
    echo "Games: only GPU $GPU_PICK ($GPU_WHY), of $GPU_COUNT"
fi

# AMD on Batocera: some games (DirectX 12 ones like Retro Classics) crash
# on their first frame (vkEndCommandBuffer) with Batocera 44's Mesa 26.2 on
# RX 9000 cards, while others (DOOM) run. Games listed in config.json
# "mesa_games" get Xbox PC's own AMD Vulkan driver (Mesa 25.0.7, the one
# HippOS has) when started from Batocera's list; "game_mesa": "always" uses
# it for everything, "system" never. Checked that it loads first.
SCREEN_VENDOR="${GPU_PICK%%:*}"
if [ -z "$SCREEN_VENDOR" ] && [ "$GPU_COUNT" -eq 1 ]; then
    SCREEN_VENDOR="$(sed 's/^0x//' /sys/class/drm/card[0-9]/device/vendor 2>/dev/null | head -n1)"
fi
MESA_PACK="$FILES/mesa/xboxpc-mesa"
MESA_WANT="$(python3 -I - "$FILES/config.json" "$GAME_ID" <<'MW_EOF'
import json, sys
try:
    c = json.load(open(sys.argv[1]))
except Exception:
    c = {}
mode = c.get("game_mesa", "auto")
games = c.get("mesa_games") if isinstance(c.get("mesa_games"), list) else []
game = sys.argv[2]
if mode == "always":
    print("always")
elif mode != "system" and game and game in games:
    print("listed")
elif mode != "system" and not game and games:
    print("nexus")
MW_EOF
)"
[ "$MESA_WANT" = nexus ] && [ "$OS" = batocera ] && [ "$SCREEN_VENDOR" = 1002 ] && \
    echo "Games: Batocera's AMD driver (games in config.json mesa_games get Xbox PC's when started from Batocera's list)"
[ "$MESA_WANT" = nexus ] && MESA_WANT=""
if [ -n "$MESA_WANT" ] && [ "$OS" = batocera ] && [ "$SCREEN_VENDOR" = 1002 ]; then
    [ -f "$MESA_PACK/radeon_icd.x86_64.json" ] || bash "$FILES/Fetch-Mesa.sh"
    if [ -f "$MESA_PACK/radeon_icd.x86_64.json" ] && \
       err="$(python3 -I -c 'import ctypes, sys; ctypes.CDLL(sys.argv[1])' "$MESA_PACK/lib/libvulkan_radeon.so" 2>&1)"; then
        # 32-bit games keep Batocera's own 32-bit AMD driver
        icds="$MESA_PACK/radeon_icd.x86_64.json"
        for j in /usr/share/vulkan/icd.d/radeon_icd.i?86.json; do [ -f "$j" ] && icds="$icds:$j"; done
        export VK_DRIVER_FILES="$icds" VK_ICD_FILENAMES="$icds"
        echo "Games: Xbox PC's AMD driver, Mesa $(cat "$MESA_PACK/VERSION" 2>/dev/null) (instead of Batocera's; $MESA_WANT)"
    elif [ -f "$MESA_PACK/radeon_icd.x86_64.json" ]; then
        echo "Games: Xbox PC's AMD driver doesn't load here (${err##*$'\n'}); using Batocera's"
    else
        echo "Games: Xbox PC's AMD driver isn't downloaded; using Batocera's"
    fi
fi

# your own settings for games, from config.json "game_env", e.g.
#   "game_env": {"VKD3D_DISABLE_EXTENSIONS": "VK_EXT_descriptor_heap"}
# (an empty value removes that setting)
eval "$(python3 -I - "$FILES/config.json" <<'GE_EOF'
import json, re, shlex, sys
try:
    env = json.load(open(sys.argv[1])).get("game_env") or {}
except Exception:
    env = {}
if not isinstance(env, dict):
    env = {}
for k, v in env.items():
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", str(k)):
        continue
    if v is None or v == "":
        print(f"unset {k}; echo " + shlex.quote(f"Games: {k} removed (config.json game_env)"))
    else:
        print(f"export {k}={shlex.quote(str(v))}; echo " + shlex.quote(f"Games: {k}={v} (config.json game_env)"))
GE_EOF
)"

# sound: games play through PulseAudio's socket (PipeWire's, on Batocera).
# Started from EmulationStation the session's runtime folder can be unset,
# and then Wine finds no sound device: point it at the socket
UID_NOW="$(id -u)"
if [ -z "$XDG_RUNTIME_DIR" ] || [ ! -d "$XDG_RUNTIME_DIR" ]; then
    for d in "/run/user/$UID_NOW" /var/run /run; do
        if [ -S "$d/pipewire-0" ] || [ -S "$d/pulse/native" ]; then export XDG_RUNTIME_DIR="$d"; break; fi
    done
fi
if [ -z "$PULSE_SERVER" ]; then
    for sock in "${XDG_RUNTIME_DIR:-/nonexistent}/pulse/native" "/run/user/$UID_NOW/pulse/native" /var/run/pulse/native /run/pulse/native; do
        if [ -S "$sock" ]; then export PULSE_SERVER="unix:$sock"; break; fi
    done
fi
echo "Sound: ${PULSE_SERVER:-no PulseAudio socket found} (XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-unset})"

# Nexus Launcher saves your sign-in in a Secret Service password store,
# found over a D-Bus session bus and checked with busctl. Batocera has none
# of those and HippOS has no password store, so Xbox PC brings its own
# (xboxpc-keyring.py, saving to keyring/secrets.json), on the desktop's
# session bus when there is one (HippOS) or a private one (Batocera), and a
# busctl stand-in if the system has none. A system that does have a
# password store keeps using it.
export PATH
command -v busctl >/dev/null 2>&1 || PATH="$FILES/standins:$PATH"
BUSCTL=(busctl --user --json=short --auto-start=no --timeout=2s call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus)
secrets_taken() {   # something owns, or can be started as, the password store
    "${BUSCTL[@]}" NameHasOwner s org.freedesktop.secrets 2>/dev/null | grep -q true && return 0
    "${BUSCTL[@]}" ListActivatableNames 2>/dev/null | grep -q '"org.freedesktop.secrets"'
}
system_store() {    # ...and it's a usable one: it has a default wallet
    [ -n "$DBUS_SESSION_BUS_ADDRESS" ] || return 1
    secrets_taken || return 1
    busctl --user --json=short --timeout=8s call org.freedesktop.secrets /org/freedesktop/secrets \
        org.freedesktop.Secret.Service ReadAlias s default 2>/dev/null | grep -q '"data":\["/org/'
}
BUS_PID=""; KEYRING_PID=""
if system_store; then
    echo "Password store: the system's own (on $DBUS_SESSION_BUS_ADDRESS)"
else
    # a desktop's own session bus (HippOS has one) is kept, with the store
    # added to it; only without one does Xbox PC start a private bus (Batocera)
    # (not when an unusable store already holds the name there, like a
    # keyring that's installed but has no wallet set up)
    if [ -n "$DBUS_SESSION_BUS_ADDRESS" ] && "${BUSCTL[@]}" GetId 2>/dev/null | grep -q '"type":"s"' && ! secrets_taken; then
        addr="$DBUS_SESSION_BUS_ADDRESS"; BUS_PID=""; BUS_KIND="the desktop's session bus"
    else
        [ -n "$DBUS_SESSION_BUS_ADDRESS" ] && secrets_taken && echo "The desktop's password store has no wallet set up: using Xbox PC's own instead"
        out="$(dbus-daemon --config-file="$FILES/dbus-session.conf" --fork --print-address=1 --print-pid=1 2>&1)"
        addr="$(printf '%s\n' "$out" | sed -n 1p)"; BUS_PID="$(printf '%s\n' "$out" | sed -n 2p)"
        printf '%s' "$BUS_PID" | grep -qE '^[0-9]+$' || BUS_PID=""
        [ -n "$BUS_PID" ] || addr=""
        BUS_KIND="a private session bus"
    fi
    if [ -n "$addr" ]; then
        export DBUS_SESSION_BUS_ADDRESS="$addr"
        XBOXPC_HOME="$FILES" python3 "$FILES/xboxpc-keyring.py" &
        KEYRING_PID=$!
        for _ in $(seq 1 25); do
            "${BUSCTL[@]}" NameHasOwner s org.freedesktop.secrets 2>/dev/null | grep -q true && break
            sleep 0.2
        done
        if busctl --user --json=short --timeout=2s call org.freedesktop.secrets /org/freedesktop/secrets \
               org.freedesktop.Secret.Service ReadAlias s default 2>/dev/null | grep -q '/collection/login'; then
            echo "Password store: Xbox PC's own ($FILES/keyring), on $BUS_KIND"
        else
            echo "Password store: Xbox PC's didn't start; see xboxpc-keyring.log. Sign-in can't be saved."
        fi
    else
        echo "Couldn't start a D-Bus session bus (${out:-no output}). Sign-in can't be saved."
    fi
fi
stop_store() {
    [ -n "$KEYRING_PID" ] && kill "$KEYRING_PID" 2>/dev/null
    [ -n "$BUS_PID" ] && kill "$BUS_PID" 2>/dev/null
    KEYRING_PID=""; BUS_PID=""
}
trap stop_store EXIT

mkdir -p "$PROFILE" && chmod 700 "$PROFILE" 2>/dev/null
# --disable-dev-shm-usage: Nexus Launcher keeps its shared memory in /tmp, not
# in Batocera's small /dev/shm (a full /dev/shm ends Electron with a Bus error)
ARGS=(--no-sandbox --disable-dev-shm-usage "${SCREEN_ARGS[@]}" --nexus-profile "$PROFILE")
[ -n "$GAME_ID" ] && ARGS+=(--launch-game "$GAME_ID")

# first time: install Nexus Launcher's Standard runtime for you, through its
# own installer (Setup-Runtime.py), so games can start without a trip to
# Settings. For that run only, Nexus Launcher's debugging port is open on
# this machine (127.0.0.1); a failed try waits a day before the next.
RUNTIME_PORT=""
runtime_installed() {
    python3 -I - "$PROFILE/launcher-state.json" <<'RT_EOF'
import json, os, sys
roots = []
try:
    r = json.load(open(sys.argv[1])).get("settings", {}).get("runtimeRoot")
    if isinstance(r, str) and r:
        roots.append(r)
except Exception:
    pass
roots += [os.path.join(h, ".local/share/xodus-nexus/runtimes") for h in (os.environ.get("HOME", ""), "/userdata/system", "/userdata") if h]
for root in roots:
    d = os.path.join(root, "variants", "nexus", "releases")
    if os.path.isdir(d) and os.listdir(d):
        sys.exit(0)
sys.exit(1)
RT_EOF
}
TRIED="$FILES/runtime-setup-tried"
if [ -z "$GAME_ID" ] && ! runtime_installed && { [ ! -f "$TRIED" ] || [ -n "$(find "$TRIED" -mmin +1440 2>/dev/null)" ]; }; then
    RUNTIME_PORT="$(python3 -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"
    ARGS+=(--remote-debugging-address=127.0.0.1 --remote-debugging-port="$RUNTIME_PORT")
    touch "$TRIED"
    echo "No game runtime yet: Xbox PC will install the Standard runtime through Nexus Launcher"
fi

"$APP" "${ARGS[@]}" &
NEXUS_PID=$!
echo "Nexus Launcher started (pid $NEXUS_PID)"
if [ -n "$RUNTIME_PORT" ]; then
    ( XBOXPC_RUNTIME_LOG="$LOGDIR/xboxpc.log" python3 "$FILES/Setup-Runtime.py" --port "$RUNTIME_PORT" --nexus-pid "$NEXUS_PID" \
        && rm -f "$TRIED" ) &
fi
# the controller helper: View+Menu closes everything, LB+RB+LT+RT / F8
# adds or removes the current game in Batocera's list
XBOXPC_HOME="$FILES" python3 "$FILES/xboxpc-helper.py" --nexus-pid "$NEXUS_PID" ${GAME_ID:+--game "$GAME_ID"} &
HELPER_PID=$!
wait "$NEXUS_PID"; NEXUS_RC=$?
echo "$(date): Nexus Launcher exited with code $NEXUS_RC$([ "$NEXUS_RC" -gt 128 ] && echo " (signal $((NEXUS_RC-128)))")"
kill "$HELPER_PID" 2>/dev/null
# anything Nexus Launcher left running (its account service, a game's Wine)
# would keep EmulationStation waiting: close it
XBOXPC_HOME="$FILES" python3 "$FILES/xboxpc-helper.py" --cleanup
stop_store
[ -n "$HOTKEYS" ] && hippos-hotkeys --default-context >/dev/null 2>&1

# games installed or removed in Nexus Launcher: bring Batocera's list up to date
if XBOXPC_HOME="$FILES" python3 "$FILES/Sync-GameList.py" sync | grep -q '^changed$'; then
    : > /tmp/xboxpc-gamelist-changed
fi

if [ -n "$TRIGGER" ]; then
    echo xboxpc > /tmp/launchsingle_hold
    : > "$TRIGGER"
    setsid bash -c "sleep 5; rm -f '$TRIGGER'" < /dev/null > /dev/null 2>&1 &
fi
if [ -f /tmp/xboxpc-gamelist-changed ]; then
    rm -f /tmp/xboxpc-gamelist-changed
    echo "Batocera's game list changed: reloading EmulationStation's games"
    setsid bash -c "sleep 2; curl -s -m 5 http://127.0.0.1:1234/reloadgames" < /dev/null > /dev/null 2>&1 &
fi
exit 0
