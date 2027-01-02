"""Game me 24/7 online; disconnect ho to 10 min baad dobara login."""
import hashlib, hmac, json, os, queue, re, subprocess, threading, time, urllib.request
from collections import deque
from urllib.parse import parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pymongo import MongoClient

from ui import LOGIN, PANEL

if not os.path.exists("/etc/resolv.conf"):  # Termux: mongodb+srv ke liye DNS
    import dns.resolver
    dns.resolver.default_resolver = dns.resolver.Resolver(configure=False)
    dns.resolver.default_resolver.nameservers = ["8.8.8.8", "1.1.1.1"]

for name in ("IGG_ID", "DEVICE_UUID", "ACCESS_KEY", "ADMIN_NAME", "MONGO_URI", "PANEL_PASSWORD"):
    if not os.environ.get(name):
        raise SystemExit(f"set {name}")
env = os.environ.get
SECRETS = [env("ACCESS_KEY"), env("DEVICE_UUID")]
KEY = {"_id": env("IGG_ID")}
WAKE = threading.Event()
RETRY = 600  # disconnect ke baad 10 min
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
            data = {k: doc.get(k) for k in ("shield_ends", "last_check", "last_login", "ok", "last_result", "detail", "bag", "fails", "state", "next_login")}
            data["auto_shield"] = doc.get("auto_shield", True)
            data["online"] = doc.get("online", True)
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
        elif self.path == "/online" and value in ("on", "off"):
            save(online=value == "on")
        elif self.path == "/priority":
            picked = list(dict.fromkeys(value.split(",")))
            if not picked or any(n not in NAMES for n in picked):
                return self.send(400)
            save(priority=picked)
        else:
            return self.send(400)
        WAKE.set()
        self.send(200, "ok", "text/plain")

    def log_message(self, *args):
        pass


def clean(text):
    for secret in SECRETS:
        text = text.replace(secret, "***")
    return text


def control():
    """Panel ki settings client ko do. Online OFF ho to False."""
    doc = state.find_one(KEY) or {}
    value = ",".join(doc.get("priority") or DEFAULT_PRIORITY) if doc.get("auto_shield", True) else "off"
    with open("data/control.tmp", "w") as f:
        f.write(value)
    os.replace("data/control.tmp", "data/control.txt")
    return doc.get("online", True)


def fail(why, tail):
    doc = state.find_one(KEY) or {}
    save(ok=False, last_result=why, detail=" | ".join(tail)[-400:],
         fails=([{"at": time.time(), "why": why}] + doc.get("fails", []))[:5])


WHY = {"silent": "Server se 3 min tak jawab nahi aaya", "nodata": "Shield/bag data nahi aaya",
       "noconfirm": "Shield request bheji, confirmation nahi aaya",
       "nobag": "Selected type ki shield bag me nahi hai"}


def run_client():
    """Client chalta rahe tab tak yahin. Disconnect ki wajah return karta hai."""
    with open("config.cfg", "w") as f:
        f.write(CONFIG)
    save(state="Login ho raha hai", last_login=time.time(), next_login=None)
    p = subprocess.Popen(["stdbuf", "-oL", "./client", "config.cfg"], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, errors="replace")
    lines = queue.Queue()

    def reader():
        for line in p.stdout:
            lines.put(line)
        lines.put(None)

    threading.Thread(target=reader, daemon=True).start()
    tail, logged, why, quiet = deque(maxlen=6), False, None, time.time()
    online_at = 0
    try:
        while True:
            try:
                if not control():
                    return None, tail
            except Exception as e:  # Mongo down ho to bhi client chalta rahe
                print("Error:", type(e).__name__, flush=True)
            if time.time() - quiet > 180:
                return why or ("Connection atak gaya" if logged else "Login fail: server se jawab nahi"), tail
            try:
                line = lines.get(timeout=5)
            except queue.Empty:
                continue
            if line is None:
                break
            quiet = time.time()
            line = clean(line.strip())
            if not line or line.startswith("[TX]"):
                continue
            print(line, flush=True)
            tail.append(line)
            try:
                if line == "[LOGIN] ok":
                    logged, online_at = True, time.time()
                    save(state="Online", ok=True, last_result="Login ho gaya", detail="")
                elif m := re.match(r"\[STATUS\] ends_in=(\d+)", line):
                    save(shield_ends=time.time() + int(m[1]), last_check=time.time())
                elif line.startswith("[BAG] "):
                    save(bag=line[6:])
                elif line == "[USED] ok":
                    why = None
                    save(ok=True, last_result="Shield lag gayi", detail="")
                elif m := re.match(r"\[USEITEM\] status=(\d+)", line):
                    if m[1] != "0":
                        why = f"Server ne shield reject ki (status {m[1]}). Battle Fury check karo"
                elif m := re.match(r"\[FAIL\] (\w+)", line):
                    why = why if m[1] == "noconfirm" and why else WHY.get(m[1], m[1])
                    fail(why, tail)
                    if m[1] != "nobag":  # ye process ab band hoga
                        p.wait(timeout=10)
                        return "logged", tail
            except Exception as e:
                print("Error:", type(e).__name__, flush=True)
        if logged:
            return f"Login ke {int(time.time() - online_at)}s baad server ne disconnect kiya", tail
        if any("session expired" in t for t in tail):
            return "Login fail: session expire, ACCESS_KEY dobara nikalo", tail
        return "Login fail: ACCESS_KEY, IGG_ID, DEVICE_UUID ya game version check karo", tail
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()


def auto_ping():
    domain = env("KOYEB_PUBLIC_DOMAIN")
    url = env("PING_URL") or (f"https://{domain}/health" if domain else None)
    print("Auto ping:", url or "band (PING_URL set karo)", flush=True)
    while url:
        time.sleep(240)
        try:
            urllib.request.urlopen(url, timeout=20).close()
        except Exception as e:
            print("Ping fail:", type(e).__name__, flush=True)


def main():
    global state
    state = MongoClient(env("MONGO_URI"))[env("MONGO_DB", "lmbot")].state
    server = ThreadingHTTPServer(("0.0.0.0", int(env("PORT", "8000"))), Panel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=auto_ping, daemon=True).start()
    os.makedirs("data", exist_ok=True)
    retry_at = 0
    while True:
        try:
            if not control():
                retry_at = 0
                save(state="Band (panel se OFF)", next_login=None)
            elif time.time() >= retry_at:
                why, tail = run_client()
                if why:
                    if why != "logged":
                        fail(why, tail)
                    retry_at = time.time() + RETRY
                    save(state="Offline", next_login=retry_at)
                else:
                    continue
        except Exception as e:
            print("Error:", type(e).__name__, flush=True)
            retry_at = time.time() + 60
        WAKE.wait(10)
        WAKE.clear()


if __name__ == "__main__":
    main()
