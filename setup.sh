#!/bin/sh
# Ubuntu/Debian VPS: Docker install karke bot chalata hai
set -e
cd "$(dirname "$0")"
command -v docker >/dev/null || curl -fsSL https://get.docker.com | sudo sh
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
  echo ".env ban gayi. 'nano .env' se values bharo, phir ./setup.sh dobara chalao."
  exit 0
fi
if grep -q '^MONGO_URI=mongodb://mongo:' .env; then
  sudo docker compose --profile localdb up -d --build
else
  sudo docker compose up -d --build
fi
echo "Bot chalu. Log: sudo docker compose logs -f bot"
