HEAD = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Shield Bot</title><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0}body{font-family:Inter,system-ui,sans-serif;color:#eef1ff;min-height:100vh;padding:20px;
background:radial-gradient(900px 500px at 0 0,#2a2170,transparent),radial-gradient(700px 500px at 100% 100%,#4a2a12,transparent),#0a0d1c}
.card{background:#ffffff0d;border:1px solid #ffffff1a;border-radius:18px;padding:20px;backdrop-filter:blur(12px)}
.logo{font-size:22px;font-weight:800}.logo span{color:#ffc857}.muted{color:#9aa3c7;font-size:13px}
.wrap{max-width:860px;margin:auto}header{display:flex;justify-content:space-between;align-items:center;margin-bottom:18px}
a{color:#ffc857;text-decoration:none;font-weight:600}h2{font-size:14px;margin:24px 0 10px;color:#9aa3c7}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}.big{font-size:32px;font-weight:800;margin-top:6px}
.hero{text-align:center;margin-bottom:12px}.hero .big{font-size:46px;color:#ffc857}
.row{display:flex;justify-content:space-between;align-items:center;padding:14px 0;border-bottom:1px solid #ffffff14}.row:last-child{border:0}
.sw{width:54px;height:30px;border:0;border-radius:30px;background:#3a4064;position:relative;cursor:pointer;flex:none}
.sw:after{content:"";position:absolute;top:3px;left:3px;width:24px;height:24px;border-radius:50%;background:#fff;transition:.2s}
.sw[aria-checked=true]{background:#22c58b}.sw[aria-checked=true]:after{left:27px}
.login{max-width:370px;margin:12vh auto;text-align:center;padding:32px 24px}.shield{font-size:52px}
input,.btn{width:100%;font:inherit;padding:14px;border-radius:12px;margin-top:14px}
input{background:#0006;border:1px solid #ffffff26;color:#fff}input:focus{outline:2px solid #ffc857}
.btn{border:0;font-weight:800;background:linear-gradient(90deg,#ffc857,#ff9f45);color:#1b1200;cursor:pointer}
.err{color:#ff8a8a;margin-top:12px;font-size:14px}
</style>"""

LOGIN = HEAD + """<form class="card login" method="post" action="/login">
<div class="shield">🛡️</div><div class="logo">Shield<span>Bot</span></div><p class="muted">Lords Mobile control panel</p>
<input name="password" type="password" placeholder="Password" autocomplete="current-password" required autofocus>
<button class="btn">Login</button><!--ERR--></form>"""

PANEL = HEAD + """<div class="wrap">
<header><div class="logo">🛡️ Shield<span>Bot</span></div><a href="/logout">Logout</a></header>
<div class="card hero"><div class="muted">Shield bacha hua</div><div class="big" id="left">--</div><div class="muted" id="ends"></div></div>
<div class="grid">
<div class="card"><div class="muted">🤝 Help bheji (24h)</div><div class="big" id="helps">0</div></div></div>
<h2>FOOD BANK</h2><div class="card">
<div class="muted">Bank user ka naam (save rahega)</div>
<input id="bank" maxlength="12" placeholder="Username"><button class="btn" id="savebank">Save</button>
<button class="btn" id="send">🌾 Send All Food</button><p class="muted" id="food" style="margin-top:12px"></p></div>
<h2>CONTROLS</h2><div class="card" id="sw"></div>
<h2>RESOURCES</h2><div class="grid" id="res"></div>
<h2>STATUS</h2><div class="card muted" id="st"></div></div>
<script>
const $=id=>document.getElementById(id), when=s=>s?new Date(s*1000).toLocaleString():"-";
const names={auto_shield:"Auto Shield",auto_help:"Auto Guild Help"};
for(const k in names){
  $("sw").insertAdjacentHTML("beforeend",`<div class="row"><b>${names[k]}</b><button class="sw" role="switch" aria-label="${names[k]}" id="${k}"></button></div>`);
}
for(const k in names)$(k).onclick=async()=>{
  const on=$(k).getAttribute("aria-checked")!="true";
  await fetch("/toggle",{method:"POST",headers:{"X-Key":k,"X-Value":on?"on":"off"}});load();
};
let saved="",filled=false;
function label(){$("send").textContent="🌾 Send All Food"+(saved?" → "+saved:"");}
$("savebank").onclick=async()=>{
  const r=await fetch("/bank",{method:"POST",body:$("bank").value});
  $("food").textContent=r.ok?"Naam save ho gaya":"Naam galat hai (1-12 characters)";
  if(r.ok){saved=$("bank").value.trim();label()}
};
$("send").onclick=async()=>{$("send").disabled=true;await fetch("/send",{method:"POST"});load()};
async function load(){
  const r=await fetch("/api");if(r.status==401)return location="/";
  const d=await r.json(),m=Math.max(0,Math.floor(((d.shield_ends||0)-Date.now()/1000)/60));
  $("left").textContent=Math.floor(m/60)+"h "+m%60+"m";$("ends").textContent="Khatam: "+when(d.shield_ends);
  saved=d.bank_name||"";label();
  if(!filled){$("bank").value=saved;filled=true}
  $("send").disabled=!saved||!!d.send_request;
  if(d.food_result)$("food").textContent=d.food_result;$("helps").textContent=d.helps_24h;
  for(const k in names)$(k).setAttribute("aria-checked",d[k]);
  $("res").replaceChildren(...Object.entries(d.resources||{}).map(([n,v])=>{
    const c=document.createElement("div");c.className="card";
    c.append(Object.assign(document.createElement("div"),{className:"muted",textContent:n}),
      Object.assign(document.createElement("div"),{className:"big",textContent:v}));return c}));
  $("st").textContent="Last login: "+when(d.last_login)+" · Result: "+(d.last_result||"-")+" · Resource update: "+when(d.resources_at);
}
load();setInterval(load,5000);
</script>"""
