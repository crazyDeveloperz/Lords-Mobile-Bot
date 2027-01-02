/* Hamesha online: heartbeat, shield 5 min ya kam bache to lagao, har 60s status */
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

/* data/control.txt: "off" ya "4H,8H,1D" (panel se) */
static int read_control(Connection *c) {
    static const char *names[] = {"4H","8H","12H","1D","3D","7D","14D"};
    static const uint16_t ids[] = {SHIELD_4H,SHIELD_8H,SHIELD_12H,SHIELD_1D,SHIELD_3D,SHIELD_7D,SHIELD_14D};
    char line[64] = "";
    FILE *f = fopen("data/control.txt", "r");
    if (!f) return 0;
    if (!fgets(line, sizeof line, f)) line[0] = 0;
    fclose(f);
    int n = 0;
    for (char *t = strtok(line, ",\n"); t; t = strtok(NULL, ",\n"))
        for (int i = 0; i < 7; i++)
            if (!strcmp(t, names[i]) && n < 7) c->protection.shield_priority[n++] = ids[i];
    c->protection.shield_priority_count = n;
    return n;
}

void shield_tick(Connection *c) {
    static time_t started, seen_at, checked, reported, asked, retry_at;
    static uint64_t seen;
    time_t now = time(NULL);
    if (c->server_time == 0) return;
    if (!started) { started = seen_at = now; only_shield_packets = 1; printf("[LOGIN] ok\n"); }
    HeartbeatTick(c);
    if (c->server_time != seen) { seen = c->server_time; seen_at = now; }
    if (now - seen_at >= 180) { printf("[FAIL] silent\n"); disconnect(c); exit(4); }

    if (now == checked) return; /* second me ek baar */
    checked = now;
    if (!c->shield_info.loaded || !c->items_loaded) {
        if (now - started >= 60) { printf("[FAIL] nodata\n"); disconnect(c); exit(2); }
        return;
    }
    if (now - started < 6) return; /* bag poora aane do */

    long long server_now = (long long)seen + (now - seen_at);
    long long left = c->shield_info.active
        ? (long long)(c->shield_info.begin_time + c->shield_info.duration) - server_now : 0;
    if (left < 0) left = 0;

    if (asked) {
        if (!c->shield_info.pending && left > RENEW_SECONDS) {
            asked = 0;
            reported = 0;
            printf("[USED] ok\n");
            RequestSendChat(c, 1, "I am Alive! Naya shield laga.");
        } else if (now - asked >= 30) { /* dobara login par asli time pata chalega */
            printf("[FAIL] noconfirm\n"); disconnect(c); exit(2);
        }
        return;
    }
    if (now - reported >= 60) {
        reported = now;
        printf("[STATUS] ends_in=%lld\n", left);
        printf("[BAG] 4H=%u 8H=%u 12H=%u 1D=%u 3D=%u 7D=%u 14D=%u\n",
               c->items[SHIELD_4H].quantity, c->items[SHIELD_8H].quantity, c->items[SHIELD_12H].quantity,
               c->items[SHIELD_1D].quantity, c->items[SHIELD_3D].quantity, c->items[SHIELD_7D].quantity,
               c->items[SHIELD_14D].quantity);
    }
    if (left > RENEW_SECONDS || now < retry_at || !read_control(c)) return;
    UsePriorityShield(c);
    if (c->shield_info.pending) asked = now;
    else { printf("[FAIL] nobag\n"); retry_at = now + 600; }
}
