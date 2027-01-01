/* Admin-only commands. Replaces upstream command_handler (which let anyone send resources or use $su). */
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>
#include <time.h>
#include "command.h"
#include "items.h"
#include "protocol.h"

#define ADMINS "data/admins.txt"
#define EVENTS "data/events.log"

void ShowBankBalance(Connection *c, const char *player_name);

/* Owners come from ADMIN_NAME (comma separated); only they can add/remove admins */
static int is_owner(const char *name) {
    const char *env = getenv("ADMIN_NAME");
    char list[512], *save = NULL;
    snprintf(list, sizeof list, "%s", env ? env : "");
    for (char *t = strtok_r(list, ",", &save); t; t = strtok_r(NULL, ",", &save)) {
        while (*t == ' ') t++;
        if (strcmp(t, name) == 0) return 1;
    }
    return 0;
}

static int is_admin(const char *name) {
    if (!*name) return 0;
    if (is_owner(name)) return 1;
    FILE *f = fopen(ADMINS, "r");
    if (!f) return 0;
    char line[64];
    int found = 0;
    while (!found && fgets(line, sizeof line, f)) {
        line[strcspn(line, "\r\n")] = 0;
        found = strcmp(line, name) == 0;
    }
    fclose(f);
    return found;
}

static void set_admin(const char *name, int add) {
    FILE *in = fopen(ADMINS, "r"), *out = fopen(ADMINS ".tmp", "w");
    char line[64];
    if (!out) { if (in) fclose(in); return; }
    while (in && fgets(line, sizeof line, in)) {
        line[strcspn(line, "\r\n")] = 0;
        if (*line && strcmp(line, name)) fprintf(out, "%s\n", line);
    }
    if (add) fprintf(out, "%s\n", name);
    if (in) fclose(in);
    fclose(out);
    rename(ADMINS ".tmp", ADMINS);
}

#define GUILD_CHAT 1

/* Har reply guild chat mein jaata hai */
void guild_say(Connection *c, const char *fmt, ...) {
    char text[900];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(text, sizeof text, fmt, ap);
    va_end(ap);
    RequestSendChat(c, GUILD_CHAT, text);
}

static void reply(Connection *c, const char *to, const char *text) {
    (void)to;
    guild_say(c, "%s", text);
}

static void send_rss(Connection *c, const char *by, const char *target,
                     const char *res, const char *amount_str) {
    ResourceType type;
    uint64_t have, reserve;
    if (!strcasecmp(res, "food"))       { type = RESOURCE_FOOD; have = c->resources.food; reserve = c->bank.reserve.food; }
    else if (!strcasecmp(res, "stone")) { type = RESOURCE_ROCK; have = c->resources.rock; reserve = c->bank.reserve.rock; }
    else if (!strcasecmp(res, "wood"))  { type = RESOURCE_WOOD; have = c->resources.wood; reserve = c->bank.reserve.wood; }
    else if (!strcasecmp(res, "ore"))   { type = RESOURCE_ORE;  have = c->resources.ore;  reserve = c->bank.reserve.ore; }
    else if (!strcasecmp(res, "gold"))  { type = RESOURCE_GOLD; have = c->resources.gold; reserve = c->bank.reserve.gold; }
    else { reply(c, by, "Resource: food, wood, stone, ore, gold"); return; }

    char *end;
    double v = strtod(amount_str, &end);
    int suffix = tolower((unsigned char)*end);
    if (suffix == 'k') { v *= 1e3; end++; }
    else if (suffix == 'm') { v *= 1e6; end++; }
    else if (suffix == 'b') { v *= 1e9; end++; }
    if (*end || !(v >= 1 && v <= 4e9)) { reply(c, by, "Amount galat hai. Example: 500k, 5m, 1b"); return; }

    if (!*target || strlen(target) > 12) { reply(c, by, "Player name galat hai"); return; }
    if (c->transfer.state != TRANSFER_IDLE) { reply(c, by, "Ek transfer chal raha hai. $stop se roko"); return; }
    if (c->supply_capacity == 0) { reply(c, by, "Trading Post data nahi mila, transfer nahi ho sakta"); return; }
    if (have < reserve || v > (double)(have - reserve)) { reply(c, by, "Itna resource nahi hai. $bal dekho"); return; }

    memset(&c->transfer, 0, sizeof c->transfer);
    c->transfer.amount = c->transfer.remaining = (uint32_t)v;
    c->transfer.resource_type = type;
    snprintf(c->transfer.target_name, sizeof c->transfer.target_name, "%s", target);
    c->transfer.state = TRANSFER_FIND_TARGET;

    FILE *f = fopen(EVENTS, "a");
    if (f) { fprintf(f, "%s\t%s\t%s\t%.0f\n", by, target, res, v); fclose(f); }
    guild_say(c, "Queued: %s %s -> %s", amount_str, res, target);
}

static void shield_status(Connection *c, const char *to) {
    if (!c->shield_info.loaded) { reply(c, to, "Shield data abhi load nahi hua"); return; }
    long long left = c->shield_info.active
        ? (long long)(c->shield_info.begin_time + c->shield_info.duration) - (long long)c->server_time : 0;
    if (left <= 0) { reply(c, to, "Shield OFF hai"); return; }
    guild_say(c, "Shield baki: %lldh %lldm", left / 3600, left % 3600 / 60);
}

void bot_command(Connection *c, const char *player, const char *message) {
    if (!c->bot.command_prefix || message[0] != c->bot.command_prefix) return;
    if (!is_admin(player)) return;

    char text[128];
    snprintf(text, sizeof text, "%s", message + 1);
    for (size_t n = strlen(text); n && isspace((unsigned char)text[n - 1]); ) text[--n] = 0;

    char *arg = strchr(text, ' ');
    if (arg) { *arg++ = 0; while (*arg == ' ') arg++; } else arg = text + strlen(text);

    if (!strcasecmp(text, "alive")) reply(c, player, "I am alive!");
    else if (!strcasecmp(text, "bal")) ShowBankBalance(c, player);
    else if (!strcasecmp(text, "shield") || !strcasecmp(text, "shiled")) shield_status(c, player);
    else if (!strcasecmp(text, "stop")) { memset(&c->transfer, 0, sizeof c->transfer); reply(c, player, "Transfer roka gaya"); }
    else if (!strcasecmp(text, "admins")) {
        char out[900] = "Extra admins:", line[64];
        FILE *f = fopen(ADMINS, "r");
        while (f && fgets(line, sizeof line, f) && strlen(out) + strlen(line) < sizeof out - 1) strcat(strcat(out, " "), line);
        if (f) fclose(f);
        reply(c, player, out);
    }
    else if (!strcasecmp(text, "addadmin") || !strcasecmp(text, "deladmin")) {
        if (!is_owner(player)) reply(c, player, "Sirf owner admin badal sakta hai");
        else if (!*arg || strlen(arg) > 12 || strpbrk(arg, "\r\n\t,")) reply(c, player, "Use: $addadmin Name");
        else { set_admin(arg, tolower((unsigned char)*text) == 'a'); reply(c, player, "Admin list update ho gayi"); }
    }
    else if (!strcasecmp(text, "send")) {
        /* $send <name, spaces allowed> <resource> <amount> */
        char *amount = strrchr(arg, ' ');
        if (amount) *amount++ = 0;
        char *res = amount ? strrchr(arg, ' ') : NULL;
        if (!res) { reply(c, player, "Use: $send Name food 5m"); return; }
        *res++ = 0;
        send_rss(c, player, arg, res, amount);
    }
    else if (!strcasecmp(text, "food") || !strcasecmp(text, "wood") || !strcasecmp(text, "stone") ||
             !strcasecmp(text, "ore") || !strcasecmp(text, "gold")) send_rss(c, player, player, text, arg);
}
