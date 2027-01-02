#!/data/data/com.termux/files/usr/bin/sh
# Termux: pehli baar sab install + build, phir bot chalata hai.  sh termux.sh
cd "$(dirname "$0")" || exit 1

if [ ! -f .env ]; then
  cp .env.example .env
  sed -i 's#^MONGO_URI=.*#MONGO_URI=#' .env
  echo ".env ban gayi. 'nano .env' se values bharo (MONGO_URI me Atlas link), phir dobara chalao."
  exit 0
fi

command -v cmake >/dev/null && command -v clang >/dev/null && command -v python >/dev/null \
  || pkg install -y clang cmake make python coreutils || exit 1
python -c "import pymongo" 2>/dev/null || pip install 'pymongo>=4.9,<5' || exit 1

# pehli baar ya code badalne par build
if [ ! -x client.bin ] || [ -n "$(find client -type f -newer client.bin)" ]; then
  cmake -S client -B build && cmake --build build && cp build/client client.bin || exit 1
fi
# "client" naam ka folder hai, isliye bot ko alag folder se chalate hain
mkdir -p run && cp client.bin run/client && cp bot.py ui.py run/

# .env line by line (space ya & wali value bhi sahi rahe)
while IFS= read -r line || [ -n "$line" ]; do
  line=$(printf '%s' "$line" | tr -d '\r')
  case "$line" in ''|'#'*) ;; *=*) export "$line" ;; esac
done < .env

termux-wake-lock
cd run || exit 1
while true; do
  python -u bot.py 2>&1 | tee -a bot.log
  echo "Bot band hua, 30s baad dobara (rokne ke liye Ctrl+C do baar)"
  sleep 30
done
