"""Live web panel: runs the bot and shows its output."""
import asyncio, base64, collections, hmac, os, re, time

from aiohttp import web
from pymongo import AsyncMongoClient

PASSWORD = os.environ.get("PANEL_PASSWORD", "")
SECRETS = [v for k in ("ACCESS_KEY", "DEVICE_UUID", "MONGO_URI") if (v := os.environ.get(k))]
LOGS = collections.deque(maxlen=300)
STATE = {"running": False, "started": time.time(), "last_shield": "-", "shield_ends": None}
# Only these are shown on the page; keys and passwords are never listed
DEFAULTS = {
    "SHIELD_ALWAYS_ON": "true", "SHIELD_RENEW_MINUTES": "5",
    "SHIELD_PRIORITY": "ALL", "SHIELD_SMALLEST_FIRST": "true",
    "SHIELD_ON_ATTACK": "true", "SHIELD_ON_SCOUT": "true",
    "AUTO_HELP": "false", "AUTO_GIFTS": "false",
    "COMMAND_PREFIX": "$", "COMMAND_INPUT": "GUILD", "COMMAND_OUTPUT": "MAIL",
    "SERVER_ADDR": "192.243.44.63", "SERVER_PORT": "5999",
    "VERSION_MAJOR": "2", "VERSION_MINOR": "214", "VERSION_PATCH": "328",
}
CONFIG = {k: os.environ.get(k) or v for k, v in DEFAULTS.items()}

PAGE = """<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>LM Bot Panel</title>
<style>body{background:#0f172a;color:#e2e8f0;font:14px monospace;margin:16px}
pre{white-space:pre-wrap;word-break:break-all;background:#1e293b;padding:12px;border-radius:8px}</style>
<h2>LM Bot Panel</h2><p id="s">Loading...</p><h3 id="t"></h3><pre id="c"></pre><h3>Logs</h3><pre id="l"></pre>
<script>
async function tick(){
  try{
    const r = await fetch("api"); if(!r.ok) throw new Error(r.status);
    const d = await r.json();
    s.textContent = (d.running ? "Process running" : "Process stopped") +
      " | Uptime " + Math.floor(d.uptime/60) + " min | Last shield: " + d.last_shield;
    t.textContent = d.shield_left === null ? "Shield: abhi pata nahi" : d.shield_left <= 0 ? "Shield: OFF / khatam" :
      "Shield baki: " + Math.floor(d.shield_left/3600) + "h " + Math.floor(d.shield_left%3600/60) + "m " + (d.shield_left%60) + "s";
    c.textContent = Object.entries({...d.config, ...d.balance}).map(([k,v]) => k + " = " + v).join("\\n");
    l.textContent = d.logs.slice().reverse().join("\\n");
  }catch(e){ s.textContent = "Panel se connect nahi ho pa raha"; }
  setTimeout(tick, 3000);
}
tick();
</script>"""


async def sync(db, key):
    """Har 5s: admins, shield, balance aur transfers MongoDB mein save"""
    offset, last = 0, None
    while True:
        try:
            admins = []
            if os.path.exists("data/admins.txt"):
                with open("data/admins.txt", errors="replace") as f:
                    admins = [x for x in f.read().splitlines() if x]
            snap = {"admins": admins, "shield_ends": STATE["shield_ends"], "balance": dict(STATE["balance"])}
            if snap != last:
                await db.state.update_one({"_id": key}, {"$set": snap}, upsert=True)
                last = snap
            if os.path.exists("data/events.log"):
                with open("data/events.log", "rb") as f:
                    f.seek(offset)
                    for raw in f:
                        if not raw.endswith(b"\n"):
                            break
                        by, target, res, amount = raw.decode(errors="replace").rstrip("\n").split("\t")
                        await db.transfers.insert_one({"account": key, "by": by, "to": target,
                                                       "resource": res, "amount": int(amount), "time": time.time()})
                        offset += len(raw)
        except Exception as e:
            print("Mongo sync error:", type(e).__name__, flush=True)
        await asyncio.sleep(5)


async def run_bot(app):
    client = AsyncMongoClient(os.environ["MONGO_URI"])
    db = client[os.environ.get("MONGO_DB", "lmbot")]
    key = os.environ.get("IGG_ID", "default")
    saved = await db.state.find_one({"_id": key}) or {}
    os.makedirs("data", exist_ok=True)
    with open("data/admins.txt", "w") as f:
        f.writelines(a + "\n" for a in saved.get("admins", []))
    STATE["shield_ends"] = saved.get("shield_ends")
    STATE["balance"] = saved.get("balance", {})
    proc = await asyncio.create_subprocess_exec(
        "sh", "start.sh", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    STATE["running"] = True

    async def read():
        pending = b""
        while chunk := await proc.stdout.read(4096):
            *lines, pending = (pending + chunk).split(b"\n")
            pending = pending[-4096:]
            for raw in lines:
                line = raw.decode(errors="replace").rstrip()
                for secret in SECRETS:
                    line = line.replace(secret, "***")
                if m := re.search(r"\[SHIELD\] ends_in=(-?\d+)", line):
                    STATE["shield_ends"] = time.time() + int(m[1])
                if m := re.match(r"\[RESOURCE\] (\w+)\s*= (\S+)", line):
                    STATE["balance"]["STONE" if m[1] == "ROCK" else m[1]] = m[2]
                stamped = time.strftime("%H:%M:%S ") + line
                LOGS.append(stamped)
                print(line, flush=True)
                if "[INFO] Using" in line or "No shield items" in line:
                    STATE["last_shield"] = stamped
        STATE["running"] = False

    task = asyncio.create_task(read())
    saver = asyncio.create_task(sync(db, key))
    yield
    if proc.returncode is None:
        proc.terminate()
    task.cancel()
    saver.cancel()
    await client.close()


@web.middleware
async def auth(request, handler):
    if request.path == "/health":
        return await handler(request)
    expected = "Basic " + base64.b64encode(f"admin:{PASSWORD}".encode()).decode()
    if not hmac.compare_digest(request.headers.get("Authorization", "").encode(), expected.encode()):
        return web.Response(status=401, headers={"WWW-Authenticate": 'Basic realm="panel"'})
    return await handler(request)


async def index(_):
    return web.Response(text=PAGE, content_type="text/html")


async def api(_):
    ends = STATE["shield_ends"]
    left = None if ends is None else max(0, int(ends - time.time()))
    return web.json_response({**STATE, "config": CONFIG, "shield_left": left, "uptime": time.time() - STATE["started"], "logs": list(LOGS)})


async def health(_):
    return web.Response(text="ok")


def main():
    if not PASSWORD:
        raise SystemExit("set PANEL_PASSWORD")
    if not os.environ.get("MONGO_URI"):
        raise SystemExit("set MONGO_URI")
    app = web.Application(middlewares=[auth])
    app.add_routes([web.get("/", index), web.get("/api", api), web.get("/health", health)])
    app.cleanup_ctx.append(run_bot)
    web.run_app(app, port=int(os.environ.get("PORT", 8000)))


if __name__ == "__main__":
    main()
