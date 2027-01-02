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
<h2>CONTROLS</h2><div class="card" id="sw"></div>
<h2>SHIELD PRIORITY</h2><div class="card"><div id="pr"></div><button class="btn" id="save">Save priority</button><div class="muted" id="msg">Upar wali pehle lagegi. Bina tick wali use nahi hogi.</div></div>
<h2>STATUS</h2><div class="card" id="st"></div>
<h2>PICHLE FAIL</h2><div class="card muted" id="fl"></div>
<script>
const ALL=["4H","8H","12H","1D","3D","7D","14D"],$=i=>document.getElementById(i);
let order=null,on={},dirty=false;
const when=t=>t?new Date(t*1000).toLocaleString("en-IN",{timeZone:"Asia/Kolkata",dateStyle:"medium",timeStyle:"medium"})+" IST":"abhi tak nahi";
const el=(tag,text,parent)=>{const e=document.createElement(tag);e.textContent=text;parent.append(e);return e};
const btn=(t,p)=>{const b=el("button",t,p);b.className="btn";return b};
const post=(u,v)=>fetch(u,{method:"POST",headers:{"X-Value":v}});
function drawPriority(){
  $("pr").replaceChildren();
  order.forEach((n,i)=>{
    const row=el("div","",$("pr"));row.style="display:flex;gap:8px;align-items:center;padding:6px 0";
    const box=el("input","",row);box.type="checkbox";box.checked=!!on[n];box.onchange=()=>{on[n]=box.checked;dirty=true};
    el("span",(i+1)+". "+n.replace("1D","24H")+" Shield",row).style.flex=1;
    for(const [sym,d] of [["▲",-1],["▼",1]]){const b=btn(sym,row);b.style.cssText="width:44px;margin:0;padding:8px";b.disabled=i+d<0||i+d>=order.length;
      b.onclick=()=>{[order[i],order[i+d]]=[order[i+d],order[i]];dirty=true;drawPriority()}}
  });
}
$("save").onclick=async()=>{
  const v=order.filter(n=>on[n]);
  if(!v.length){$("msg").textContent="Kam se kam ek shield tick karo";return}
  const r=await post("/priority",v.join(","));
  $("msg").textContent=r.ok?"Saved, check ho raha hai":"Save nahi hua";if(r.ok)dirty=false;
};
async function load(){
  const r=await fetch("/api");if(r.status==401){location.reload();return}
  const d=await r.json();
  if(!dirty){order=[...d.priority,...ALL.filter(n=>!d.priority.includes(n))];on=Object.fromEntries(d.priority.map(n=>[n,true]));drawPriority()}
  $("sw").replaceChildren();
  const b=btn("Auto Shield: "+(d.auto_shield?"ON":"OFF"),$("sw"));
  b.onclick=async()=>{await post("/toggle",d.auto_shield?"off":"on");load()};
  const o=btn("Bot 24/7 Online: "+(d.online?"ON":"OFF"),$("sw"));
  o.onclick=async()=>{await post("/online",d.online?"off":"on");load()};
  el("div","Khud game khelna ho to Online OFF karo. OFF me shield nahi lagegi.",$("sw")).className="muted";
  const left=Math.max(0,Math.floor((d.shield_ends||0)-Date.now()/1000));
  $("st").replaceChildren();
  for(const t of ["Bot: "+(d.state||"-")+(d.next_login?", agla login "+when(d.next_login):""),"Shield bachi: "+Math.floor(left/3600)+"h "+Math.floor(left%3600/60)+"m",
    "Shield khatam: "+(left?when(d.shield_ends):"-"),"Last check: "+when(d.last_check),"Last login: "+when(d.last_login),
    "Result: "+(d.last_result?(d.ok?"✅ ":"❌ ")+d.last_result:"-"),"Bag: "+(d.bag||"-")])el("div",t,$("st"));
  if(d.detail)el("div","Log: "+d.detail,$("st")).className="muted";
  $("fl").replaceChildren();
  for(const f of d.fails||[])el("div",when(f.at)+": "+f.why,$("fl"));
  if(!(d.fails||[]).length)$("fl").textContent="Koi fail nahi";
}
load();setInterval(load,10000);
</script>"""
