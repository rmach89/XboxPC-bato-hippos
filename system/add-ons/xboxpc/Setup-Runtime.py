#!/usr/bin/env python3
"""Installs Nexus Launcher's Standard runtime the first time Xbox PC opens,
so nobody has to find it in Settings.

It doesn't copy or unpack anything itself. Launch-XboxPC.sh starts Nexus
Launcher, for that one run, with Chromium's debugging port open on this
machine only (127.0.0.1), and this script asks Nexus Launcher's own
Settings code to do what the "Install" button does:
  window.launcher.checkManagedRuntime("nexus", ...)   -> the latest release
  window.launcher.installManagedRuntime("nexus", <its checksum>, ...)
so Nexus Launcher downloads, checks and records the runtime the way it
always does. Its later updates work as usual.

  Setup-Runtime.py --port PORT [--nexus-pid PID]
Exit code 0: installed (or already there); 1: it couldn't.
"""
import base64
import json
import os
import socket
import struct
import sys
import time
import urllib.request

LOG = os.environ.get("XBOXPC_RUNTIME_LOG", "/userdata/system/logs/xboxpc.log")
FAMILY = "nexus"
OPTIONS = {"allowCachyos": False, "allowPrerelease": False}


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%a %b %d %H:%M:%S %Y')}: runtime setup: {msg}\n")
    except OSError:
        pass


def notify(text):
    try:
        req = urllib.request.Request("http://127.0.0.1:1234/notify", data=text.encode(), method="POST")
        urllib.request.urlopen(req, timeout=2).read()
    except Exception:
        pass


class DevTools:
    """A tiny WebSocket client for one Chrome DevTools Protocol page."""

    def __init__(self, url, timeout):
        assert url.startswith("ws://127.0.0.1:") or url.startswith("ws://localhost:")
        hostport, path = url[5:].split("/", 1)
        host, port = hostport.rsplit(":", 1)
        self.s = socket.create_connection((host, int(port)), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /{path} HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.s.recv(4096)
            if not chunk:
                raise OSError("DevTools closed the connection")
            head += chunk
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise OSError("DevTools refused the connection")
        self.buf = head.split(b"\r\n\r\n", 1)[1]
        self.next_id = 1

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.s.recv(65536)
            if not chunk:
                raise OSError("DevTools closed the connection")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, obj):
        data = json.dumps(obj).encode()
        mask = os.urandom(4)
        head = bytes([0x81])
        n = len(data)
        head += bytes([0x80 | n]) if n < 126 else (bytes([0x80 | 126]) + struct.pack(">H", n) if n < 65536
                                                     else bytes([0x80 | 127]) + struct.pack(">Q", n))
        self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        msg = b""
        while True:
            b0, b1 = self._read(2)
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            data = self._read(n)
            op = b0 & 0x0F
            if op == 8:
                raise OSError("DevTools closed the connection")
            if op in (0, 1, 2):
                msg += data
                if b0 & 0x80:
                    return json.loads(msg.decode("utf-8"))

    def evaluate(self, expression, timeout):
        mid = self.next_id
        self.next_id += 1
        self.s.settimeout(timeout)
        self.send({"id": mid, "method": "Runtime.evaluate",
                   "params": {"expression": expression, "awaitPromise": True, "returnByValue": True}})
        while True:
            m = self.recv()
            if m.get("id") == mid:
                if "error" in m:
                    raise RuntimeError(m["error"].get("message", "evaluate failed"))
                r = m.get("result", {})
                if r.get("exceptionDetails"):
                    d = r["exceptionDetails"]
                    raise RuntimeError((d.get("exception") or {}).get("description") or d.get("text") or "failed")
                return (r.get("result") or {}).get("value")


def page_url(port, deadline, nexus_pid):
    while time.time() < deadline:
        if nexus_pid and not os.path.exists(f"/proc/{nexus_pid}"):
            return None
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=3) as r:
                for t in json.load(r):
                    if t.get("type") == "page" and t.get("webSocketDebuggerUrl") and not t.get("url", "").startswith("devtools:"):
                        return t["webSocketDebuggerUrl"]
        except Exception:
            pass
        time.sleep(1)
    return None


SCRIPT = """(async () => {
  for (let i = 0; i < 120 && !(window.launcher && window.launcher.checkManagedRuntime); i++)
    await new Promise(r => setTimeout(r, 500));
  if (!window.launcher || !window.launcher.checkManagedRuntime) return {state: 'no-api'};
  const opts = %s;
  let c;
  for (let i = 0; i < 40; i++) {
    try { c = await window.launcher.checkManagedRuntime('%s', opts); break; }
    catch (e) { if (i === 39) return {state: 'check-failed', error: String(e && e.message || e)};
                await new Promise(r => setTimeout(r, 3000)); }
  }
  if (c.installed && !(c.available && c.updateAvailable)) return {state: 'installed'};
  if (!c.available || !c.available.candidateSha256) return {state: c.installed ? 'installed' : 'none', check: c};
  const r = await window.launcher.installManagedRuntime('%s', c.available.candidateSha256, opts);
  return {state: r.success && r.committed ? 'done' : 'failed', result: r};
})()""" % (json.dumps(OPTIONS), FAMILY, FAMILY)


def main():
    port, nexus_pid = None, 0
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == "--port" and i + 1 < len(args):
            port = int(args[i + 1])
        elif a == "--nexus-pid" and i + 1 < len(args):
            nexus_pid = int(args[i + 1])
    if not port:
        print(__doc__)
        return 2
    url = page_url(port, time.time() + 120, nexus_pid)
    if not url:
        log("Nexus Launcher's window didn't come up; install the Standard runtime in its Settings")
        return 1
    log("installing the Standard runtime through Nexus Launcher's own installer")
    notify("Xbox PC: installing Nexus Launcher's game runtime (once). This can take a few minutes.")
    try:
        tools = DevTools(url, 30)
        res = tools.evaluate(SCRIPT, 3600) or {}
    except Exception as e:
        log(f"couldn't install it ({e}); install the Standard runtime in Nexus Launcher's Settings")
        return 1
    state = res.get("state")
    if state in ("done", "installed"):
        log("the Standard runtime is installed" if state == "done" else "the Standard runtime was already installed")
        if state == "done":
            notify("Xbox PC: the game runtime is installed.")
        return 0
    detail = (res.get("result") or {}).get("error") or res.get("error") or json.dumps(res)[:300]
    log(f"Nexus Launcher couldn't install it ({state}: {detail}); install the Standard runtime in its Settings")
    return 1


if __name__ == "__main__":
    sys.exit(main())
