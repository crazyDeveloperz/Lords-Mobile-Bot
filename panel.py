"""Live web panel: runs the bot and shows its output."""
import asyncio, base64, collections, hmac, os, re, time

from aiohttp import web

PASSWORD = os.environ.get("PANEL_PASSWORD", "")
SECRETS = [v for k in ("ACCESS_KEY", "DEVICE_UUID") if (v := os.environ.get(k))]
LOGS = collections.deque(maxlen=300)
STATE = {"running": False, "started": time.time(), "last_shield": "-", "shield_ends": None}
# Only these are shown on the page; keys and passwords are never listed
DEFAULTS = {
    "SHIELD_ALWAYS_ON": "true", "SHIELD_RENEW_MINUTES": "5",
    "SHIELD_PRIORITY": "SHIELD_4H, SHIELD_8H, SHIELD_12H, SHIELD_1D",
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
    c.textContent = Object.entries(d.config).map(([k,v]) => k + " = " + v).join("\\n");
    l.textContent = d.logs.slice().reverse().join("\\n");
  }catch(e){ s.textContent = "Panel se connect nahi ho pa raha"; }
  setTimeout(tick, 3000);
}
tick();
</script>"""


async def run_bot(app):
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
                stamped = time.strftime("%H:%M:%S ") + line
                LOGS.append(stamped)
                print(line, flush=True)
                if "[INFO] Using" in line or "No shield items" in line:
                    STATE["last_shield"] = stamped
        STATE["running"] = False

    task = asyncio.create_task(read())
    yield
    if proc.returncode is None:
        proc.terminate()
    task.cancel()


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
    app = web.Application(middlewares=[auth])
    app.add_routes([web.get("/", index), web.get("/api", api), web.get("/health", health)])
    app.cleanup_ctx.append(run_bot)
    web.run_app(app, port=int(os.environ.get("PORT", 8000)))


if __name__ == "__main__":
    main()
