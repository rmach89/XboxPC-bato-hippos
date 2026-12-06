#!/usr/bin/env python3
"""A labwc window rule for Nexus Launcher on Batocera's Wayland desktop.

labwc (Batocera 44+) takes the title bar off every window and leaves apps
it has no rule for as small floating windows. This adds one rule per
Nexus Launcher window name to /userdata/system/.config/labwc/rc.xml (which
Batocera rewrites at every boot, so it runs before each launch) and reloads
labwc. It's the same kind of rule BUA's bua_window_rules service adds for
its apps ("fullscreen": no title bar, ToggleFullscreen), only for normal
windows, so dialogs keep their size. Rules for other windows, BUA's
included, are left alone. On Openbox (X11) it does nothing.

  xboxpc-labwc.py apply     add or refresh the rules
  xboxpc-labwc.py remove    take them out again
"""
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

RC = os.environ.get("XBOXPC_LABWC_RC", "/userdata/system/.config/labwc/rc.xml")
LOG = os.environ.get("XBOXPC_LABWC_LOG", "/userdata/system/logs/xboxpc.log")
# Nexus Launcher's window: its Wayland app_id (from its desktop name), and
# its X11 class names if it runs on Xwayland
IDENTIFIERS = ("org.xodusgaming.nexus", "xodus-nexus", "Nexus Launcher")


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%a %b %d %H:%M:%S %Y')}: window rule: {msg}\n")
    except OSError:
        pass


def load():
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    return ET.parse(RC, parser=parser)


def strip_ns(tag):
    return tag.split("}", 1)[-1] if isinstance(tag, str) else tag


def rules_parent(root, create):
    for child in root:
        if strip_ns(child.tag) == "windowRules":
            return child
    if not create:
        return None
    return ET.SubElement(root, "windowRules")


def ours(rules):
    return [r for r in list(rules) if strip_ns(r.tag) == "windowRule" and r.get("identifier") in IDENTIFIERS]


def reconfigure():
    try:
        pid = subprocess.run(["pgrep", "-o", "-x", "labwc"], capture_output=True, text=True).stdout.strip()
        if pid:
            env = dict(os.environ, LABWC_PID=pid)
            subprocess.run(["labwc", "--reconfigure"], env=env, capture_output=True, timeout=10)
    except Exception:
        pass


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "apply"
    if not os.path.exists("/usr/share/labwc/rc.xml") and not os.environ.get("XBOXPC_LABWC_RC"):
        return 0                       # not Batocera's Wayland desktop
    if not os.path.exists(RC):
        return 0
    try:
        tree = load()
    except Exception as e:
        log(f"couldn't read {RC} ({e}); Nexus Launcher may open in a small window")
        return 0
    root = tree.getroot()
    rules = rules_parent(root, cmd == "apply")
    changed = False
    if rules is not None:
        existing = ours(rules)
        if cmd == "apply" and len(existing) == len(IDENTIFIERS) and all(
                r.get("serverDecoration") == "no" and r.find("action") is not None
                and r.find("action").get("name") == "ToggleFullscreen" for r in existing):
            return 0                   # already there since this boot
        for r in existing:
            rules.remove(r)
            changed = True
        if cmd == "apply":
            for ident in IDENTIFIERS:
                r = ET.SubElement(rules, "windowRule", {"identifier": ident, "type": "normal", "serverDecoration": "no"})
                ET.SubElement(r, "action", {"name": "ToggleFullscreen"})
            changed = True
    if not changed:
        return 0
    try:
        tmp = RC + ".xboxpc.tmp"
        tree.write(tmp, encoding="utf-8", xml_declaration=True)
        os.replace(tmp, RC)
    except OSError as e:
        log(f"couldn't write {RC} ({e})")
        return 0
    reconfigure()
    log("Nexus Launcher opens full screen on labwc" if cmd == "apply" else "removed Nexus Launcher's labwc rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
