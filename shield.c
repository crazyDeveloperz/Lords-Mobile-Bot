/* Login -> shield check -> zaroorat ho to sabse chhoti shield -> admin ko mail -> logout */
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

static void mail_admins(Connection *c, const char *text) {
    const char *env = getenv("ADMIN_NAME");
    char list[256], *save = NULL;
    snprintf(list, sizeof list, "%s", env ? env : "");
    for (char *t = strtok_r(list, ",", &save); t; t = strtok_r(NULL, ",", &save)) {
        while (*t == ' ') t++;
        RequestSendMail(c, t, "Shield Bot", text);
        printf("mail send -> %s: %s\n", t, text);
    }
}

void shield_tick(Connection *c) {
    static time_t started, finished;
    static int used, code;
    if (c->server_time == 0) return;
    if (!started) { started = time(NULL); only_shield_packets = 1; }
    HeartbeatTick(c);

    if (finished) { /* mail nikalne ke liye 3s ruko, phir logout */
        if (time(NULL) - finished >= 3) { disconnect(c); exit(code); }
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

    if (left > RENEW_SECONDS) {
        printf("[RESULT] ends_in=%lld\n", left);
        snprintf(text, sizeof text, "I am alive! %sShield bacha: %lldh %lldm",
                 used ? "Naya shield laga. " : "", left / 3600, left % 3600 / 60);
    } else if (!used) {
        used = 1;
        UsePriorityShield(c);
        if (c->shield_info.pending) return;
        snprintf(text, sizeof text, "I am alive! Bag mein shield nahi hai!");
        code = 3;
    } else {
        if (!timeout) return; /* server ke jawab ka wait */
        snprintf(text, sizeof text, "I am alive! Shield lagane ka confirmation nahi mila, check karo.");
        code = 2;
    }
    mail_admins(c, text);
    finished = time(NULL);
}
