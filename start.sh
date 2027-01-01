#!/bin/sh
# Config is built from environment variables, so no key is stored in the repo
set -eu
: "${IGG_ID:?set IGG_ID}" "${DEVICE_UUID:?set DEVICE_UUID}" "${ACCESS_KEY:?set ACCESS_KEY}" "${ADMIN_NAME:?set ADMIN_NAME}"
mkdir -p data
export SHIELD_RENEW_SECONDS=$(( ${SHIELD_RENEW_MINUTES:-5} * 60 ))
cat > config.cfg <<CFG
server.addr = ${SERVER_ADDR:-192.243.44.63}
server.port = ${SERVER_PORT:-5999}
client.version_major = ${VERSION_MAJOR:-2}
client.version_minor = ${VERSION_MINOR:-214}
client.version_patch = ${VERSION_PATCH:-328}
client.language_code = 1
data.path = ./data/
admin.name = ${ADMIN_NAME}
account.igg_id = ${IGG_ID}
account.device_uuid = ${DEVICE_UUID}
account.access_key = ${ACCESS_KEY}
command.prefix = ${COMMAND_PREFIX:-\$}
command.input = ${COMMAND_INPUT:-GUILD}
command.output = ${COMMAND_OUTPUT:-MAIL}
alliance.auto_help = ${AUTO_HELP:-false}
alliance.auto_open_gifts = ${AUTO_GIFTS:-false}
protection.enabled = true
protection.shield_always_on = ${SHIELD_ALWAYS_ON:-true}
protection.shield_on_incoming_attack = ${SHIELD_ON_ATTACK:-true}
protection.shield_on_incoming_scout = ${SHIELD_ON_SCOUT:-true}
protection.shield_priority = ${SHIELD_PRIORITY:-SHIELD_4H, SHIELD_8H, SHIELD_12H, SHIELD_1D}
CFG
# Reconnect after a disconnect, but wait 5 minutes so the server is not hammered
while true; do
    stdbuf -oL -eL ./client config.cfg || true
    echo "bot stopped, retrying in 300s"
    sleep 300
done
