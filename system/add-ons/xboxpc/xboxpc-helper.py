#!/usr/bin/env python3
"""Xbox PC's controller helper. Runs while Nexus Launcher is open.

  Hold View + Menu (Share/Create + Options, Select + Start), or
  Guide + Menu (Batocera's hotkey + Start), for exit_hold_seconds (2):
      closes the game and Nexus Launcher, and EmulationStation comes back.
  Hold Esc on a keyboard for exit_hold_seconds: the same (Esc still
      reaches the game).
  Hold LB + RB + LT + RT (L1 + R1 + L2 + R2) for add_hold_seconds (1),
  or press F8 on a keyboard:
      adds or removes the game you're playing in Batocera's Xbox PC list
      ("picked" list: adds/removes; "all" list: hides/shows it again).
      Works for a game started from Batocera's list or from Nexus Launcher.

A game started from Batocera's list closes Nexus Launcher too when you
quit it (config.json "close_after_game", on by default), unless a download
is running.

It only listens (the controller still goes to Nexus Launcher and the
game). Controllers are read with python-evdev (Batocera ships it for evmapy).
Keyboard keys are also read through the X11 display, so they work when
Batocera runs in a container or through a remote screen, where nothing
reaches /dev/input.

  xboxpc-helper.py --nexus-pid PID [--game ID]
"""
import json
import os
import select
import signal
import subprocess
import sys
import time

FILES = os.environ.get("XBOXPC_HOME", "/userdata/system/add-ons/xboxpc")
LOG = os.environ.get("XBOXPC_HELPER_LOG", "/userdata/system/logs/xboxpc.log")


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%a %b %d %H:%M:%S %Y')}: helper: {msg}\n")
    except OSError:
        pass


def settings():
    s = {"exit_hold_seconds": 2.0, "add_hold_seconds": 1.0, "close_after_game": True}
    try:
        with open(os.path.join(FILES, "config.json"), encoding="utf-8") as f:
            c = json.load(f)
        if isinstance(c.get("close_after_game"), bool):
            s["close_after_game"] = c["close_after_game"]
        for k in ("exit_hold_seconds", "add_hold_seconds"):
            if isinstance(c.get(k), (int, float)) and not isinstance(c.get(k), bool) and 0.3 <= c[k] <= 10:
                s[k] = float(c[k])
    except Exception:
        pass
    return s


# --- closing everything -------------------------------------------------

def children_map():
    kids = {}
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/stat", encoding="utf-8", errors="replace") as f:
                stat = f.read()
            ppid = int(stat[stat.rindex(")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        kids.setdefault(ppid, []).append(int(name))
    return kids


def cmdline(pid):
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return f.read().replace(b"\0", b" ").decode("utf-8", "replace")
    except OSError:
        return ""


# Games keep running under the runtime's Wine even when they aren't the
# launcher's children: anything started from Nexus Launcher's own folders
# counts as part of the session.
WIN_MARKS = ("\\Xodus Nexus\\", "\\xodus-nexus\\")
NEXUS_MARKS = ("/xodus-nexus/", "/Xodus Nexus/", "/.mount_Nexus", "/.mount_Xodus", "/add-ons/xboxpc/nexus/",
               "/add-ons/xboxpc/profile")


def session_pids(nexus_pid):
    me = {os.getpid(), os.getppid()}
    kids = children_map()
    found, todo = set(), [nexus_pid]
    while todo:
        p = todo.pop()
        if p in found:
            continue
        found.add(p)
        todo.extend(kids.get(p, []))
    for name in os.listdir("/proc"):
        if name.isdigit() and int(name) not in found:
            # only the program itself counts (its file or first argument),
            # so a shell that merely mentions these folders is left alone
            try:
                exe = os.readlink(f"/proc/{name}/exe")
            except OSError:
                exe = ""
            prog = cmdline(name).split(" ", 1)[0] if not cmdline(name).startswith(("Z:", "C:")) else cmdline(name)
            if any(m in exe or m in prog for m in NEXUS_MARKS) or any(m.lower() in prog.lower() for m in WIN_MARKS):
                found.add(int(name))
    return [p for p in found if p not in me and p > 1]


def close_everything(nexus_pid, quiet=False):
    pids = session_pids(nexus_pid)
    if not quiet:
        log(f"exit combo held: closing Nexus Launcher and the game ({len(pids)} processes)")
    for p in pids:
        try:
            os.kill(p, signal.SIGTERM)
        except OSError:
            pass
    deadline = time.time() + 4
    while time.time() < deadline and any(os.path.exists(f"/proc/{p}") for p in pids):
        time.sleep(0.2)
    for p in session_pids(nexus_pid):
        try:
            os.kill(p, signal.SIGKILL)
        except OSError:
            pass


# --- adding / removing the current game ----------------------------------

def running_game():
    """The installed game running right now, started from Nexus Launcher
    itself: a process whose folder, command line or Windows path (Z:\\...)
    is inside a game's install folder from Nexus Launcher's library."""
    try:
        with open(os.path.join(FILES, "profile", "launcher-state.json"), encoding="utf-8") as f:
            games = [g for g in json.load(f).get("games", []) if isinstance(g, dict)
                     and g.get("installState") == "ready" and isinstance(g.get("path"), str) and g.get("id")]
    except Exception:
        return ""
    folders = []
    for g in games:
        p = os.path.realpath(g["path"]).rstrip("/")
        if len(p) > 1:
            folders.append((p, "Z:" + p.replace("/", "\\"), g["id"]))
    folders.sort(key=lambda f: -len(f[0]))
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            cwd = os.readlink(f"/proc/{name}/cwd")
        except OSError:
            cwd = ""
        cmd = cmdline(name)
        for unix, win, gid in folders:
            if cwd == unix or cwd.startswith(unix + "/") or unix + "/" in cmd or win.lower() in cmd.lower():
                return gid
    return ""


def toggle_game(game_id):
    if not game_id:
        game_id = running_game()
        if game_id:
            log(f"add/remove combo: found the running game {game_id}")
    if not game_id:
        log("add/remove combo: no installed game is running (start the game first, then press it)")
        return
    try:
        out = subprocess.run([sys.executable, os.path.join(FILES, "Sync-GameList.py"), "toggle", game_id],
                             capture_output=True, text=True, timeout=120).stdout
        log(f"add/remove combo for {game_id}: {out.strip() or 'no change'}")
        if "changed" in out:
            open("/tmp/xboxpc-gamelist-changed", "w").close()
    except Exception as e:
        log(f"add/remove combo failed: {e}")


# --- closing Nexus Launcher after a game from Batocera's list ---------------

def downloads_active():
    try:
        with open(os.path.join(FILES, "profile", "launcher-state.json"), encoding="utf-8") as f:
            return any(isinstance(d, dict) and d.get("status") in ("queued", "running")
                       for d in json.load(f).get("downloads", []))
    except Exception:
        return False


class GameWatch:
    """For a game started from Batocera's list: once the game has run and
    then been closed for a few seconds, close Nexus Launcher too, so you're
    back in EmulationStation. Waits while a download is running."""
    GRACE = 6.0

    def __init__(self, nexus_pid, game_id, enabled):
        self.nexus_pid, self.game_id, self.enabled = nexus_pid, game_id, enabled and bool(game_id)
        self.seen = False
        self.gone_since = None
        self.next_check = 0.0
        self.told_download = False

    def poll(self):
        """True when it closed everything."""
        if not self.enabled or time.time() < self.next_check:
            return False
        self.next_check = time.time() + 2
        if running_game() == self.game_id:
            if not self.seen:
                log(f"game {self.game_id} is running")
            self.seen, self.gone_since = True, None
            return False
        if not self.seen:
            return False
        if self.gone_since is None:
            self.gone_since = time.time()
            return False
        if time.time() - self.gone_since < self.GRACE:
            return False
        if downloads_active():
            if not self.told_download:
                log("the game closed, but a download is running: Nexus Launcher stays open until it finishes")
                self.told_download = True
            return False
        log("the game closed: closing Nexus Launcher too")
        close_everything(self.nexus_pid, quiet=True)
        return True


# --- keys through the screen (X11) ---------------------------------------
# Batocera in a container, or shown through a remote/browser screen, gives
# keys to the focused window only: nothing in /dev/input. So the keys are
# also taken from the X11 display (Xwayland on Wayland), the way the apps
# themselves get them. F8 is taken over; Esc still reaches the game and is
# only watched for a 2-second hold.

class XKeys:
    KEYPRESS = 2

    def __init__(self):
        import ctypes
        import ctypes.util
        self.c = ctypes
        lib = ctypes.util.find_library("X11")
        if not lib or not os.environ.get("DISPLAY"):
            raise OSError("no X11 display")
        x = ctypes.CDLL(lib)
        self.x = x
        x.XOpenDisplay.restype = ctypes.c_void_p
        x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x.XDefaultRootWindow.restype = ctypes.c_ulong
        x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x.XStringToKeysym.restype = ctypes.c_ulong
        x.XStringToKeysym.argtypes = [ctypes.c_char_p]
        x.XKeysymToKeycode.restype = ctypes.c_ubyte
        x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        x.XGrabKey.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        x.XAllowEvents.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ulong]
        x.XPending.argtypes = [ctypes.c_void_p]
        x.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        x.XConnectionNumber.argtypes = [ctypes.c_void_p]
        x.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        x.XFlush.argtypes = [ctypes.c_void_p]
        x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        # an X error (another program owns a key) must not end the helper
        handler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(lambda d, e: 0)
        self._handler = handler
        x.XSetErrorHandler(handler)
        self.d = x.XOpenDisplay(None)
        if not self.d:
            raise OSError("can't open the X11 display")
        root = x.XDefaultRootWindow(self.d)
        self.f8 = x.XKeysymToKeycode(self.d, x.XStringToKeysym(b"F8"))
        self.esc = x.XKeysymToKeycode(self.d, x.XStringToKeysym(b"Escape"))
        ANY_MOD, ASYNC, SYNC = 1 << 15, 1, 0
        x.XGrabKey(self.d, self.f8, ANY_MOD, root, 1, ASYNC, ASYNC)
        # Esc: a synchronous grab, replayed to the window at once
        x.XGrabKey(self.d, self.esc, ANY_MOD, root, 1, ASYNC, SYNC)
        x.XSync(self.d, 0)
        self.buf = ctypes.create_string_buffer(192)
        self.esc_since = None
        self.fd = x.XConnectionNumber(self.d)

    def fileno(self):
        return self.fd

    def held(self, keycode):
        keys = self.c.create_string_buffer(32)
        self.x.XQueryKeymap(self.d, keys)
        return bool(keys.raw[keycode // 8] & (1 << (keycode % 8)))

    def events(self):
        """Yields "f8" for each F8 press; "esc" once Esc starts being held."""
        while self.x.XPending(self.d):
            self.x.XNextEvent(self.d, self.buf)
            etype = int.from_bytes(self.buf.raw[0:4], sys.byteorder)
            if etype != self.KEYPRESS:
                continue
            # XKeyEvent.keycode: after type, serial, send_event, display,
            # window, root, subwindow, time, x, y, x_root, y_root, state
            ptr = self.c.sizeof(self.c.c_void_p)
            off = 4 + (ptr - 4) + ptr + 4 + (ptr - 4) + ptr * 5 + 4 * 4 + 4
            keycode = int.from_bytes(self.buf.raw[off:off + 4], sys.byteorder)
            if keycode == self.esc:
                self.x.XAllowEvents(self.d, 5, 0)   # ReplayKeyboard: the game gets its Esc
                self.x.XFlush(self.d)
                yield "esc"
            elif keycode == self.f8:
                yield "f8"


class XKeyState:
    def __init__(self, nexus_pid, game_id, hold):
        self.nexus_pid, self.game_id, self.hold = nexus_pid, game_id, hold
        self.keys = None
        try:
            self.keys = XKeys()
            log("keys through the X11 display: F8 and holding Esc work too")
        except Exception as e:
            log(f"no keys through the X11 display ({e})")
        self.last_toggle = 0.0

    def fds(self):
        return [self.keys] if self.keys else []

    def toggle(self):
        if time.time() - self.last_toggle > 1:
            self.last_toggle = time.time()
            toggle_game(self.game_id)

    def handle(self):
        """Reads X key events; True when it closed everything."""
        if not self.keys:
            return False
        try:
            for what in self.keys.events():
                if what == "f8":
                    self.toggle()
                elif what == "esc" and self.keys.esc_since is None:
                    self.keys.esc_since = time.time()
        except Exception as e:
            log(f"X11 keys stopped: {e}")
            self.keys = None
            return False
        return self.poll()

    def poll(self):
        k = self.keys
        if not k or k.esc_since is None:
            return False
        if not k.held(k.esc):
            k.esc_since = None
            return False
        if time.time() - k.esc_since >= self.hold:
            log("Esc held: closing Nexus Launcher and the game")
            close_everything(self.nexus_pid, quiet=True)
            return True
        return False


# --- listening ----------------------------------------------------------

def main():
    nexus_pid, game_id = 0, ""
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == "--nexus-pid" and i + 1 < len(args):
            nexus_pid = int(args[i + 1])
        elif a == "--game" and i + 1 < len(args):
            game_id = args[i + 1]
    if "--cleanup" in args:
        left = session_pids(nexus_pid or -1)
        if left:
            log(f"after exit: closing {len(left)} process(es) Nexus Launcher left running")
            close_everything(nexus_pid or -1, quiet=True)
        return 0
    if not nexus_pid:
        print(__doc__)
        return 2
    try:
        import evdev
        from evdev import ecodes as e
    except ImportError:
        log("python-evdev isn't available: the View + Menu exit and the add/remove combo are off")
        s = settings()
        watch = GameWatch(nexus_pid, game_id, s["close_after_game"])
        xk = XKeyState(nexus_pid, game_id, s["exit_hold_seconds"])
        while os.path.exists(f"/proc/{nexus_pid}"):
            if watch.poll():
                return 0
            ready = select.select(xk.fds(), [], [], 0.2)[0] if xk.fds() else (time.sleep(0.5) or [])
            if (ready and xk.handle()) or xk.poll():
                return 0
        return 0
    s = settings()
    watch = GameWatch(nexus_pid, game_id, s["close_after_game"])
    xk = XKeyState(nexus_pid, game_id, s["exit_hold_seconds"])
    pads, keyboards = {}, {}
    last_scan = 0.0
    held_since = {"exit": None, "add": None}
    fired = {"exit": False, "add": False}
    state = {}   # device path -> set of pressed buttons
    triggers = {}   # device path -> {code: (threshold)}

    def scan():
        for path in evdev.list_devices():
            if path in pads or path in keyboards:
                continue
            try:
                d = evdev.InputDevice(path)
                caps = d.capabilities()
            except OSError:
                continue
            keys = set(caps.get(e.EV_KEY, []))
            if e.BTN_START in keys or e.BTN_SELECT in keys:
                pads[path] = d
                log(f"controller: {d.name} ({path}); View {'yes' if e.BTN_SELECT in keys else 'no'}, "
                    f"Menu {'yes' if e.BTN_START in keys else 'no'}, Guide {'yes' if e.BTN_MODE in keys else 'no'}")
                state[path] = set()
                t = {}
                for code, info in caps.get(e.EV_ABS, []):
                    if code in (e.ABS_Z, e.ABS_RZ, e.ABS_BRAKE, e.ABS_GAS):
                        t[code] = info.min + (info.max - info.min) * 0.5
                triggers[path] = t
            elif e.KEY_F8 in keys and e.KEY_A in keys:
                keyboards[path] = d
            else:
                d.close()

    def drop(path):
        for group in (pads, keyboards):
            d = group.pop(path, None)
            if d:
                try:
                    d.close()
                except OSError:
                    pass
        state.pop(path, None)
        triggers.pop(path, None)

    def pressed_any(names):
        return any(names <= btns for btns in state.values())

    EXIT = {e.BTN_SELECT, e.BTN_START}
    EXIT2 = {e.BTN_MODE, e.BTN_START}   # Batocera's own hotkey + Start
    seen = set()
    ADD = {e.BTN_TL, e.BTN_TR, "LT", "RT"}
    log(f"listening (exit: View + Menu {s['exit_hold_seconds']}s; add/remove: LB+RB+LT+RT {s['add_hold_seconds']}s or F8)"
        + (f"; game {game_id}" if game_id else ""))
    while os.path.exists(f"/proc/{nexus_pid}"):
        if watch.poll():
            return 0
        now = time.time()
        if now - last_scan > 3:
            scan()
            last_scan = now
        devs = list(pads.values()) + list(keyboards.values())
        if not devs and not xk.fds():
            time.sleep(0.5)
            continue
        try:
            ready, _, _ = select.select(devs + xk.fds(), [], [], 0.1)
        except (OSError, ValueError):
            ready = []
        if xk.keys in ready:
            ready.remove(xk.keys)
            if xk.handle():
                return 0
        if xk.poll():
            return 0
        for d in ready:
            try:
                events = list(d.read())
            except OSError:
                drop(d.path)
                continue
            for ev in events:
                if d.path in keyboards:
                    if ev.type == e.EV_KEY and ev.code == e.KEY_F8 and ev.value == 1:
                        xk.toggle()
                    continue
                btns = state.setdefault(d.path, set())
                if ev.type == e.EV_KEY:
                    if ev.value == 1 and ev.code in (e.BTN_SELECT, e.BTN_START, e.BTN_MODE) and ev.code not in seen:
                        seen.add(ev.code)
                        log("first press of " + {e.BTN_SELECT: "View", e.BTN_START: "Menu", e.BTN_MODE: "Guide"}[ev.code])
                    name = {e.BTN_TL2: "LT", e.BTN_TR2: "RT"}.get(ev.code, ev.code)
                    (btns.add if ev.value else btns.discard)(name)
                elif ev.type == e.EV_ABS and ev.code in triggers.get(d.path, {}):
                    name = "LT" if ev.code in (e.ABS_Z, e.ABS_BRAKE) else "RT"
                    (btns.add if ev.value > triggers[d.path][ev.code] else btns.discard)(name)
        now = time.time()
        for combo, buttons, hold in (("exit", EXIT, s["exit_hold_seconds"]), ("add", ADD, s["add_hold_seconds"])):
            if pressed_any(buttons) or (combo == "exit" and pressed_any(EXIT2)):
                if held_since[combo] is None:
                    held_since[combo] = now
                elif not fired[combo] and now - held_since[combo] >= hold:
                    fired[combo] = True
                    if combo == "exit":
                        close_everything(nexus_pid)
                        return 0
                    toggle_game(game_id)
            else:
                held_since[combo] = None
                fired[combo] = False
    return 0


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    sys.exit(main())
