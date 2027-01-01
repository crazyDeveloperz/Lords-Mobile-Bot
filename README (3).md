# LM Shield + Guild Bank Bot (1 account)

## Koyeb variables
`MONGO_URI`, `PANEL_PASSWORD`, `IGG_ID`, `DEVICE_UUID`, `ACCESS_KEY` (Secret), `ADMIN_NAME`, `PORT=8000`. Instance 1.

## Use
- **Bot ON/OFF**: OFF par bot login nahi karta (jab aap khelein). ON par online rehta hai. Default OFF. OFF ke dauraan shield renew nahi hota.
- **Auto shield**: khatam hone se 5 min pehle. Priority 1D, 12H, 8H, 4H.
- Gems se shield kharidna **abhi nahi** hai.

## Guild bank (sirf guild chat)
- `$bal` : bank resources aur aapka balance
- `$setbal Shivam II food 5m` : sirf ADMIN_NAME; balance set (add nahi) karta hai
- `$need food 5m` (ya `$need 5m`) : balance se katkar castle par bhejta hai

Deposit apne aap detect nahi hota; admin balance set kare. Bot ko Trading Post aur free march chahiye.
Guild chat channel `GUILD_CHANNEL=1` maana hai. `$bal` ka jawab na aaye to `0` try karein.
Beech mein bot band ho jaye to logs mein `CHECK transfer` aata hai; balance haath se theek karein.

## Deploy
1. Repo mein ye 5 files rakhein: `Dockerfile`, `panel.py`, `panel_tick.h`, `panel_chat.h`, `README.md`.
2. Koyeb: Web Service, builder Dockerfile, port 8000, health check `/health`, upar wale variables.
3. Redeploy, phir Runtime logs dekhein.

| Log | Matlab |
|---|---|
| `[MONGO] Connected` | Database theek |
| `[MONGO] ERROR ...` | `MONGO_URI`, password, Atlas Network Access check karein |
| `[ACCOUNT] Login ho gaya` | Game login ho gaya |
| `[ACCOUNT] Fail: ...` | Wahin likha karan theek karein |

Login tabhi hota hai jab panel par Bot **ON** ho.
