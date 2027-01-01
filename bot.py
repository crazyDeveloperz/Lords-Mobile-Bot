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
CHECK_NOW = threading.Event()  # panel se Auto Shield ON hua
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
protection.shield_priority = SHIELD_4H, SHIELD_8H, SHIELD_12H, SHIELD_1D, SHIELD_3D, SHIELD_7D, SHIELD_14D
"""


def sign(expiry):
    return hmac.new(env("PANEL_PASSWORD").encode(), expiry.encode(), hashlib.sha256).hexdigest()


def setting(doc, key):
    default = env("AUTO_HELP", "true") if key == "auto_help" else "true"
    return doc.get(key, default == "true")


class Panel(BaseHTTPRequestHandler):
    def send(self, code, body="", kind="text/html", extra=()):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        for name, value in extra:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body.encode())

    def redirect(self, cookie=None, age=0):
        extra = [("Location", "/")]
        if cookie is not None:
            secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
            extra.append(("Set-Cookie", f"s={cookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age={age}{secure}"))
        self.send(303, extra=extra)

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
            data = {k: doc.get(k) for k in ("shield_ends", "last_login", "last_result", "resources", "resources_at")}
            data.update({k: setting(doc, k) for k in ("auto_shield", "auto_help")})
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
        key, value = self.headers.get("X-Key"), self.headers.get("X-Value")
        if self.path != "/toggle" or key not in ("auto_shield", "auto_help") or value not in ("on", "off"):
            return self.send(400)
        save(**{key: value == "on"})
        if key == "auto_shield" and value == "on":
            CHECK_NOW.set()
        WAKE.set()
        self.send(200, "ok", "text/plain")

    def log_message(self, *args):
        pass


def save(**fields):
    state.update_one(KEY, {"$set": fields}, upsert=True)


def session(doc, quiet):
    """Ek login. Shield ke bache seconds return karta hai, fail ho to None."""
    with open("config.cfg", "w") as f:
        f.write(CONFIG
                + f"alliance.auto_help = {str(setting(doc, 'auto_help')).lower()}\n"
                + "alliance.auto_open_gifts = false\n")
    flags = dict(os.environ)
    if not setting(doc, "auto_shield"):
        flags["NO_SHIELD"] = "1"
    if quiet:
        flags["QUIET"] = "1"
    try:
        out = subprocess.run(["./client", "config.cfg"], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=90, env=flags).stdout
    except subprocess.TimeoutExpired as e:
        out = e.stdout or b""
    text = out.decode(errors="replace")
    for secret in SECRETS:
        text = text.replace(secret, "***")
    print(text, flush=True)
    resources = dict(re.findall(r"^\[RESOURCE\] (\w+)\s*= (\S+)", text, re.M))
    if resources:
        resources = {("STONE" if k == "ROCK" else k): v for k, v in resources.items()}
        save(resources=resources, resources_at=time.time())
    found = re.findall(r"^\[RESULT\] ends_in=(\d+)", text, re.M)
    return int(found[-1]) if found else None


def main():
    global state
    state = MongoClient(env("MONGO_URI"))[env("MONGO_DB", "lmbot")].state
    server = ThreadingHTTPServer(("0.0.0.0", int(env("PORT", "8000"))), Panel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.makedirs("data", exist_ok=True)
    first, fails, retry_at = True, 0, 0
    every = int(env("EXTRA_LOGIN_MIN", "60")) * 60  # har 1h asli shield check + help, 0 = band
    while True:
        try:
            doc = state.find_one(KEY) or {}
            save(last_check=time.time())
            ends = doc.get("shield_ends", 0)
            left = int(ends - time.time())
            print(f"Shield bacha (Mongo): {max(left, 0) // 60} min", flush=True)
            # start par ek login, uske baad sirf jab 5 min ya kam bache
            shield = setting(doc, "auto_shield")
            helping = setting(doc, "auto_help")
            forced = CHECK_NOW.is_set()
            CHECK_NOW.clear()
            if forced:
                fails, retry_at = 0, 0  # purana backoff hatao
            need = shield and (forced or left <= 300)
            extra = every and (shield or helping) and time.time() - doc.get("last_login", 0) >= every
            start = first and (shield or helping)
            if (start or need or extra) and time.time() >= retry_at:
                first = False
                save(last_login=time.time())
                result = session(doc, quiet=not (need or start))
                save(last_result="OK" if result is not None else "FAIL (log dekho)")
                if result is None:
                    # fail hone par 3, 6, 12, max 30 min baad dobara
                    retry_at = time.time() + min(180 * 2 ** fails, 1800) - 5
                    fails += 1
                else:
                    fails, retry_at = 0, 0
                    save(shield_ends=time.time() + result)
        except Exception as e:
            print("Error:", type(e).__name__, flush=True)
        WAKE.wait(180)
        WAKE.clear()


if __name__ == "__main__":
    main()
