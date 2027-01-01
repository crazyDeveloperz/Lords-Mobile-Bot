#!/bin/sh
# Config is built from environment variables, so no key is stored in the repo
set -eu
: "${IGG_ID:?set IGG_ID}" "${DEVICE_UUID:?set DEVICE_UUID}" "${ACCESS_KEY:?set ACCESS_KEY}" "${ADMIN_NAME:?set ADMIN_NAME}"
mkdir -p data
export SHIELD_RENEW_SECONDS=$(( ${SHIELD_RENEW_MINUTES:-5} * 60 ))
# SHIELD_PRIORITY = kaunse shields, SHIELD_SMALLEST_FIRST = order
WANTED=$(echo ",${SHIELD_PRIORITY:-SHIELD_4H,SHIELD_8H,SHIELD_12H,SHIELD_1D,SHIELD_3D,SHIELD_7D,SHIELD_14D}," | tr -d ' ')
SIZES="4H 8H 12H 1D 3D 7D 14D"
[ "${SHIELD_SMALLEST_FIRST:-true}" = "false" ] && SIZES="14D 7D 3D 1D 12H 8H 4H"
ORDER=""
for s in $SIZES; do
    case "$WANTED" in *",SHIELD_$s,"*) ORDER="${ORDER:+$ORDER, }SHIELD_$s" ;; esac
done
: "${ORDER:?SHIELD_PRIORITY galat hai}"
cat > config.cfg <<CFG
server.addr = ${SERVER_ADDR:-192.243.44.63}
server.port = ${SERVER_PORT:-5999}
client.version_major = ${VERSION_MAJOR:-2}
client.version_minor = ${VERSION_MINOR:-214}
client.version_patch = ${VERSION_PATCH:-328}
client.language_code = 1
data.path = ./data/
admin.name = ${ADMIN_NAME%%,*}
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
protection.shield_priority = ${ORDER}
CFG
# Login kam se kam: har jaldi disconnect par wait double (max 1 ghanta)
BASE=${RECONNECT_SECONDS:-300}
DELAY=$BASE
while true; do
    START=$(date +%s)
    stdbuf -oL -eL ./client config.cfg || true
    RAN=$(( $(date +%s) - START ))
    [ "$RAN" -ge 600 ] && DELAY=$BASE
    echo "bot stopped after ${RAN}s, retrying in ${DELAY}s"
    sleep "$DELAY"
    if [ "$RAN" -lt 600 ]; then DELAY=$(( DELAY * 2 )); [ "$DELAY" -gt 3600 ] && DELAY=3600; fi
done
