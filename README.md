# Lords Mobile Shield Bot
Sirf shield. Har 3 min MongoDB check hota hai; 5 min ya kam bache to login, sabse chhoti shield, admin ko mail, logout.
Web panel: Koyeb app URL, password PANEL_PASSWORD. Panel se Auto Shield aur Help on/off.
Auto gather is version mein nahi hai.

Login par guild help bhi hota hai (AUTO_HELP = true/false). Deploy hote hi login hota hai, phir har 1 ghante (EXTRA_LOGIN_MIN, default 60, 0 = band).
Start/redeploy aur panel se Auto Shield ON karne par turant check-login hota hai. Hourly login me game ka asli shield time bhi check hota hai.

Koyeb variables: IGG_ID, DEVICE_UUID, ACCESS_KEY, ADMIN_NAME, MONGO_URI, PANEL_PASSWORD (keys Secret rakho).
Optional: VERSION_MAJOR/MINOR/PATCH, SERVER_ADDR, SERVER_PORT, MONGO_DB, PORT (8000), DEBUG_PACKETS.
Health check: /health, port 8000. Instance 1 hi rakho. Free instance ho to har 5 min ping karo.

Game bot IGG rules ke khilaf hai, account ban ho sakta hai.
