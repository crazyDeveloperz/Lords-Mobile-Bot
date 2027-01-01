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
RESET = threading.Event()  # toggle ON par purana retry wait hatao
state = None  # MongoDB collection

# shield_priority: chhoti se badi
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
protection.shield_priority = SHIELD_4H, SHIELD_8H, SHIELD_1D, SHIELD_12H, SHIELD_3D, SHIELD_7D, SHIELD_14D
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
            data = {k: doc.get(k) for k in ("shield_ends", "last_login", "last_result")}
            data["auto_shield"] = doc.get("auto_shield", True)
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
        value = self.headers.get("X-Value")
        if self.path != "/toggle" or value not in ("on", "off"):
            return self.send(400)
        save(auto_shield=value == "on")
        if value == "on":
            RESET.set()
        WAKE.set()
        self.send(200, "ok", "text/plain")

    def log_message(self, *args):
        pass


def session():
    """Ek login. (shield ke bache seconds ya None, result text) return karta hai."""
    try:
        out = subprocess.run(["./client", "config.cfg"], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=90).stdout
    except subprocess.TimeoutExpired as e:
        out = e.stdout or b""
    text = out.decode(errors="replace")
    for secret in SECRETS:
        text = text.replace(secret, "***")
    print(text, flush=True)
    found = re.findall(r"^\[RESULT\] ends_in=(\d+)", text, re.M)
    if found:
        return int(found[-1]), "OK"
    if "Bag mein shield nahi hai" in text:
        return None, "Bag me shield nahi hai"
    return None, "FAIL (log dekho)"


def main():
    global state
    state = MongoClient(env("MONGO_URI"))[env("MONGO_DB", "lmbot")].state
    server = ThreadingHTTPServer(("0.0.0.0", int(env("PORT", "8000"))), Panel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.makedirs("data", exist_ok=True)
    with open("config.cfg", "w") as f:
        f.write(CONFIG)
    fails, retry_at = 0, 0
    while True:
        pause = 180
        try:
            if RESET.is_set():
                RESET.clear()
                fails, retry_at = 0, 0
            doc = state.find_one(KEY) or {}
            left = int(doc.get("shield_ends", 0) - time.time())
            on = doc.get("auto_shield", True)
            print(f"Shield bacha (Mongo): {max(left, 0) // 60} min, Auto Shield {'ON' if on else 'OFF'}", flush=True)
            # login sirf jab 5 min ya kam bache
            if on and left <= 300 and time.time() >= retry_at:
                save(last_login=time.time())
                result, note = session()
                save(last_result=note)
                if result is None:
                    # baar baar login na ho: 5, 15, 30, phir 60 min
                    wait = 3600 if note.startswith("Bag") else (300, 900, 1800, 3600)[min(fails, 3)]
                    retry_at = time.time() + wait
                    fails += 1
                    print(f"Agla try {wait // 60} min baad", flush=True)
                else:
                    fails, retry_at = 0, 0
                    left = result
                    save(shield_ends=time.time() + result)
            # 5 min wale time par sahi se jaago
            if left > 300:
                pause = min(pause, left - 300 + 1)
        except Exception as e:
            print("Error:", type(e).__name__, flush=True)
        WAKE.wait(pause)
        WAKE.clear()


if __name__ == "__main__":
    main()
