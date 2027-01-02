/* Login -> shield check -> zaroorat ho to sabse chhoti shield -> guild chat msg -> logout */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "connection.h"
#include "protocol.h"
#include "packet_enum.h"
#include "items.h"

#define RENEW_SECONDS 300
void UsePriorityShield(Connection *c);
int only_shield_packets = 0;

static void guild_say(Connection *c, const char *text) {
    RequestSendChat(c, 1, text); /* 1 = guild */
    printf("guild chat send -> %s\n", text);
}

void shield_tick(Connection *c) {
    static time_t started, finished;
    static int used, code;
    if (c->server_time == 0) return;
    if (!started) { started = time(NULL); only_shield_packets = 1; printf("[LOGIN] ok\n"); }
    HeartbeatTick(c);

    if (finished) { /* msg nikalne ke liye 3s ruko, phir logout */
        if (time(NULL) - finished >= 3) { disconnect(c); exit(code); }
        return;
    }
    int timeout = time(NULL) - started >= 40;
    if (!c->shield_info.loaded || !c->items_loaded) {
        if (timeout) { printf("[NODATA] buff=%d bag=%d\n", c->shield_info.loaded, c->items_loaded); exit(2); }
        return;
    }
    /* bag kai packet me aata hai, poora aane do */
    if (time(NULL) - started < 6) return;
    static int reported;
    if (!reported) {
        reported = 1;
        printf("[BAG] 4H=%u 8H=%u 12H=%u 1D=%u 3D=%u 7D=%u 14D=%u\n",
               c->items[SHIELD_4H].quantity, c->items[SHIELD_8H].quantity, c->items[SHIELD_12H].quantity,
               c->items[SHIELD_1D].quantity, c->items[SHIELD_3D].quantity, c->items[SHIELD_7D].quantity,
               c->items[SHIELD_14D].quantity);
    }
    long long left = c->shield_info.active
        ? (long long)(c->shield_info.begin_time + c->shield_info.duration) - (long long)c->server_time : 0;
    char text[160];

    if (left > RENEW_SECONDS) {
        printf("[RESULT] ends_in=%lld\n", left);
        snprintf(text, sizeof text, "I am Alive! %sShield bacha: %lldh %lldm",
                 used ? "Naya shield laga. " : "", left / 3600, left % 3600 / 60);
    } else if (!used) {
        used = 1;
        UsePriorityShield(c);
        if (c->shield_info.pending) return;
        snprintf(text, sizeof text, "I am Alive! Bag mein shield nahi hai!");
        code = 3;
    } else {
        if (!timeout) return; /* server ke jawab ka wait */
        snprintf(text, sizeof text, "I am Alive! Shield lagane ka confirmation nahi mila, check karo.");
        code = 2;
    }
    guild_say(c, text);
    finished = time(NULL);
}
