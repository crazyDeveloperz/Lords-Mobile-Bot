# Lords Mobile Auto Shield Bot

Aapke account mein login karke shield khud lagata hai, aur web panel par status dikhata hai.

> Dhyan dein: game bot IGG ke rules ke khilaf hai, account ban ho sakta hai. ACCESS_KEY kisi ko na dein aur repo mein na likhein.

## Kaise kaam karta hai
1. `Dockerfile` bot (halloweeks/lords-mobile-bot, fixed commit) ko patch karke build karta hai.
2. `panel.py` web server chalata hai aur `start.sh` ko start karta hai.
3. `start.sh` Koyeb variables se `config.cfg` banata hai aur bot chalata hai. Band hone par 300s baad dobara.
4. Shield logic:
   - **Always on:** shield na ho, ya `SHIELD_RENEW_MINUTES` se kam bacha ho, to naya lagta hai.
   - **Attack / scout:** turf par attack ya scout aaye aur shield na ho to lagta hai.
   - `SHIELD_PRIORITY` mein pehla available shield use hota hai. Bag mein shield na ho to kuch nahi lagega.
   - Use fail ho to 60s baad dobara try.

Bot shield **kharidta nahi**, sirf bag wale use karta hai.

## Variables

Zaroori (ACCESS_KEY, DEVICE_UUID, PANEL_PASSWORD ko **Secret** rakhein):

| Variable | Matlab |
|---|---|
| IGG_ID | Aapka IGG ID |
| DEVICE_UUID | Aapke device ka UUID |
| ACCESS_KEY | Login key |
| ADMIN_NAME | Admin ka in-game naam (commands ke liye) |
| PANEL_PASSWORD | Panel password |
| MONGO_URI | MongoDB Atlas connection string (Secret) |

Optional:

| Variable | Default |
|---|---|
| SHIELD_ALWAYS_ON | true |
| SHIELD_RENEW_MINUTES | 5 (sirf poora number) |
| SHIELD_PRIORITY | sab shields (kaunse use hon) |
| SHIELD_SMALLEST_FIRST | true (false = badi pehle) |
| MONGO_DB | lmbot |
| RECONNECT_SECONDS | 300 (10 min se chhota session ho to wait double, max 3600) |
| SHIELD_ON_ATTACK / SHIELD_ON_SCOUT | true |
| AUTO_HELP / AUTO_GIFTS | false |
| COMMAND_PREFIX | $ |
| COMMAND_INPUT / COMMAND_OUTPUT | GUILD / MAIL (WORLD bhi) |
| SERVER_ADDR / SERVER_PORT | 192.243.44.63 / 5999 |
| VERSION_MAJOR / MINOR / PATCH | 2 / 214 / 328 |

Shield values: SHIELD_4H, 8H, 12H, 1D, 3D, 7D, 14D (har ek ke aage `SHIELD_`). Example: `SHIELD_1D, SHIELD_3D`

## Koyeb deployment

**Plan:** naye Koyeb accounts ko ab paid Pro plan ($29/month + compute) lena padta hai. Purane Starter accounts par free instance milta hai.

1. GitHub par **private** repo banayein. `Dockerfile`, `start.sh`, `panel.py`, `bot_cmd.c`, `patch.py`, `README.md` upload karein.
2. Koyeb → **Create Web Service** → **GitHub** → repo chunein.
3. Builder: **Dockerfile**.
4. **Environment variables** mein upar wale variables daalein.
5. Instance chunein, scaling **1** hi rakhein (2 bots = ek account par login clash).
6. **Exposed port:** 8000, HTTP, path `/`. Variable `PORT=8000`.
7. **Health check:** HTTP, port 8000, path `/health`.
8. **Deploy** dabayein aur build logs dekhein.
9. `https://<app-naam>.koyeb.app` kholein. Username `admin`, password `PANEL_PASSWORD`.

**Free instance:** 1 ghanta traffic na aaye to so jaata hai, tab bot bhi band ho jaata hai. UptimeRobot jaisi service se har 5 minute `/health` ping karein. Phir bhi 24/7 guarantee nahi hai.

## Commands (sirf admin)
Sabhi replies guild chat mein aate hain.

| Command | Kaam |
|---|---|
| $alive | Guild chat mein "I am alive!" |
| $send Name food 5m | Name ko resource bhejo (food, wood, stone, ore, gold) |
| $food 5m | Khud ko bhejo |
| $bal | Balance |
| $shield ya $shiled | Shield ka bacha time |
| $stop | Transfer roko |
| $admins | Extra admins dekho |
| $addadmin Name / $deladmin Name | Sirf owner (ADMIN_NAME, comma se kai ho sakte hain) |

MongoDB mein admins, shield expiry, balance (`state`) aur transfer requests (`transfers`) save hote hain. Shield lagane ka faisla game server ke data se hota hai. Atlas mein Network Access allow karein.

## Panel
Shield ka bacha time, current variables aur live logs dikhte hain. Setting badalni ho to Koyeb mein variable badal kar redeploy karein.

## Problems
| Dikkat | Kya karein |
|---|---|
| `set IGG_ID` jaisa error | Woh variable missing hai |
| Login failed | ACCESS_KEY, UUID, IGG_ID aur VERSION check karein (game update ke baad version badalta hai) |
| No shield items available | Bag mein priority wala shield rakhein |
| Invalid shield priority value | Spelling check karein |
| Shield: abhi pata nahi | Login ke baad active shield nahi mila, ya server se data nahi aaya |

Aap game mein khud login karte hain to bot ka session kat sakta hai; woh 5 minute baad wapas aata hai.
