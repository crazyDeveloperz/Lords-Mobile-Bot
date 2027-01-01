/* Login -> shield check -> zaroorat ho to sabse chhoti shield -> guild chat msg -> logout */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "connection.h"
#include "protocol.h"
#include "packet_enum.h"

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
    if (!started) { started = time(NULL); only_shield_packets = 1; }
    HeartbeatTick(c);

    if (finished) { /* msg nikalne ke liye 3s ruko, phir logout */
        /* Help ON ho to help list ke liye kam se kam 8s, max 60s */
        time_t now = time(NULL);
        if ((now - finished >= 3 && (!c->alliance.auto_help || now - started >= 8)) || now - started >= 60) { disconnect(c); exit(code); }
        return;
    }
    int timeout = time(NULL) - started >= 30;
    if (!c->shield_info.loaded || !c->items_loaded) {
        if (timeout) { printf("Shield data nahi mila\n"); exit(2); }
        return;
    }
    long long left = c->shield_info.active
        ? (long long)(c->shield_info.begin_time + c->shield_info.duration) - (long long)c->server_time : 0;
    char text[160];

    if (left > RENEW_SECONDS || getenv("NO_SHIELD")) {
        printf("[RESULT] ends_in=%lld\n", left > 0 ? left : 0);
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
    /* extra login ya shield OFF par guild chat me msg nahi */
    if (!getenv("NO_SHIELD") && (used || !getenv("QUIET"))) guild_say(c, text);
    finished = time(NULL);
}
