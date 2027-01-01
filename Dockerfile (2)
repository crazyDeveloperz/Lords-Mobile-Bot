FROM debian:bookworm-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends git gcc libc6-dev cmake make ca-certificates
RUN git clone https://github.com/halloweeks/lords-mobile-bot /src && git -C /src checkout 7edf561bae136e918d7d2c0322b780a249da1ed8
# Fix: shield_always_on was setting protection.enabled
RUN sed -i '/"protection.shield_always_on"/,/return true/ s/c->protection.enabled =/c->protection.shield_always_on =/' /src/src/config.c \
 && grep -q 'c->protection.shield_always_on = (strcmp' /src/src/config.c
# Fix: retry after 60s (a failed use stayed pending forever), track 14D, configurable renew time, report expiry to panel
RUN cd /src/src \
 && sed -i 's/if (c->shield_info.pending)/static time_t last_try; if (time(NULL) - last_try < 60)/' protocol.c \
 && sed -i '/^void UsePriorityShield/,/No shield items/ s/for (uint8_t i = 0;/last_try = time(NULL); for (uint8_t i = 0;/' protocol.c \
 && sed -i 's/item_id == SHIELD_7D) {/item_id == SHIELD_7D || item_id == SHIELD_14D) {/' protocol.c \
 && sed -i 's/remaining_time > 300)/remaining_time > (uint32_t)atoi(getenv("SHIELD_RENEW_SECONDS")))/' protocol.c \
 && sed -i '/printf("\[INFO\] Shield expires in/ s/$/\nprintf("[SHIELD] ends_in=%llu\\n", (unsigned long long)remaining);/' protocol.c \
 && sed -i '/c->shield_info.duration   =   read_u32/ s/$/\nprintf("[SHIELD] ends_in=%lld\\n", (long long)(c->shield_info.begin_time + c->shield_info.duration) - (long long)c->server_time);/' protocol.c \
 && sed -i '1i #include <stdlib.h>\n#include <time.h>' protocol.c \
 && grep -q 'last_try < 60' protocol.c && grep -q 'last_try = time' protocol.c \
 && grep -q '== SHIELD_14D) {' protocol.c && grep -q SHIELD_RENEW_SECONDS protocol.c \
 && test "$(grep -c 'SHIELD\] ends_in' protocol.c)" = 2
# Panel button, alerts, recall settings, and expired-shield fix for attack/scout
COPY panel_tick.h /src/src/
RUN cd /src/src \
 && sed -i '/^void ShieldTick/i #include "panel_tick.h"' protocol.c \
 && sed -i '/^void ShieldTick/,/protection.enabled/ s/if (!c->protection.enabled)/PanelTick(c); if (!c->protection.enabled)/' protocol.c \
 && sed -i '/^static void WhenEnemy[A-Za-z]*Turf/,/UsePriorityShield/ s/if (c->shield_info.active)/if (c->shield_info.active \&\& c->shield_info.begin_time + c->shield_info.duration > c->server_time)/' protocol.c \
 && sed -i '/^static void WhenEnemyScoutApproachingTurf/{n;s/{/{ printf("[ALERT] Scout aa raha hai\\n");/}' protocol.c \
 && sed -i '/^static void WhenEnemyArmyApproachingTurf/{n;s/{/{ printf("[ALERT] Attack aa raha hai\\n");/}' protocol.c \
 && for k in attack scout conflict; do sed -i "/strcmp(key, \"protection.shield_priority\")/i if (strcmp(key, \"protection.recall_on_incoming_$k\") == 0) { c->protection.recall_on_incoming_$k = (strcmp(value, \"true\") == 0); return true; }" config.c; done \
 && test "$(grep -c 'ALERT' protocol.c)" = 2 && grep -q 'PanelTick(c); if' protocol.c && grep -q recall_on_incoming_conflict config.c
# Guild bank: only guild chat reaches the panel; built-in open withdraw commands are disabled
RUN cd /src/src \
 && sed -i '/uint8_t alli_or_king = read_u8/ s/$/\ng_chat_channel = alli_or_king;/' protocol.c \
 && sed -i '1i #include <stdint.h>\nuint8_t g_chat_channel = 255;' protocol.c \
 && sed -i 's/command_handler(c, c->chat.player_name, c->chat.message);/PanelChat(c);/; /command_handler(c, c->mail.sender_name/d' main.c \
 && sed -i '/^void BotTick/i #include "panel_chat.h"' main.c \
 && grep -q 'g_chat_channel = alli_or_king' protocol.c && grep -q 'PanelChat(c);' main.c && ! grep -q 'command_handler(c,' main.c
COPY panel_chat.h /src/src/
RUN cmake -S /src -B /src/build && cmake --build /src/build

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-aiohttp python3-pymongo python3-dnspython ca-certificates
WORKDIR /app
COPY --from=build /src/build/client .
COPY panel.py ./
EXPOSE 8000
CMD ["python3", "-u", "panel.py"]
