#!/usr/bin/env python3
"""Keeps Batocera's Xbox PC list in step with the games installed in Nexus
Launcher.

  Sync-GameList.py sync          bring the list up to date (prints "changed"
                                 when it changed something)
  Sync-GameList.py off           take every game out of the list
  Sync-GameList.py toggle <id>   add or remove one game ("picked" list),
                                 or hide / show it again ("all" list)
  Sync-GameList.py status        show what's listed

Reads Nexus Launcher's own library (profile/launcher-state.json) and only
lists games that finished installing. Settings in config.json:
  "game_list": "all" | "picked" | "off"
  "game_list_3d": true (default) for 3D game boxes (needs Pillow)
Only the files and entries this script made are ever changed or removed;
anything else in the list (Nexus Launcher's own entry included) is kept.
"""
import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from xml.sax.saxutils import escape

FILES = os.environ.get("XBOXPC_HOME", "/userdata/system/add-ons/xboxpc")
ROMS = os.environ.get("XBOXPC_ROMS", "/userdata/roms/xboxpc")
LIBRARY = os.path.join(FILES, "profile", "launcher-state.json")
CONFIG = os.path.join(FILES, "config.json")
STATE = os.path.join(FILES, "gamelist-state.json")
IMAGES = os.path.join(ROMS, "images")
LOG = os.environ.get("XBOXPC_SYNC_LOG", "/userdata/system/logs/xboxpc-gamelist.log")
ID = re.compile(r"^[a-f0-9]{16}$")
MAX_ART = 20 * 1024 * 1024


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%a %b %d %H:%M:%S %Y')}: {msg}\n")
    except OSError:
        pass


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, indent=2) + "\n")
    os.replace(tmp, path)


def config():
    c = load_json(CONFIG, {})
    if not isinstance(c, dict):
        c = {}
    mode = c.get("game_list", "all")
    if mode not in ("all", "picked", "off"):
        mode = "all"
    c["game_list"] = mode
    c["game_list_3d"] = c.get("game_list_3d") is not False   # on unless turned off
    for k in ("picked", "hidden"):
        c[k] = [g for g in c.get(k, []) if isinstance(g, str) and ID.match(g)]
    return c


def still_installed(path):
    """Nexus Launcher can still list a game whose files were deleted: only
    count it while its folder holds MicrosoftGame.config or appxmanifest.xml
    (any letter case, as Nexus Launcher checks)."""
    try:
        names = {n.lower() for n in os.listdir(path)}
    except (OSError, TypeError):
        return False
    return "microsoftgame.config" in names or "appxmanifest.xml" in names


def installed_games():
    lib = load_json(LIBRARY, {})
    games = []
    for g in lib.get("games", []) if isinstance(lib, dict) else []:
        if not isinstance(g, dict) or not ID.match(str(g.get("id", ""))):
            continue
        if g.get("installState") != "ready":
            continue
        if not still_installed(g.get("path")):
            log(f"skipping {g.get('title') or g['id']}: its folder is gone or has no game manifest")
            continue
        games.append(g)
    return games


def safe_name(title):
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", title).strip(" .")
    name = re.sub(r"\s+", " ", name)[:100]
    return name or "Game"


def fetch(url, dest):
    """Download https art to dest; returns True when dest is there."""
    if os.path.exists(dest):
        return True
    if not isinstance(url, str) or not url.startswith("https://"):
        return False
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "XboxPC-Batocera"})
        with urllib.request.urlopen(req, timeout=25) as r:
            data = r.read(MAX_ART + 1)
        if len(data) > MAX_ART or len(data) < 100:
            return False
        tmp = dest + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, dest)
        return True
    except Exception as e:
        log(f"couldn't download art {url}: {e}")
        return False


def from_data_url(data_url, dest):
    if os.path.exists(dest):
        return True
    m = re.match(r"^data:image/(png|jpe?g|webp);base64,(.+)$", data_url or "", re.S)
    if not m:
        return False
    try:
        raw = base64.b64decode(m.group(2), validate=False)
        if 100 < len(raw) <= MAX_ART:
            with open(dest, "wb") as f:
                f.write(raw)
            return True
    except Exception:
        pass
    return False


def art_for(g, want_3d):
    """(image, thumbnail, fanart) paths relative to the list, made if needed."""
    gid = g["id"]
    cover = os.path.join(IMAGES, f"{gid}-cover.jpg")
    have_cover = fetch(g.get("coverUrl"), cover) or from_data_url(g.get("coverDataUrl"), cover)
    hero = os.path.join(IMAGES, f"{gid}-hero.jpg")
    have_hero = fetch(g.get("heroUrl"), hero)
    box = os.path.join(IMAGES, f"{gid}-box3d.png")
    have_box = False
    if want_3d and have_cover:
        if not os.path.exists(box) or os.path.getmtime(box) < os.path.getmtime(cover):
            r = subprocess.run([sys.executable, os.path.join(FILES, "gamebox3d.py"), cover, g.get("title", ""), box],
                               capture_output=True, text=True, timeout=120)
            if r.returncode == 3:
                log("3D game boxes need Pillow, which this system doesn't have: flat covers are used")
            elif r.returncode != 0:
                log(f"3D box for {gid} failed: {r.stderr.strip()[-300:]}")
        have_box = os.path.exists(box)
    if not want_3d and os.path.exists(box):
        os.remove(box)
    rel = lambda p: "./images/" + os.path.basename(p)
    image = rel(box) if have_box else (rel(cover) if have_cover else "")
    return image, rel(cover) if have_cover else "", rel(hero) if have_hero else ""


def entry_xml(g, filename, image, thumb, fanart):
    title = g.get("title") or "Game"
    lines = [
        "  <game>",
        f"    <path>./{escape(filename)}</path>",
        f"    <name>{escape(title)}</name>",
        f"    <desc>{escape(title)}, installed with Nexus Launcher from the Microsoft Store. "
        "Hold View + Menu for 2 seconds to close it.</desc>",
    ]
    if image:
        lines.append(f"    <image>{escape(image)}</image>")
    if thumb:
        lines.append(f"    <thumbnail>{escape(thumb)}</thumbnail>")
    if fanart:
        lines.append(f"    <fanart>{escape(fanart)}</fanart>")
    if g.get("publisher"):
        lines.append(f"    <publisher>{escape(str(g['publisher']))}</publisher>")
    lines += ["    <genre>PC Game</genre>", f"    <!-- xboxpc-game {g['id']} -->", "  </game>"]
    return "\n".join(lines) + "\n"


def write_gamelist(entries, paths):
    """Replace our own entries in gamelist.xml, keep the rest. Ours are found
    by their file names (EmulationStation may rewrite the file and drop the
    xboxpc-game marks) and by the marks."""
    path = os.path.join(ROMS, "gamelist.xml")
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        text = '<?xml version="1.0"?>\n<gameList>\n</gameList>\n'
    if "</gameList>" not in text:
        text = '<?xml version="1.0"?>\n<gameList>\n</gameList>\n'
    old = text
    text = re.sub(r"[ \t]*<game>(?:(?!</game>).)*?<!-- xboxpc-game [a-f0-9]{16} -->\s*</game>\s*", "", text, flags=re.S)
    for name in paths:
        pat = re.escape("<path>./" + escape(name) + "</path>")
        text = re.sub(r"[ \t]*<game>(?:(?!</game>).)*?" + pat + r".*?</game>\s*", "", text, flags=re.S)
    text = text.replace("</gameList>", "".join(entries) + "</gameList>", 1)
    if text != old:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
        return True
    return False


def sync(force_off=False):
    c = config()
    state = load_json(STATE, {"files": {}})
    ours = state.get("files", {}) if isinstance(state, dict) else {}   # filename -> id
    os.makedirs(IMAGES, exist_ok=True)
    games = [] if force_off or c["game_list"] == "off" else installed_games()
    if c["game_list"] == "picked":
        games = [g for g in games if g["id"] in c["picked"]]
    elif c["game_list"] == "all":
        games = [g for g in games if g["id"] not in c["hidden"]]
    changed = False
    wanted, entries, used = {}, [], set()
    for g in sorted(games, key=lambda g: (g.get("title") or "").lower()):
        base = safe_name(g.get("title") or g["id"])
        filename = base + ".xboxpc"
        n = 2
        while filename.lower() in used:
            filename = f"{base} ({n}).xboxpc"
            n += 1
        used.add(filename.lower())
        wanted[filename] = g["id"]
        p = os.path.join(ROMS, filename)
        content = f"game {g['id']}\n"
        if not os.path.exists(p) or open(p, encoding="utf-8", errors="replace").read() != content:
            with open(p, "w", encoding="utf-8") as f:
                f.write(content)
            changed = True
        entries.append(entry_xml(g, filename, *art_for(g, c["game_list_3d"])))
    # our files for games that are gone (uninstalled, unpicked, list off)
    keep_ids = set(wanted.values())
    for filename, gid in list(ours.items()):
        if filename not in wanted:
            p = os.path.join(ROMS, filename)
            if os.path.exists(p):
                os.remove(p)
                changed = True
            if gid not in keep_ids:
                for suffix in ("-cover.jpg", "-hero.jpg", "-box3d.png"):
                    a = os.path.join(IMAGES, gid + suffix)
                    if os.path.exists(a):
                        os.remove(a)
    if write_gamelist(entries, set(ours) | set(wanted)):
        changed = True
    save_json(STATE, {"files": wanted})
    log(f"sync: list {c['game_list']}, {len(wanted)} game(s){', 3D boxes' if c['game_list_3d'] else ''}"
        f"{' (changed)' if changed else ''}")
    return changed


def toggle(gid):
    if not ID.match(gid):
        print("not a game ID")
        return False
    c = config()
    if c["game_list"] == "off":
        print("the game list is off")
        return False
    key = "picked" if c["game_list"] == "picked" else "hidden"
    lst = c[key]
    if gid in lst:
        lst.remove(gid)
        what = "added back to the list" if key == "hidden" else "removed from the list"
    else:
        lst.append(gid)
        what = "hidden from the list" if key == "hidden" else "added to the list"
    raw = load_json(CONFIG, {})
    raw = raw if isinstance(raw, dict) else {}
    raw[key] = lst
    save_json(CONFIG, raw)
    print(what)
    log(f"toggle {gid}: {what}")
    return sync()


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "sync"
    if cmd == "sync":
        changed = sync()
    elif cmd == "off":
        changed = sync(force_off=True)
    elif cmd == "toggle" and len(sys.argv) > 2:
        changed = toggle(sys.argv[2])
    elif cmd == "status":
        c = config()
        print(f"list: {c['game_list']}; 3D boxes: {'on' if c['game_list_3d'] else 'off'}")
        for f, gid in load_json(STATE, {"files": {}}).get("files", {}).items():
            print(f"  {f}  ({gid})")
        return 0
    else:
        print(__doc__)
        return 2
    if changed:
        print("changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
