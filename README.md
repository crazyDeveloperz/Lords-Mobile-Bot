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

## Deploy: VPS (Ubuntu / Debian)

### 1. Files VPS par bhejo (apne PC se)
```bash
scp Shield-Bot.zip root@VPS_IP:~
ssh root@VPS_IP
apt update && apt install -y unzip curl
unzip Shield-Bot.zip -d shield-bot && cd shield-bot
```
`root` user na ho to uski jagah apna username likho, aur `apt` ke aage `sudo` lagao.

### 2. Setup chalao
```bash
sh setup.sh      # Docker install + .env banata hai
nano .env        # values bharo, Ctrl+O, Enter, Ctrl+X
sh setup.sh      # build karke bot chalu
```

### 3. Panel kholo
Apne PC ya phone (Termux) par:
```bash
ssh -L 8000:localhost:8000 root@VPS_IP
```
Ye window khuli rakho aur browser me `http://localhost:8000` kholo.

Panel ko seedha `http://VPS_IP:8000` par kholna ho to `docker-compose.yml` me port `"8000:8000"` karo. Isme password bina encryption jata hai, isliye HTTPS ke bina ye tareeka avoid karo.

### Roz ke commands (project folder me)
| Kaam | Command |
|---|---|
| Live log | `sudo docker compose logs -f bot` |
| Status | `sudo docker compose ps` |
| Restart (turant login) | `sudo docker compose restart bot` |
| Band | `sudo docker compose --profile localdb stop` |
| Chalu / naya code lagao | `sh setup.sh` |
| `.env` badalne ke baad | `sh setup.sh` |
| Packet log | `.env` me `DEBUG_PACKETS=1`, phir `sh setup.sh` |

Update ke liye naye zip ko `unzip -o Shield-Bot.zip -d shield-bot` se upar daalo, `.env` waisi rahegi. VPS reboot ke baad bot khud chalu ho jata hai.

Bot me game chat ke koi command nahi hain, sab control panel se hota hai.

## Deploy: Termux (Android phone)
Termux F-Droid ya GitHub se install karo. MongoDB ke liye Atlas ka free link chahiye.

```bash
pkg update && pkg install -y unzip
termux-setup-storage
unzip ~/storage/downloads/Shield-Bot.zip -d ~/shield-bot
cd ~/shield-bot
sh termux.sh     # .env banata hai
nano .env        # values + Atlas MONGO_URI
sh termux.sh     # install, build, bot chalu
```
Zip ka naam alag ho to wahi likho. Panel: `http://localhost:8000`

- Dobara chalane ke liye: `cd ~/shield-bot && sh termux.sh`
- Rokne ke liye: Ctrl+C do baar, phir `termux-wake-unlock`
- Log: `tail -f ~/shield-bot/run/bot.log`
- Phone settings me Termux ki battery **No restrictions** karo aur recent apps se mat hatao. Phir bhi Android app band kar sakta hai.

## Deploy: Koyeb
1. Zip extract karke saari files (`client/` folder samet) GitHub repo me daalo.
2. Web Service banao, builder **Dockerfile**.
3. Port **8000**, health check `/health`, instance **1**.
4. Variables add karke deploy karo.

## Variables
Ek hi account ka bot ek hi jagah chalao, warna dono ek dusre ko logout karenge.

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

## Auto ping (sirf Koyeb jaisi jagah)
VPS par iski zaroorat nahi; log me `Auto ping: band` aana theek hai.
Har 4 min me bot apne `/health` ko ping karta hai. Log me `Auto ping: band` aaye to `PING_URL=https://your-app.koyeb.app/health` set karo. Ek bahar ka uptime monitor bhi lagana achha hai.

## Problem aur hal
| Panel par | Kya karo |
|---|---|
| Login fail: session expire | Nayi ACCESS_KEY daalo |
| Login fail: ACCESS_KEY, IGG_ID... | Variables aur game version check karo |
| Login ke Ns baad disconnect | Dusri jagah login band karo; `DEBUG_PACKETS=1` se log dekho. 10 min baad wapas aayega |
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
- `docker-compose.yml`, `setup.sh`, `.env.example`: VPS deploy

`client/` ka code [halloweeks/lords-mobile-bot](https://github.com/halloweeks/lords-mobile-bot) (MIT) se liya aur badla gaya hai. `client/LICENSE` mat hatana.
