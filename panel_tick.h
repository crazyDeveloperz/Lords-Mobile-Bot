#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/* Runs commands from the panel and reports stock, resources and transfers */
static void PanelTick(Connection *c)
{
	static const char *N[] = {"4H","8H","12H","1D","3D","7D","14D"};
	static const uint16_t ID[] = {SHIELD_4H,SHIELD_8H,SHIELD_12H,SHIELD_1D,SHIELD_3D,SHIELD_7D,SHIELD_14D};
	static const int RT[] = {RESOURCE_FOOD,RESOURCE_ROCK,RESOURCE_WOOD,RESOURCE_ORE,RESOURCE_GOLD};
	static time_t last, began, next;
	static int sending;
	time_t now = time(NULL);
	const char *g = getenv("GUILD_CHANNEL");
	if (!c->shield_info.loaded) return;
	if (sending) {
		if (c->transfer.state == TRANSFER_WAIT_MARCH && c->transfer.remaining && now >= next) {
			c->transfer.state = TRANSFER_SEND_MARCH;
			next = now + 15;
		}
		if (c->transfer.state == TRANSFER_IDLE || !c->transfer.remaining || now - began > 600) {
			printf("[SENT] %u\n", (unsigned)(c->transfer.amount - c->transfer.remaining));
			c->transfer.state = TRANSFER_IDLE;
			sending = 0;
		}
	}
	FILE *f = fopen("panel.cmd", "r");
	if (f) {
		char line[300] = "", name[14] = "";
		int type;
		unsigned amount;
		if (!fgets(line, sizeof line, f)) line[0] = 0;
		fclose(f);
		remove("panel.cmd");
		line[strcspn(line, "\n")] = 0;
		if (!strncmp(line, "say ", 4))
			RequestSendChat(c, g ? atoi(g) : 1, line + 4);
		else if (sscanf(line, "send %d %u %13[^\n]", &type, &amount, name) == 3 && type >= 0 && type < 5) {
			if (sending || c->transfer.state != TRANSFER_IDLE || !c->supply_capacity)
				printf("[SENT] 0\n");
			else {
				c->transfer.amount = c->transfer.remaining = amount;
				c->transfer.resource_type = RT[type];
				strcpy(c->transfer.target_name, name);
				c->transfer.state = TRANSFER_FIND_TARGET;
				sending = 1; began = now; next = now + 15;
			}
		} else if (!strncmp(line, "shield ", 7)) {
			for (int i = 0; i < 7; i++)
				if (!strcmp(line + 7, N[i]) && c->items[ID[i]].quantity > 0) {
					RequestSimpleUseItem(c, ID[i], 1);
					printf("[INFO] Using SHIELD_%s (panel)\n", N[i]);
				}
		}
	}
	if (now - last >= 20) {
		last = now;
		printf("[BAG]");
		for (int i = 0; i < 7; i++) printf(" %s=%u", N[i], (unsigned)c->items[ID[i]].quantity);
		printf("\n[RSS] food=%llu stone=%llu wood=%llu ore=%llu gold=%llu\n",
			(unsigned long long)c->resources.food, (unsigned long long)c->resources.rock,
			(unsigned long long)c->resources.wood, (unsigned long long)c->resources.ore,
			(unsigned long long)c->resources.gold);
	}
}
