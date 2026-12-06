#!/usr/bin/env python3
"""Xbox PC's password store: a small Secret Service (the standard that
GNOME Keyring and KWallet speak) for Batocera, which ships none.

Nexus Launcher saves your Microsoft sign-in through the Secret Service.
This keeps it in one file, readable only by its owner:
    /userdata/system/add-ons/xboxpc/keyring/secrets.json
There's no wallet password (Batocera has no login to unlock one with), so
the file's permissions are its only protection. Anyone who can read your
Batocera's files can copy it. Remove it to forget every saved sign-in.

Started by Launch-XboxPC.sh on a private D-Bus session bus, only while
Xbox PC runs. Supports both transfer modes of the spec: "plain" and
"dh-ietf1024-sha256-aes128-cbc-pkcs7" (what Nexus Launcher's backend uses).

  xboxpc-keyring.py            serve on $DBUS_SESSION_BUS_ADDRESS
"""
import base64
import hashlib
import hmac
import json
import os
import secrets as rnd
import sys
import time

FILES = os.environ.get("XBOXPC_HOME", "/userdata/system/add-ons/xboxpc")
sys.path.insert(0, os.path.join(FILES, "libs", "python"))
from jeepney import DBusAddress, HeaderFields, MessageType, new_error, new_method_return  # noqa: E402
from jeepney.bus_messages import message_bus  # noqa: E402
from jeepney.io.blocking import open_dbus_connection  # noqa: E402

STORE_DIR = os.environ.get("XBOXPC_KEYRING_DIR", os.path.join(FILES, "keyring"))
STORE = os.path.join(STORE_DIR, "secrets.json")
LOG = os.environ.get("XBOXPC_KEYRING_LOG", "/userdata/system/logs/xboxpc-keyring.log")

NAME = "org.freedesktop.secrets"
ROOT = "/org/freedesktop/secrets"
COLL = ROOT + "/collection/login"
ALIAS_PATHS = {ROOT + "/aliases/default": COLL, ROOT + "/aliases/login": COLL, ROOT + "/aliases/session": COLL}
SVC_IF = "org.freedesktop.Secret.Service"
COLL_IF = "org.freedesktop.Secret.Collection"
ITEM_IF = "org.freedesktop.Secret.Item"
SESS_IF = "org.freedesktop.Secret.Session"
PROPS_IF = "org.freedesktop.DBus.Properties"
ERR_NO_SESSION = "org.freedesktop.Secret.Error.NoSession"
ERR_NO_OBJECT = "org.freedesktop.Secret.Error.NoSuchObject"
ERR_ARGS = "org.freedesktop.DBus.Error.InvalidArgs"
ERR_METHOD = "org.freedesktop.DBus.Error.UnknownMethod"
ERR_FAILED = "org.freedesktop.DBus.Error.Failed"
DH_ALGO = "dh-ietf1024-sha256-aes128-cbc-pkcs7"

# RFC 2409 Second Oakley Group (1024-bit MODP), generator 2: the group the
# Secret Service spec names for its DH transfer mode.
DH_PRIME = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DD"
    "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE65381FFFFFFFFFFFFFFFF", 16)


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%a %b %d %H:%M:%S %Y')}: {msg}\n")
    except OSError:
        pass


# --- AES-128-CBC with PKCS#7 ------------------------------------------------
# Uses the "cryptography" package when the system has it; otherwise a small
# pure-Python AES (secrets here are a few kilobytes at most).

def _aes_tables():
    sbox = [0] * 256
    p = q = 1
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q ^ (((q << 1) | (q >> 7)) & 0xFF) ^ (((q << 2) | (q >> 6)) & 0xFF) \
            ^ (((q << 3) | (q >> 5)) & 0xFF) ^ (((q << 4) | (q >> 4)) & 0xFF)
        sbox[p] = x ^ 0x63
        if p == 1:
            break
    sbox[0] = 0x63
    inv = [0] * 256
    for i, v in enumerate(sbox):
        inv[v] = i
    return sbox, inv


_SBOX, _INV_SBOX = _aes_tables()


def _xt(a):
    return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1


def _mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xt(a)
        b >>= 1
    return r


def _expand(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    rcon = 1
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = [_SBOX[b] for b in t[1:] + t[:1]]
            t[0] ^= rcon
            rcon = _xt(rcon)
        w.append([a ^ b for a, b in zip(w[i - 4], t)])
    return [sum(w[r * 4:r * 4 + 4], []) for r in range(11)]


def _enc_block(rk, s):
    s = [a ^ b for a, b in zip(s, rk[0])]
    for r in range(1, 11):
        s = [_SBOX[b] for b in s]
        s = [s[(i + 4 * (i % 4)) % 16] for i in range(16)]       # ShiftRows (column-major)
        if r != 10:
            n = []
            for c in range(4):
                a = s[4 * c:4 * c + 4]
                n += [_mul(a[0], 2) ^ _mul(a[1], 3) ^ a[2] ^ a[3],
                      a[0] ^ _mul(a[1], 2) ^ _mul(a[2], 3) ^ a[3],
                      a[0] ^ a[1] ^ _mul(a[2], 2) ^ _mul(a[3], 3),
                      _mul(a[0], 3) ^ a[1] ^ a[2] ^ _mul(a[3], 2)]
            s = n
        s = [a ^ b for a, b in zip(s, rk[r])]
    return s


def _dec_block(rk, s):
    s = [a ^ b for a, b in zip(s, rk[10])]
    for r in range(9, -1, -1):
        s = [s[(i - 4 * (i % 4)) % 16] for i in range(16)]       # InvShiftRows
        s = [_INV_SBOX[b] for b in s]
        s = [a ^ b for a, b in zip(s, rk[r])]
        if r != 0:
            n = []
            for c in range(4):
                a = s[4 * c:4 * c + 4]
                n += [_mul(a[0], 14) ^ _mul(a[1], 11) ^ _mul(a[2], 13) ^ _mul(a[3], 9),
                      _mul(a[0], 9) ^ _mul(a[1], 14) ^ _mul(a[2], 11) ^ _mul(a[3], 13),
                      _mul(a[0], 13) ^ _mul(a[1], 9) ^ _mul(a[2], 14) ^ _mul(a[3], 11),
                      _mul(a[0], 11) ^ _mul(a[1], 13) ^ _mul(a[2], 9) ^ _mul(a[3], 14)]
            s = n
    return s


def aes_cbc_encrypt(key, iv, data):
    pad = 16 - len(data) % 16
    data = data + bytes([pad]) * pad
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        e = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        return e.update(data) + e.finalize()
    except ImportError:
        pass
    rk, prev, out = _expand(key), list(iv), bytearray()
    for i in range(0, len(data), 16):
        prev = _enc_block(rk, [a ^ b for a, b in zip(data[i:i + 16], prev)])
        out += bytes(prev)
    return bytes(out)


def aes_cbc_decrypt(key, iv, data):
    if not data or len(data) % 16 or len(iv) != 16:
        raise ValueError("bad ciphertext")
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        d = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        out = d.update(data) + d.finalize()
    except ImportError:
        rk, prev, buf = _expand(key), list(iv), bytearray()
        for i in range(0, len(data), 16):
            block = list(data[i:i + 16])
            buf += bytes(a ^ b for a, b in zip(_dec_block(rk, block), prev))
            prev = block
        out = bytes(buf)
    pad = out[-1]
    if not 1 <= pad <= 16 or out[-pad:] != bytes([pad]) * pad:
        raise ValueError("bad padding")
    return out[:-pad]


def hkdf_sha256_16(ikm):
    prk = hmac.new(b"\0" * 32, ikm, hashlib.sha256).digest()
    return hmac.new(prk, b"\x01", hashlib.sha256).digest()[:16]


# --- the store ----------------------------------------------------------

class Store:
    def __init__(self):
        self.items = {}       # id -> dict(label, attributes, secret, content_type, created, modified)
        self.created = int(time.time())
        self.next_id = 1
        self.load()

    def load(self):
        try:
            with open(STORE, encoding="utf-8") as f:
                data = json.load(f)
            self.created = int(data.get("created", self.created))
            for iid, it in data.get("items", {}).items():
                if iid.isdigit():
                    it["secret"] = base64.b64decode(it.get("secret", ""))
                    self.items[iid] = it
            self.next_id = max([int(i) for i in self.items] + [0]) + 1
            log(f"loaded {len(self.items)} saved item(s)")
        except FileNotFoundError:
            pass
        except Exception as e:
            log(f"couldn't read {STORE} ({e}); starting empty, the old file is kept as secrets.json.bad")
            try:
                os.replace(STORE, STORE + ".bad")
            except OSError:
                pass

    def save(self):
        os.makedirs(STORE_DIR, mode=0o700, exist_ok=True)
        try:
            os.chmod(STORE_DIR, 0o700)
        except OSError:
            pass
        out = {"created": self.created, "items": {}}
        for iid, it in self.items.items():
            d = dict(it)
            d["secret"] = base64.b64encode(it["secret"]).decode()
            out["items"][iid] = d
        tmp = STORE + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(out, f)
        os.replace(tmp, STORE)

    def search(self, attrs):
        return [COLL + "/" + iid for iid, it in sorted(self.items.items(), key=lambda kv: int(kv[0]))
                if all(it["attributes"].get(k) == v for k, v in attrs.items())]

    def item_id(self, path):
        if path.startswith(COLL + "/"):
            iid = path[len(COLL) + 1:]
            if iid in self.items:
                return iid
        return None


class Service:
    def __init__(self):
        self.store = Store()
        self.sessions = {}    # path -> aes key (None for plain)
        self.next_session = 1

    # secrets in and out of the bus
    def unpack_secret(self, secret):
        session, params, value, ctype = secret
        if session not in self.sessions:
            raise KeyError(ERR_NO_SESSION)
        key = self.sessions[session]
        data = bytes(value) if key is None else aes_cbc_decrypt(key, bytes(params), bytes(value))
        return data, ctype or "text/plain"

    def pack_secret(self, session, it):
        key = self.sessions[session]
        if key is None:
            return (session, b"", it["secret"], it.get("content_type", "text/plain"))
        iv = rnd.token_bytes(16)
        return (session, iv, aes_cbc_encrypt(key, iv, it["secret"]), it.get("content_type", "text/plain"))

    # properties
    def props(self, path, iface):
        path = ALIAS_PATHS.get(path, path)
        if path == ROOT and iface == SVC_IF:
            return {"Collections": ("ao", [COLL])}
        if path == COLL and iface == COLL_IF:
            now = max([it["modified"] for it in self.store.items.values()] + [self.store.created])
            return {"Items": ("ao", self.store.search({})), "Label": ("s", "Login"), "Locked": ("b", False),
                    "Created": ("t", self.store.created), "Modified": ("t", now)}
        iid = self.store.item_id(path)
        if iid and iface == ITEM_IF:
            it = self.store.items[iid]
            return {"Locked": ("b", False), "Attributes": ("a{ss}", dict(it["attributes"])),
                    "Label": ("s", it["label"]), "Created": ("t", it["created"]), "Modified": ("t", it["modified"])}
        return None

    def set_prop(self, path, iface, name, value):
        path = ALIAS_PATHS.get(path, path)
        iid = self.store.item_id(path)
        sig, val = value
        if iid and iface == ITEM_IF and name == "Label" and sig == "s":
            self.store.items[iid]["label"] = val
        elif iid and iface == ITEM_IF and name == "Attributes" and sig == "a{ss}":
            self.store.items[iid]["attributes"] = dict(val)
        elif path == COLL and iface == COLL_IF and name == "Label":
            return
        else:
            raise KeyError(ERR_ARGS)
        self.store.items[iid]["modified"] = int(time.time())
        self.store.save()

    # method calls: returns (signature, body)
    def call(self, path, iface, member, body):
        path = ALIAS_PATHS.get(path, path)
        if iface == PROPS_IF or (iface is None and member in ("Get", "GetAll", "Set")):
            if member == "Get":
                p = self.props(path, body[0])
                if p is None or body[1] not in p:
                    raise KeyError(ERR_ARGS)
                return "v", (p[body[1]],)
            if member == "GetAll":
                return "a{sv}", (self.props(path, body[0]) or {},)
            if member == "Set":
                self.set_prop(path, body[0], body[1], body[2])
                return "", ()
        if iface == "org.freedesktop.DBus.Introspectable" and member == "Introspect":
            return "s", ('<!DOCTYPE node PUBLIC "-//freedesktop//DTD D-BUS Object Introspection 1.0//EN" '
                         '"http://www.freedesktop.org/standards/dbus/1.0/introspect.dtd">\n<node/>',)
        if iface == "org.freedesktop.DBus.Peer":
            return ("", ()) if member == "Ping" else ("s", ("0" * 32,))

        if path == ROOT:
            if member == "OpenSession":
                algo, (sig, value) = body
                spath = f"{ROOT}/session/s{self.next_session}"
                self.next_session += 1
                if algo == "plain":
                    self.sessions[spath] = None
                    return "vo", (("s", ""), spath)
                if algo == DH_ALGO and sig == "ay":
                    priv = int.from_bytes(rnd.token_bytes(128), "big") % (DH_PRIME - 2) + 1
                    pub = pow(2, priv, DH_PRIME)
                    shared = pow(int.from_bytes(bytes(value), "big"), priv, DH_PRIME)
                    self.sessions[spath] = hkdf_sha256_16(shared.to_bytes(128, "big"))
                    return "vo", (("ay", pub.to_bytes(128, "big")), spath)
                raise KeyError("org.freedesktop.DBus.Error.NotSupported")
            if member == "SearchItems":
                return "aoao", (self.store.search(body[0]), [])
            if member == "Unlock":
                return "aoo", (list(body[0]), "/")
            if member == "Lock":
                return "aoo", ([], "/")
            if member == "GetSecrets":
                items, session = body
                if session not in self.sessions:
                    raise KeyError(ERR_NO_SESSION)
                out = {}
                for p in items:
                    iid = self.store.item_id(p)
                    if iid:
                        out[p] = self.pack_secret(session, self.store.items[iid])
                return "a{o(oayays)}", (out,)
            if member == "ReadAlias":
                return "o", (COLL if body[0] in ("default", "login", "session") else "/",)
            if member == "SetAlias":
                return "", ()
            if member == "CreateCollection":
                return "oo", (COLL, "/")
            if member == "LockService":
                return "", ()
        elif path == COLL:
            if member == "SearchItems":
                return "ao", (self.store.search(body[0]),)
            if member == "CreateItem":
                props, secret, replace = body
                attrs = dict(props.get("org.freedesktop.Secret.Item.Attributes", ("a{ss}", {}))[1])
                label = props.get("org.freedesktop.Secret.Item.Label", ("s", ""))[1]
                data, ctype = self.unpack_secret(secret)
                now = int(time.time())
                existing = self.store.search(attrs) if replace else []
                if existing:
                    iid = self.store.item_id(existing[0])
                    it = self.store.items[iid]
                    it.update(label=label, secret=data, content_type=ctype, modified=now)
                else:
                    iid = str(self.store.next_id)
                    self.store.next_id += 1
                    self.store.items[iid] = {"label": label, "attributes": attrs, "secret": data,
                                             "content_type": ctype, "created": now, "modified": now}
                self.store.save()
                log(f"saved item {iid} ({label or 'no label'})")
                return "oo", (COLL + "/" + iid, "/")
            if member == "Delete":
                return "o", ("/",)
        elif path.startswith(ROOT + "/session/"):
            if member == "Close":
                self.sessions.pop(path, None)
                return "", ()
        else:
            iid = self.store.item_id(path)
            if iid is None:
                raise KeyError(ERR_NO_OBJECT)
            it = self.store.items[iid]
            if member == "GetSecret":
                if body[0] not in self.sessions:
                    raise KeyError(ERR_NO_SESSION)
                return "(oayays)", (self.pack_secret(body[0], it),)
            if member == "SetSecret":
                data, ctype = self.unpack_secret(body[0])
                it.update(secret=data, content_type=ctype, modified=int(time.time()))
                self.store.save()
                return "", ()
            if member == "Delete":
                del self.store.items[iid]
                self.store.save()
                log(f"deleted item {iid}")
                return "o", ("/",)
        raise KeyError(ERR_METHOD)


def main():
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        print("DBUS_SESSION_BUS_ADDRESS isn't set", file=sys.stderr)
        return 1
    conn = open_dbus_connection(bus="SESSION")
    reply = conn.send_and_get_reply(message_bus.RequestName(NAME, 4))   # 4 = do not queue
    if reply.body[0] not in (1, 4):
        log("another password store already owns org.freedesktop.secrets; not starting")
        return 0
    svc = Service()
    log(f"serving org.freedesktop.secrets ({STORE})")
    while True:
        msg = conn.receive()
        if msg.header.message_type != MessageType.method_call:
            continue
        f = msg.header.fields
        path, iface, member = f.get(HeaderFields.path), f.get(HeaderFields.interface), f.get(HeaderFields.member)
        try:
            sig, body = svc.call(path, iface, member, msg.body)
            conn.send(new_method_return(msg, sig, body))
        except KeyError as e:
            name = e.args[0] if e.args and str(e.args[0]).startswith("org.") else ERR_FAILED
            conn.send(new_error(msg, name, "s", (f"{member} on {path} failed",)))
        except Exception as e:
            log(f"{member} on {path} failed: {e!r}")
            conn.send(new_error(msg, ERR_FAILED, "s", (str(e),)))


if __name__ == "__main__":
    sys.exit(main())
