"""Har 3 min MongoDB check; shield 5 min ya kam bachi ho tabhi game login."""
import base64, hmac, json, os, re, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pymongo import MongoClient

for name in ("IGG_ID", "DEVICE_UUID", "ACCESS_KEY", "ADMIN_NAME", "MONGO_URI", "PANEL_PASSWORD"):
    if not os.environ.get(name):
        raise SystemExit(f"set {name}")
env = os.environ.get
SECRETS = [env("ACCESS_KEY"), env("DEVICE_UUID")]
KEY = {"_id": env("IGG_ID")}
WAKE = threading.Event()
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


PAGE = """<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Shield Bot</title>
<style>body{font:16px system-ui;max-width:420px;margin:auto;padding:16px;color-scheme:light dark}
td{padding:6px 12px 6px 0;border-bottom:1px solid #8884}button{font:inherit;padding:10px 20px;margin:12px 0}</style>
<h2>Shield Bot</h2><table id=t></table><button id=b>...</button>
<script>
let on = true;
const when = s => s ? new Date(s * 1000).toLocaleString() : "-";
async function load() {
  const d = await (await fetch("/api")).json();
  on = d.auto_shield !== false;
  const left = Math.max(0, Math.floor(((d.shield_ends || 0) - Date.now() / 1000) / 60));
  const rows = [["Shield bacha", Math.floor(left / 60) + "h " + left % 60 + "m"],
    ["Shield khatam", when(d.shield_ends)], ["Last Mongo check", when(d.last_check)],
    ["Last game login", when(d.last_login)], ["Login result", d.last_result || "-"],
    ["Resource data ka time", when(d.resources_at)], ...Object.entries(d.resources || {})];
  t.replaceChildren(...rows.map(r => {
    const tr = document.createElement("tr");
    r.forEach(v => tr.insertCell().textContent = v);
    return tr;
  }));
  b.textContent = "Auto Shield: " + (on ? "ON (band karo)" : "OFF (chalu karo)");
}
b.onclick = async () => {
  await fetch("/toggle", {method: "POST", headers: {"X-Auto-Shield": on ? "off" : "on"}});
  load();
};
load(); setInterval(load, 15000);
</script>"""


class Panel(BaseHTTPRequestHandler):
    def send(self, code, body, kind="text/plain", extra=()):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        for name, value in extra:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body.encode())

    def allowed(self):
        good = base64.b64encode(f'admin:{env("PANEL_PASSWORD")}'.encode()).decode()
        if hmac.compare_digest(self.headers.get("Authorization", "").encode(), f"Basic {good}".encode()):
            return True
        self.send(401, "login", extra=[("WWW-Authenticate", 'Basic realm="bot"')])
        return False

    def do_GET(self):
        if self.path == "/health":
            self.send(200, "ok")
        elif not self.allowed():
            return
        elif self.path == "/api":
            self.send(200, json.dumps(state.find_one(KEY) or {}), "application/json")
        else:
            self.send(200, PAGE, "text/html")

    def do_POST(self):
        value = self.headers.get("X-Auto-Shield")
        if not self.allowed():
            return
        if self.path != "/toggle" or value not in ("on", "off"):
            return self.send(400, "bad request")
        save(auto_shield=value == "on")
        WAKE.set()
        self.send(200, "ok")

    def log_message(self, *args):
        pass


def save(**fields):
    state.update_one(KEY, {"$set": fields}, upsert=True)


def session():
    """Ek login. Shield ke bache seconds return karta hai, fail ho to None."""
    try:
        out = subprocess.run(["./client", "config.cfg"], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=90).stdout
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
    with open("config.cfg", "w") as f:
        f.write(CONFIG)
    first, fails, retry_at = True, 0, 0
    while True:
        try:
            doc = state.find_one(KEY) or {}
            save(last_check=time.time())
            ends = doc.get("shield_ends", 0)
            left = int(ends - time.time())
            print(f"Shield bacha (Mongo): {max(left, 0) // 60} min", flush=True)
            # start par ek login, uske baad sirf jab 5 min ya kam bache
            if doc.get("auto_shield", True) and (first or left <= 300) and time.time() >= retry_at:
                first = False
                save(last_login=time.time())
                result = session()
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
