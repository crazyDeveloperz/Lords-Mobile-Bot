"""One account: bot on/off, shield controls and guild bank, saved in MongoDB."""
import asyncio, base64, hmac, os, re, secrets, signal, time
from aiohttp import web
from pymongo import MongoClient, ReturnDocument

E = os.environ
RES = ("food", "stone", "wood", "ore", "gold")
SHIELDS = ("4H", "8H", "12H", "1D", "3D", "7D", "14D")
FLAGS = {"on": False, "auto": True, "attack": True, "scout": True, "help": False, "gifts": False, "recall": False}
S = {"proc": None, "bag": {}, "rss": {}, "logs": [], "queue": [], "send": None, "login": "Bot OFF hai"}
STATUS = (("Game login successful", "Login ho gaya"), ("UPDATE CLIENT VERSION", "Fail: game version purana (VERSION_* badlein)"),
          ("ANOTHER DEVICE", "Fail: account doosre device par khula hai"), ("Bootstrap Login failed", "Fail: access key / UUID / IGG ID check karein"),
          ("Failed to connect", "Fail: game server se connect nahi hua"))
db = None


def settings():
    return {**FLAGS, **(db.state.find_one({"_id": "main"}) or {})}


def save(**values):
    db.state.update_one({"_id": "main"}, {"$set": values}, upsert=True)


def number(text):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([kmb]?)", text.lower())
    return int(float(m[1]) * {"": 1, "k": 1e3, "m": 1e6, "b": 1e9}[m[2]]) if m else None


def short(n):
    for unit, size in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if n >= size:
            return f"{n / size:.1f}{unit}"
    return str(int(n))


def say(text):
    S["queue"].append("say " + text[:200])


def command(player, text):
    words = text.split()
    cmd, admin = words[0].lower(), player == E["ADMIN_NAME"]
    if cmd == "$bal":
        mine = db.bank.find_one({"_id": player}) or {}
        say("Bank: " + " ".join(f"{r} {short(int(S['rss'].get(r, 0)))}" for r in RES))
        say(f"{player}: " + " ".join(f"{r} {short(mine.get(r, 0))}" for r in RES))
    elif cmd == "$setbal" and admin and len(words) >= 4:
        name, res, amount = " ".join(words[1:-2]), words[-2].lower(), number(words[-1])
        if res in RES and amount is not None and len(name) <= 13:
            db.bank.update_one({"_id": name}, {"$set": {res: amount}}, upsert=True)
            say(f"{name} {res} balance: {short(amount)}")
    elif cmd == "$need" and len(words) in (2, 3):
        res = words[1].lower() if len(words) == 3 else "food"
        amount = number(words[-1])
        if res not in RES or not amount or amount > 4_000_000_000:
            return say("Use: $need food 5m")
        if S["send"]:
            return say("Abhi ek transfer chal raha hai, thoda ruko")
        if amount > int(S["rss"].get(res, 0)):
            return say(f"Bank mein itna {res} nahi hai")
        # Debit first, only if the balance covers it; unsent amount is refunded later
        if not db.bank.find_one_and_update({"_id": player, res: {"$gte": amount}}, {"$inc": {res: -amount}},
                                           return_document=ReturnDocument.AFTER):
            return say(f"{player}: balance kam hai")
        S["send"] = (player, res, amount)
        S["queue"].append(f"send {RES.index(res)} {amount} {player}")
        say(f"{player} ko {short(amount)} {res} bhej raha hoon")


def finish(sent):
    if not S["send"]:
        return
    player, res, amount = S["send"]
    S["send"] = None
    if sent < amount:
        db.bank.update_one({"_id": player}, {"$inc": {res: amount - sent}})
    say(f"{player}: {short(sent)} {res} bheja" + (f", {short(amount - sent)} wapas balance mein" if sent < amount else ""))


def config(s):
    b = lambda k: "true" if s[k] else "false"
    return f"""server.addr = 192.243.44.63
server.port = 5999
client.version_major = {E.get('VERSION_MAJOR') or 2}
client.version_minor = {E.get('VERSION_MINOR') or 214}
client.version_patch = {E.get('VERSION_PATCH') or 328}
client.language_code = 1
data.path = ./data/
admin.name = {E['ADMIN_NAME']}
account.igg_id = {E['IGG_ID']}
account.device_uuid = {E['DEVICE_UUID']}
account.access_key = {E['ACCESS_KEY']}
command.prefix = $
command.input = GUILD
command.output = GUILD
alliance.auto_help = {b('help')}
alliance.auto_open_gifts = {b('gifts')}
protection.enabled = true
protection.shield_always_on = {b('auto')}
protection.shield_on_incoming_attack = {b('attack')}
protection.shield_on_incoming_scout = {b('scout')}
protection.recall_on_incoming_attack = {b('recall')}
protection.recall_on_incoming_scout = {b('recall')}
protection.recall_on_incoming_conflict = {b('recall')}
protection.shield_priority = SHIELD_1D, SHIELD_12H, SHIELD_8H, SHIELD_4H
"""


def stop():
    try:
        os.killpg(S["proc"].pid, signal.SIGTERM)
    except (AttributeError, ProcessLookupError):
        pass


async def bot():
    os.makedirs("data", exist_ok=True)
    with open("config.cfg", "w") as fh:
        fh.write(config(settings()))
    for old in ("panel.cmd", "shield.cmd"):
        if os.path.exists(old):
            os.remove(old)
    token = secrets.token_hex(8)
    S["login"] = "Login ho raha hai..."
    print("[PANEL] Bot start, login ho raha hai", flush=True)
    proc = S["proc"] = await asyncio.create_subprocess_exec(
        "stdbuf", "-oL", "-eL", "./client", "config.cfg", start_new_session=True,
        env={**E, "PANEL_TOKEN": token, "SHIELD_RENEW_SECONDS": str(int(E.get("SHIELD_RENEW_MINUTES") or 5) * 60)},
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    try:
        while raw := await proc.stdout.readline():
            line = raw.decode(errors="replace").rstrip()
            if line.startswith(f"[CMD {token}]\t"):
                try:
                    _, player, text = line.split("\t", 2)
                    command(player, text)
                except Exception as e:
                    S["logs"].append("command error: " + type(e).__name__)
            elif line.startswith("[CMD"):
                continue
            elif line.startswith("[BAG]"):
                S["bag"] = dict(x.split("=") for x in line.split()[1:])
            elif line.startswith("[RSS]"):
                S["rss"] = dict(x.split("=") for x in line.split()[1:])
            elif line.startswith("[SENT] "):
                finish(int(line.split()[1]))
            else:
                if m := re.match(r"\[SHIELD\] ends_in=(-?\d+)", line):
                    save(ends=time.time() + int(m[1]))
                line = line.replace(E["ACCESS_KEY"], "***").replace(E["DEVICE_UUID"], "***")
                for mark, status in STATUS:
                    if mark in line:
                        S["login"] = status
                        print("[ACCOUNT] " + status, flush=True)
                print(line, flush=True)
                S["logs"] = (S["logs"] + [time.strftime("%H:%M:%S ") + line])[-80:]
    finally:
        stop()
        await proc.wait()
        S.update(proc=None, bag={}, rss={}, queue=[])
        if not S["login"].startswith("Fail"):
            S["login"] = "Logged out"
        print("[ACCOUNT] Bot band hua: " + S["login"], flush=True)
        # A transfer cut off mid way is not refunded automatically: check it by hand
        if S["send"]:
            S["logs"].append("CHECK transfer: %s %s %s" % S["send"])
            S["send"] = None


async def writer():
    while True:
        if S["proc"] and S["queue"] and not os.path.exists("panel.cmd"):
            with open("panel.tmp", "w") as fh:
                fh.write(S["queue"].pop(0) + "\n")
            os.replace("panel.tmp", "panel.cmd")
        await asyncio.sleep(2)


async def supervisor():
    task, wait_until = None, 0
    while True:
        try:
            on = (await asyncio.to_thread(settings))["on"]
            if task and task.done():
                task, wait_until = None, time.time() + 300
            if on and not task and time.time() >= wait_until:
                task = asyncio.create_task(bot())
            if not on:
                wait_until = 0
                stop()
            if S.pop("restart", False):
                wait_until = 0
                stop()
                if task:
                    await asyncio.wait([task], timeout=10)
                    task = None
        except Exception as e:
            print("[MONGO] ERROR " + type(e).__name__, flush=True)
        await asyncio.sleep(3)


async def background(app):
    tasks = [asyncio.create_task(supervisor()), asyncio.create_task(writer())]
    yield
    for t in tasks:
        t.cancel()
    stop()


PAGE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LM Bot</title><style>
body{background:#0b1020;color:#e8ecf8;font:15px system-ui,sans-serif;margin:0 auto;max-width:560px;padding:14px}
section{background:#161d33;border:1px solid #27304d;border-radius:16px;padding:14px;margin:12px 0}
h3{margin:0 0 10px;font-size:14px;color:#9aa6c7}#time{font-size:34px;font-weight:700}
.g{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
button,input{font:inherit;padding:12px;border:0;border-radius:10px;background:#27304d;color:#fff;min-width:0}
button.on{background:#15803d}pre{white-space:pre-wrap;word-break:break-all;max-height:240px;overflow:auto;font-size:12px}
</style>
<section><h3>SHIELD BAKI</h3><div id="time">...</div></section>
<section><h3>STATUS</h3><div id="account"></div><div id="mongo"></div><div id="login"></div></section>
<section><h3>CONTROLS</h3><div class="g" id="flags"></div></section>
<section><h3>SHIELD LAGAYEIN</h3><div class="g" id="bag"></div></section>
<section><h3>BANK RESOURCES</h3><div id="rss"></div><h3>MEMBER BALANCES</h3><pre id="bank"></pre>
<div class="g"><input id="n" placeholder="Player name"><input id="r" placeholder="food/stone/wood/ore/gold">
<input id="a" placeholder="5m"><button id="set">Balance set</button></div></section>
<section><h3>LOGS</h3><pre id="logs"></pre></section>
<script>
const L = {on:"Bot",auto:"Auto shield",attack:"Attack shield",scout:"Scout shield",help:"Auto help",gifts:"Auto gifts",recall:"Troop recall"};
const $ = id => document.getElementById(id);
async function post(url, body){ const r = await fetch(url,{method:"POST",headers:{"X-Panel":"1"},body:JSON.stringify(body)}); alert(await r.text()); load(); }
function button(box,text,on,fn){ const b=document.createElement("button"); b.textContent=text; if(on)b.className="on"; b.onclick=fn; $(box).append(b); }
$("set").onclick = () => post("bank",{name:$("n").value.trim(),res:$("r").value.trim(),amount:$("a").value.trim()});
async function load(){
  let d;
  try { const r = await fetch("api"); if (!r.ok) throw new Error(r.status); d = await r.json(); }
  catch (e) { $("login").textContent = "Panel error: " + e.message; return; }
  const n = d.left;
  $("time").textContent = n === null ? "Pata nahi" : Math.floor(n/3600)+"h "+Math.floor(n%3600/60)+"m";
  $("account").textContent = "Account: " + d.account;
  $("mongo").textContent = "MongoDB: " + d.mongo;
  $("login").textContent = "Game: " + d.login;
  $("flags").replaceChildren(); $("bag").replaceChildren();
  if (d.s) for (const k in L) button("flags", L[k]+": "+(d.s[k]?"ON":"OFF"), d.s[k], () => post("toggle",{key:k}));
  for (const k of ["4H","8H","12H","1D","3D","7D","14D"]) button("bag", k+" ("+(d.bag[k] ?? "?")+")", false,
    () => confirm(k+" shield lagayein?") && post("shield",{item:k}));
  $("rss").textContent = Object.entries(d.rss).map(([k,v]) => k+": "+Number(v).toLocaleString()).join(" | ") || "Bot login hone par dikhega";
  $("bank").textContent = d.bank.map(x => x._id+": "+Object.entries(x).filter(e => e[0]!=="_id").map(e => e[0]+" "+e[1].toLocaleString()).join(", ")).join("\\n") || "Khali";
  $("logs").textContent = d.logs.slice().reverse().join("\\n");
}
load(); setInterval(load, 10000);
</script>"""


@web.middleware
async def auth(request, handler):
    if request.path != "/health":
        expected = "Basic " + base64.b64encode(f"admin:{E['PANEL_PASSWORD']}".encode()).decode()
        if not hmac.compare_digest(request.headers.get("Authorization", "").encode(), expected.encode()):
            return web.Response(status=401, headers={"WWW-Authenticate": 'Basic realm="panel"'})
        if request.method == "POST" and request.headers.get("X-Panel") != "1":
            return web.Response(status=403)
    return await handler(request)


async def index(_):
    return web.Response(text=PAGE, content_type="text/html")


async def health(_):
    return web.Response(text="ok")


def mongo_status():
    try:
        db.client.admin.command("ping")
        return "Connected"
    except Exception as e:
        return "ERROR " + type(e).__name__


async def api(_):
    out = {"mongo": await asyncio.to_thread(mongo_status), "running": S["proc"] is not None, "login": S["login"],
           "account": f"IGG {E['IGG_ID']} | Admin {E['ADMIN_NAME']}", "bag": S["bag"], "rss": S["rss"],
           "logs": S["logs"], "s": None, "left": None, "bank": []}
    if out["mongo"] == "Connected":
        try:
            s = settings()
            out["s"] = {k: s[k] for k in FLAGS}
            out["left"] = max(0, int(s["ends"] - time.time())) if s.get("ends") else None
            out["bank"] = list(db.bank.find())
        except Exception as e:
            out["mongo"] = "ERROR " + type(e).__name__
    return web.json_response(out)


async def toggle(request):
    key = (await request.json()).get("key")
    if key not in FLAGS:
        return web.Response(status=400, text="Galat setting")
    save(**{key: not settings()[key]})
    S["restart"] = True
    return web.Response(text="Saved")


async def shield(request):
    item = (await request.json()).get("item")
    if item not in SHIELDS or not S["bag"]:
        return web.Response(text="Bot login nahi hai")
    if not int(S["bag"].get(item, 0)):
        return web.Response(text="Bag mein ye shield nahi hai")
    S["queue"].insert(0, "shield " + item)
    return web.Response(text="Request bhej di")


async def bank(request):
    d = await request.json()
    name, res, amount = str(d.get("name", "")), str(d.get("res", "")).lower(), number(str(d.get("amount", "")))
    if not 0 < len(name) <= 13 or res not in RES or amount is None:
        return web.Response(status=400, text="Naam, resource ya amount galat hai")
    db.bank.update_one({"_id": name}, {"$set": {res: amount}}, upsert=True)
    return web.Response(text="Balance saved")


def main():
    global db
    need = ("PANEL_PASSWORD", "MONGO_URI", "IGG_ID", "DEVICE_UUID", "ACCESS_KEY", "ADMIN_NAME")
    if missing := [k for k in need if not E.get(k)]:
        raise SystemExit("set " + ", ".join(missing))
    db = MongoClient(E["MONGO_URI"], serverSelectionTimeoutMS=5000).lmbot
    print("[MONGO] " + mongo_status(), flush=True)
    app = web.Application(middlewares=[auth])
    app.add_routes([web.get("/", index), web.get("/health", health), web.get("/api", api),
                    web.post("/toggle", toggle), web.post("/shield", shield), web.post("/bank", bank)])
    app.cleanup_ctx.append(background)
    web.run_app(app, port=int(E.get("PORT", 8000)))


if __name__ == "__main__":
    main()
