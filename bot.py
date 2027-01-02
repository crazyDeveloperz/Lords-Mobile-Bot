"""Har 3 min MongoDB check; shield 5 min ya kam bachi ho tabhi game login."""
import hashlib, hmac, json, os, re, subprocess, threading, time
from urllib.parse import parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pymongo import MongoClient

from ui import LOGIN, PANEL

for name in ("IGG_ID", "DEVICE_UUID", "ACCESS_KEY", "ADMIN_NAME", "MONGO_URI", "PANEL_PASSWORD"):
    if not os.environ.get(name):
        raise SystemExit(f"set {name}")
env = os.environ.get
SECRETS = [env("ACCESS_KEY"), env("DEVICE_UUID")]
KEY = {"_id": env("IGG_ID")}
WAKE = threading.Event()
RESET = threading.Event()  # ON / priority save par turant check
state = None  # MongoDB collection

NAMES = ["4H", "8H", "12H", "1D", "3D", "7D", "14D"]
DEFAULT_PRIORITY = ["4H", "8H", "1D"]
CONFIG = f"""server.addr = {env("SERVER_ADDR", "192.243.44.63")}
server.port = {env("SERVER_PORT", "5999")}
client.version_major = {env("VERSION_MAJOR", "2")}
client.version_minor = {env("VERSION_MINOR", "214")}
client.version_patch = {env("VERSION_PATCH", "328")}
client.language_code = 1
data.path = ./data/
admin.name = {env("ADMIN_NAME").split(",")[0]}
account.igg_id = {env("IGG_ID")}
account.device_uuid = {env("DEVICE_UUID")}
account.access_key = {env("ACCESS_KEY")}
command.prefix = $
protection.enabled = false
alliance.auto_help = false
alliance.auto_open_gifts = false
"""


def sign(expiry):
    return hmac.new(env("PANEL_PASSWORD").encode(), expiry.encode(), hashlib.sha256).hexdigest()


def save(**fields):
    state.update_one(KEY, {"$set": fields}, upsert=True)


class Panel(BaseHTTPRequestHandler):
    def send(self, code, body="", kind="text/html", extra=()):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        for name, value in extra:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body.encode())

    def redirect(self, cookie, age):
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        self.send(303, extra=[("Location", "/"),
                  ("Set-Cookie", f"s={cookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age={age}{secure}")])

    def logged_in(self):
        m = re.search(r"(?:^|; )s=(\d+)\.([0-9a-f]{64})", self.headers.get("Cookie", ""))
        return bool(m) and int(m[1]) > time.time() and hmac.compare_digest(m[2], sign(m[1]))

    def do_GET(self):
        if self.path == "/health":
            self.send(200, "ok", "text/plain")
        elif self.path == "/logout":
            self.redirect("", 0)
        elif self.path == "/api":
            if not self.logged_in():
                return self.send(401)
            doc = state.find_one(KEY) or {}
            data = {k: doc.get(k) for k in ("shield_ends", "last_check", "last_login", "ok", "last_result", "detail", "bag", "fails")}
            data["auto_shield"] = doc.get("auto_shield", True)
            data["priority"] = doc.get("priority") or DEFAULT_PRIORITY
            self.send(200, json.dumps(data), "application/json")
        else:
            self.send(200, PANEL if self.logged_in() else LOGIN)

    def do_POST(self):
        if self.path == "/login":
            size = min(int(self.headers.get("Content-Length", 0)), 2048)
            given = parse_qs(self.rfile.read(size).decode(errors="replace")).get("password", [""])[0]
            if hmac.compare_digest(given.encode(), env("PANEL_PASSWORD").encode()):
                expiry = str(int(time.time()) + 604800)
                return self.redirect(f"{expiry}.{sign(expiry)}", 604800)
            time.sleep(2)
            return self.send(401, LOGIN.replace("<!--ERR-->", '<p class="err">Galat password</p>'))
        if not self.logged_in():
            return self.send(401)
        value = self.headers.get("X-Value", "")
        if self.path == "/toggle" and value in ("on", "off"):
            save(auto_shield=value == "on")
        elif self.path == "/priority":
            picked = list(dict.fromkeys(value.split(",")))
            if not picked or any(n not in NAMES for n in picked):
                return self.send(400)
            save(priority=picked)
        else:
            return self.send(400)
        if value != "off":
            RESET.set()
        WAKE.set()
        self.send(200, "ok", "text/plain")

    def log_message(self, *args):
        pass


def clean(text):
    for secret in SECRETS:
        text = text.replace(secret, "***")
    return text


def reason(text, code):
    """(ok, wajah, detail)"""
    ended = re.search(r"\[RESULT\] ends_in=(\d+)", text)
    if ended:
        return True, "Shield lag gayi" if "[INFO] Using" in text else "Shield pehle se active hai", ""
    tail = " | ".join([l.strip() for l in text.splitlines() if l.strip() and not l.startswith("[TX]")][-4:])[-400:]
    status = re.search(r"\[USEITEM\] status=(\d+)", text)
    if "[LOGIN] ok" not in text:
        if "session expired" in text:
            why = "Login fail: session expire, ACCESS_KEY dobara nikalo"
        elif code is None:
            why = "Login fail: 90s tak server se jawab nahi aaya"
        else:
            why = "Login fail: ACCESS_KEY, IGG_ID, DEVICE_UUID ya game version check karo"
    elif "[NODATA]" in text:
        why = "Login hua, par shield/bag data server se nahi aaya"
    elif "Bag mein shield nahi hai" in text:
        why = "Selected type ki shield bag me nahi hai"
    elif status and status[1] != "0":
        why = f"Server ne shield reject ki (status {status[1]}). Battle Fury check karo"
    elif "[INFO] Using" in text:
        why = "Shield request bheji, par confirmation nahi aaya"
    else:
        why = "Login ke baad connection toota (kahin aur login to nahi?)"
    return False, why, tail


def session(priority):
    """Ek login. (bache seconds ya None, ok, wajah, detail, bag)"""
    with open("config.cfg", "w") as f:
        f.write(CONFIG + "protection.shield_priority = " + ", ".join("SHIELD_" + n for n in priority) + "\n")
    code = None
    try:
        r = subprocess.run(["stdbuf", "-oL", "./client"], capture_output=True, text=True,
                           errors="replace", timeout=90)
        text, code = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        text = (e.stdout or b"").decode(errors="replace") + (e.stderr or b"").decode(errors="replace")
    except OSError as e:
        text = "client start nahi hua: " + type(e).__name__
    text = clean(text)
    print(text, flush=True)
    found = re.findall(r"\[RESULT\] ends_in=(\d+)", text)
    bag = re.search(r"\[BAG\] (.+)", text)
    return (int(found[-1]) if found else None, *reason(text, code), bag[1] if bag else None)


def main():
    global state
    state = MongoClient(env("MONGO_URI"))[env("MONGO_DB", "lmbot")].state
    server = ThreadingHTTPServer(("0.0.0.0", int(env("PORT", "8000"))), Panel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.makedirs("data", exist_ok=True)
    fails, retry_at, forced = 0, 0, False
    while True:
        pause = 180
        try:
            if RESET.is_set():
                RESET.clear()
                fails, retry_at, forced = 0, 0, True
            doc = state.find_one(KEY) or {}
            left = int(doc.get("shield_ends", 0) - time.time())
            on = doc.get("auto_shield", True)
            save(last_check=time.time())
            print(f"Shield bacha (Mongo): {max(left, 0) // 60} min, Auto Shield {'ON' if on else 'OFF'}", flush=True)
            # login: 5 min ya kam bache, ya panel se ON / priority save
            if on and time.time() >= retry_at and (forced or left <= 300):
                forced = False
                save(last_login=time.time())
                result, ok, why, detail, bag = session(doc.get("priority") or DEFAULT_PRIORITY)
                fields = {"ok": ok, "last_result": why, "detail": detail}
                if bag:
                    fields["bag"] = bag
                if result is None:
                    fails += 1
                    # bag khali: 1h. Warna 2, 5, 15, 30 min
                    wait = 3600 if why.startswith("Selected") else (120, 300, 900, 1800)[min(fails, 4) - 1]
                    retry_at = time.time() + wait
                    fields["fails"] = ([{"at": time.time(), "why": why}] + doc.get("fails", []))[:5]
                else:
                    fails, retry_at, left = 0, 0, result
                    fields["shield_ends"] = time.time() + result
                save(**fields)
            if left > 300:
                pause = min(pause, left - 300 + 1)
            elif retry_at > time.time():
                pause = min(pause, retry_at - time.time() + 1)
        except Exception as e:
            print("Error:", type(e).__name__, flush=True)
        WAKE.wait(pause)
        WAKE.clear()


if __name__ == "__main__":
    main()
