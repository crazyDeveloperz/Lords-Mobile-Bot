# Lords Mobile Shield Bot
Sirf shield. Har 3 min MongoDB check hota hai; 5 min ya kam bache to login, priority wali shield, guild chat msg, logout. Priority panel se set hoti hai (default 4H, 8H, 24H).
Web panel: app URL, password PANEL_PASSWORD. Auto Shield on/off.
Auto Shield ON ya priority save karne par turant check hota hai. Redeploy par login tabhi hota hai jab Mongo me 5 min ya kam bacha ho.

Koyeb variables: IGG_ID, DEVICE_UUID, ACCESS_KEY, ADMIN_NAME, MONGO_URI, PANEL_PASSWORD (keys Secret rakho).
Optional: VERSION_MAJOR/MINOR/PATCH, SERVER_ADDR, SERVER_PORT, MONGO_DB, PORT (8000), DEBUG_PACKETS.
Health check: /health, port 8000. Instance 1 hi rakho. Free instance ho to har 5 min ping karo.

Game bot IGG rules ke khilaf hai, account ban ho sakta hai.
