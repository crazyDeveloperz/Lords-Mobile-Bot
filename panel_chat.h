#include <stdio.h>
#include <stdlib.h>
extern uint8_t g_chat_channel;
/* Guild chat "$..." messages go to the panel, tagged with a per-run secret */
static void PanelChat(Connection *c)
{
	const char *t = getenv("PANEL_TOKEN"), *g = getenv("GUILD_CHANNEL");
	if (!t || c->chat.message[0] != '$' || g_chat_channel != (g ? atoi(g) : 1)) return;
	for (char *p = c->chat.message; *p; p++)
		if (*p == '\n' || *p == '\r' || *p == '\t') *p = ' ';
	printf("\n[CMD %s]\t%s\t%.80s\n", t, c->chat.player_name, c->chat.message);
}
