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
import hashlib
import urllib.parse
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


# --- details from the Microsoft Store catalog ------------------------------
# The same public catalog Xbox Cloud Gaming for Batocera reads: description,
# developer, publisher, release date, categories, age rating, user rating and
# the Store's pictures (tall cover for the 3D boxes, banner, logo).
PRODUCTS = os.environ.get("XBOXPC_PRODUCTS_URL", "https://displaycatalog.mp.microsoft.com/v7.0/products")
CATALOG = os.path.join(FILES, "catalog-cache.json")
CATALOG_DAYS = 7
STORE_ID = re.compile(r"^[0-9A-Z]{12}$")
KIDS_AGE = 10
AGES = {
    "ESRB": {"EC": (3, "EC"), "E": (6, "E"), "E10": (10, "E10+"), "E10+": (10, "E10+"), "T": (13, "T"), "M": (17, "M"), "AO": (18, "AO")},
    "PEGI": {"3": (3, "3"), "7": (7, "7"), "12": (12, "12"), "16": (16, "16"), "18": (18, "18")},
    "USK": {"0": (0, "0"), "6": (6, "6"), "12": (12, "12"), "16": (16, "16"), "18": (18, "18")},
    "CERO": {"A": (0, "A"), "B": (12, "B"), "C": (15, "C"), "D": (17, "D"), "Z": (18, "Z")},
    "COB-AU": {"G": (0, "G"), "PG": (8, "PG"), "M": (15, "M"), "MA15": (15, "MA 15+"), "R18": (18, "R 18+")},
    "GRB": {"ALL": (0, "ALL"), "12": (12, "12"), "15": (15, "15"), "18": (18, "18")},
}
MARKET_SYSTEM = {"US": "ESRB", "CA": "ESRB", "MX": "ESRB", "BR": "ESRB", "DE": "USK", "JP": "CERO", "AU": "COB-AU", "NZ": "COB-AU", "KR": "GRB"}


def language():
    """Batocera's language (system.language=en_US) as a Store language and market."""
    # HippOS keeps it in hippos.conf (the same kind of file), Batocera in
    # batocera.conf; then the environment's locale
    confs = ["/userdata/system/batocera.conf"]
    if os.path.exists(os.environ.get("XBOXPC_HIPPOS_VERSION", "/usr/share/hippos/version")):
        confs.insert(0, "/userdata/system/hippos.conf")
    code = ""
    for conf in confs:
        try:
            m = re.search(r"^[ \t]*system\.language[ \t]*=[ \t]*([A-Za-z_.@-]+)",
                          open(conf, encoding="utf-8", errors="replace").read(), re.M)
            if m:
                code = m.group(1)
                break
        except OSError:
            pass
    code = code or os.environ.get("LANGUAGE") or os.environ.get("LC_ALL") or os.environ.get("LANG") or "en_US"
    m = re.match(r"^([a-z]{2})[_-]([A-Za-z]{2})", code)
    return (f"{m.group(1)}-{m.group(2).lower()}", m.group(2).upper()) if m else ("en-us", "US")


def age_rating(ratings, market):
    found = {}
    for r in ratings:
        system, _, value = str(r.get("RatingId", "")).partition(":")
        system = (r.get("RatingSystem") or system).upper()
        hit = AGES.get(system, {}).get(value.upper().replace("PEGI", "").strip())
        if hit:
            found[system] = (hit[0], f"{'ACB' if system == 'COB-AU' else system} {hit[1]}")
    for system in (MARKET_SYSTEM.get(market, "PEGI"), "ESRB", "PEGI", "USK"):
        if system in found:
            return found[system]
    return next(iter(found.values()), (None, ""))


def store_image(images, *purposes):
    for purpose in purposes:
        best = None
        for im in images:
            if im.get("ImagePurpose") == purpose and im.get("Uri"):
                if not best or (im.get("Width") or 0) > (best.get("Width") or 0):
                    best = im
        if best:
            u = best["Uri"]
            return ("https:" + u) if u.startswith("//") else u
    return ""


def catalog(store_ids):
    """Store details per Store ID, cached for a week (kept when offline)."""
    cache = load_json(CATALOG, {})
    cache = cache if isinstance(cache, dict) else {}
    lang, market = language()
    now = time.time()
    stale = [i for i in store_ids if not isinstance(cache.get(i), dict)
             or now - cache[i].get("fetched", 0) > CATALOG_DAYS * 86400 or cache[i].get("lang") != lang]
    for n in range(0, len(stale), 20):
        batch = stale[n:n + 20]
        q = urllib.parse.urlencode({"bigIds": ",".join(batch), "market": market, "languages": f"{lang},neutral",
                                    "MS-CV": "DGU1mcuYo0WMMp+F.1"})
        try:
            req = urllib.request.Request(f"{PRODUCTS}?{q}", headers={"User-Agent": "XboxPC-Batocera", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
        except Exception as e:
            log(f"couldn't get Store details for {len(batch)} game(s): {e}")
            continue
        for p in data.get("Products", []):
            pid = str(p.get("ProductId", "")).upper()
            lp = (p.get("LocalizedProperties") or [{}])[0]
            mp = (p.get("MarketProperties") or [{}])[0]
            props = p.get("Properties") or {}
            if not STORE_ID.match(pid):
                continue
            rating = ""
            for u in mp.get("UsageData") or []:
                if u.get("AggregateTimeSpan") == "AllTime" and u.get("AverageRating"):
                    rating = f"{min(1.0, float(u['AverageRating']) / 5):.2f}"
            age, label = age_rating(mp.get("ContentRatings") or [], market)
            released = str(mp.get("OriginalReleaseDate") or "")[:10].replace("-", "")
            cats = props.get("Categories") or ([props["Category"]] if props.get("Category") else [])
            imgs = lp.get("Images") or []
            cache[pid] = {"fetched": now, "lang": lang, "details": {
                "title": (lp.get("ProductTitle") or "").strip(),
                "desc": (lp.get("ProductDescription") or lp.get("ShortDescription") or "").strip(),
                "developer": (lp.get("DeveloperName") or "").strip(),
                "publisher": (lp.get("PublisherName") or "").strip(),
                "released": released + "T000000" if re.match(r"^\d{8}$", released) and not released.startswith("1753") else "",
                "genre": ", ".join(c for c in cats[:2] if c),
                "rating": rating, "age": age, "label": label,
                "box": store_image(imgs, "BoxArt", "Poster", "FeaturePromotionalSquareArt"),
                "poster": store_image(imgs, "Poster"),
                "fanart": store_image(imgs, "SuperHeroArt", "TitledHeroArt", "Screenshot"),
                "logo": store_image(imgs, "Logo"),
            }}
    try:
        save_json(CATALOG, cache)
    except OSError:
        pass
    return {i: cache[i]["details"] for i in store_ids if isinstance(cache.get(i), dict)}


BOX_STYLE = "2"   # changes when the case's look changes, so boxes are redrawn once


def art_file(gid, kind, url):
    """images/<id>-<kind>-<url hash>.jpg: a new picture when the Store's changes."""
    tag = hashlib.sha1(url.encode()).hexdigest()[:8] if url else "x"
    return os.path.join(IMAGES, f"{gid}-{kind}-{tag}.jpg")


def art_for(g, d, want_3d):
    """(image, thumbnail, fanart, marquee) relative to the list, made if needed."""
    gid = g["id"]
    rel = lambda p: "./images/" + os.path.basename(p) if p else ""
    def get_art(kind, *urls):
        for url in urls:
            if url and url.startswith("https://"):
                path = art_file(gid, kind, url)
                if fetch(url, path):
                    return path
        return ""
    cover = get_art("cover", d.get("box"), g.get("coverUrl"))
    if not cover and g.get("coverDataUrl"):
        path = os.path.join(IMAGES, f"{gid}-cover-data.jpg")
        cover = path if from_data_url(g.get("coverDataUrl"), path) else ""
    poster = get_art("poster", d.get("poster")) or cover   # the tall cover suits the case
    hero = get_art("hero", d.get("fanart"), g.get("heroUrl"))
    logo = get_art("logo", d.get("logo"))
    box = ""
    if want_3d and poster:
        box = os.path.join(IMAGES, f"{gid}-box3d{BOX_STYLE}-{os.path.basename(poster).rsplit('-', 1)[-1].split('.')[0]}.png")
        if not os.path.exists(box):
            r = subprocess.run([sys.executable, os.path.join(FILES, "gamebox3d.py"), poster,
                                d.get("title") or g.get("title", ""), box], capture_output=True, text=True, timeout=120)
            if r.returncode == 3:
                log("3D game boxes need Pillow, which this system doesn't have: flat covers are used")
            elif r.returncode != 0:
                log(f"3D box for {gid} failed: {r.stderr.strip()[-300:]}")
        box = box if os.path.exists(box) else ""
    keep = {os.path.basename(p) for p in (cover, poster, hero, logo, box) if p}
    for name in os.listdir(IMAGES):
        if name.startswith(gid + "-") and name not in keep:
            try:
                os.remove(os.path.join(IMAGES, name))
            except OSError:
                pass
    return rel(box or cover), rel(cover), rel(hero), rel(logo)


def entry_xml(g, d, filename, image, thumb, fanart, marquee):
    title = g.get("title") or d.get("title") or "Game"
    desc = d.get("desc") or f"{title}, installed with Nexus Launcher from the Microsoft Store."
    if d.get("label"):
        desc += f"\n\nRated {d['label']}."
    lines = ["  <game>", f"    <path>./{escape(filename)}</path>", f"    <name>{escape(title)}</name>",
             f"    <desc>{escape(desc)}</desc>"]
    for tag, value in (("image", image), ("thumbnail", thumb), ("fanart", fanart), ("marquee", marquee),
                       ("releasedate", d.get("released")), ("developer", d.get("developer")),
                       ("publisher", d.get("publisher") or g.get("publisher")), ("genre", d.get("genre") or "PC Game"),
                       ("rating", d.get("rating"))):
        if value:
            lines.append(f"    <{tag}>{escape(str(value))}</{tag}>")
    if d.get("age") is not None and d["age"] <= KIDS_AGE:
        lines.append("    <kidgame>true</kidgame>")
    lines += [f"    <!-- xboxpc-game {g['id']} -->", "  </game>"]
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
    sids = sorted({str(g.get("storeId", "")).upper() for g in games if STORE_ID.match(str(g.get("storeId", "")).upper())})
    store = catalog(sids) if sids else {}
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
        d = store.get(str(g.get("storeId", "")).upper(), {})
        entries.append(entry_xml(g, d, filename, *art_for(g, d, c["game_list_3d"])))
    # our files for games that are gone (uninstalled, unpicked, list off)
    keep_ids = set(wanted.values())
    for filename, gid in list(ours.items()):
        if filename not in wanted:
            p = os.path.join(ROMS, filename)
            if os.path.exists(p):
                os.remove(p)
                changed = True
            if gid not in keep_ids:
                for name in os.listdir(IMAGES):
                    if name.startswith(gid + "-"):
                        os.remove(os.path.join(IMAGES, name))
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
