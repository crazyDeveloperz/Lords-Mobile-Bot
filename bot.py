"""Har 3 min MongoDB check; shield 5 min ya kam bachi ho tabhi game login."""
import os, re, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer

from pymongo import MongoClient

for name in ("IGG_ID", "DEVICE_UUID", "ACCESS_KEY", "ADMIN_NAME", "MONGO_URI"):
    if not os.environ.get(name):
        raise SystemExit(f"set {name}")
env = os.environ.get
SECRETS = [env("ACCESS_KEY"), env("DEVICE_UUID")]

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


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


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
    found = re.findall(r"^\[RESULT\] ends_in=(\d+)", text, re.M)
    return int(found[-1]) if found else None


def main():
    server = HTTPServer(("0.0.0.0", int(env("PORT", "8000"))), Health)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.makedirs("data", exist_ok=True)
    with open("config.cfg", "w") as f:
        f.write(CONFIG)
    state = MongoClient(env("MONGO_URI"))[env("MONGO_DB", "lmbot")].state
    key = {"_id": env("IGG_ID")}
    first, fails, retry_at = True, 0, 0
    while True:
        try:
            ends = (state.find_one(key) or {}).get("shield_ends", 0)
            left = int(ends - time.time())
            print(f"Shield bacha (Mongo): {max(left, 0) // 60} min", flush=True)
            # start par ek login, uske baad sirf jab 5 min ya kam bache
            if (first or left <= 300) and time.time() >= retry_at:
                first = False
                result = session()
                if result is None:
                    # fail hone par 3, 6, 12, max 30 min baad dobara
                    retry_at = time.time() + min(180 * 2 ** fails, 1800) - 5
                    fails += 1
                else:
                    fails, retry_at = 0, 0
                    state.update_one(key, {"$set": {"shield_ends": time.time() + result}}, upsert=True)
        except Exception as e:
            print("Error:", type(e).__name__, flush=True)
        time.sleep(180)


if __name__ == "__main__":
    main()
