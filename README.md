# Lords Mobile Shield Bot

Ye bot game account me 24/7 online rehta hai aur shield khatam hone se pehle bag se nayi shield lagata hai. Web panel se control hota hai.

## Features
- 24/7 online; logout ya crash par 10 min baad dobara login
- Auto Shield ON/OFF
- Shield priority panel se (kaun si use ho aur kis order me)
- Bot Online ON/OFF (khud game khelne ke liye)
- Shield ka bacha time, khatam hone ka time, bag me shield ki ginti
- Last check aur last login IST me
- Fail ki wajah aur pichle 5 fail
- MongoDB me data save, password wala panel, auto ping

## Kaise kaam karta hai
1. Deploy hote hi bot login karta hai.
2. Server se shield ka time aur bag ki list aati hai.
3. Har 60 second me status MongoDB me save hota hai.
4. 5 min ya kam bache (ya shield na ho) aur Auto Shield ON ho, to priority me pehli available shield lagata hai.
5. Success par guild chat me "I am Alive! Naya shield laga." bhejta hai.
6. Online hi rehta hai. Logout nahi karta.

Shield sirf bag se use hoti hai, gems se khareedi nahi jati.

## Panel
App ka URL kholo aur `PANEL_PASSWORD` se login karo (login 7 din rehta hai).

| Control | Kaam |
|---|---|
| Auto Shield | OFF par bot online rahega par shield nahi lagayega |
| Bot 24/7 Online | OFF par bot logout ho jayega, shield bhi nahi lagegi |
| Shield Priority | Tick karo, ▲▼ se order badlo, Save dabao. Dobara login nahi hota |

Default priority: **4H → 8H → 24H**. Baaki (12H, 3D, 7D, 14D) tick karke add kar sakte ho.

## Deploy (Koyeb)
1. Zip extract karke saari files (`client/` folder samet) apne GitHub repo me daalo.
2. Koyeb me Web Service banao, builder **Dockerfile** chuno.
3. Port **8000**, health check path `/health`, instance **1** hi rakho.
4. Variables add karo aur deploy karo.

### Zaroori variables
| Naam | Matlab |
|---|---|
| IGG_ID | Game account ki IGG ID |
| DEVICE_UUID | Device ID (Secret) |
| ACCESS_KEY | Account access key (Secret) |
| ADMIN_NAME | Admin ka game name |
| MONGO_URI | MongoDB connection link (Secret) |
| PANEL_PASSWORD | Panel ka password (Secret, strong rakho) |

### Optional variables
| Naam | Default |
|---|---|
| VERSION_MAJOR / MINOR / PATCH | 2 / 214 / 328 |
| SERVER_ADDR / SERVER_PORT | 192.243.44.63 / 5999 |
| MONGO_DB | lmbot |
| PORT | 8000 |
| PING_URL | `KOYEB_PUBLIC_DOMAIN` se apne aap |
| DEBUG_PACKETS | band (1 rakhne par packet log) |

## Auto ping
Har 4 min me bot apne `/health` ko ping karta hai. Log me `Auto ping: band` aaye to `PING_URL=https://your-app.koyeb.app/health` set karo. Ek bahar ka uptime monitor bhi lagana achha hai.

## Problem aur hal
| Panel par | Kya karo |
|---|---|
| Login fail: session expire | Nayi ACCESS_KEY daalo |
| Login fail: ACCESS_KEY, IGG_ID... | Variables aur game version check karo |
| Logout ho gaya | Kisi aur device se login hua ho sakta hai, 10 min baad wapas aayega |
| Shield bag me nahi hai | Shield add karo ya priority me aur type tick karo (10 min me retry) |
| Server ne shield reject ki | Battle Fury check karo |
| Confirmation nahi aaya | Game me check karo; bot 10 min baad dobara login karega |

## Dhyan rakho
- Ek account ek hi jagah login reh sakta hai. Khud khelna ho to Bot Online OFF karo.
- Confirmation fail ya logout ke 10 min ke beech bot offline hota hai, shield khatam hone wali ho to manually lagao.
- Attack ya scout se shield tootne ko bot turant pakadta hai ya nahi, ye test nahi hua.
- Asli game server par lambe time ka test abhi nahi hua.
- Game bot IGG ke rules ke khilaf hai, account ban ho sakta hai.

## Files
- `bot.py`: login loop, panel, MongoDB, auto ping
- `ui.py`: web panel
- `client/`: game C code (`client/src/shield.c` me shield logic)
- `Dockerfile`: build aur run

`client/` ka code [halloweeks/lords-mobile-bot](https://github.com/halloweeks/lords-mobile-bot) (MIT) se liya aur badla gaya hai. `client/LICENSE` mat hatana.
