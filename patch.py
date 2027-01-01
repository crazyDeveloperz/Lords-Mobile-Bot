import re
def edit(path, old, new, count):
    s = open(path, newline="").read()
    assert s.count(old) == count, (path, old, s.count(old))
    open(path, "w", newline="").write(s.replace(old, new))
edit("/src/src/main.c", "command_handler(c, ", "bot_command(c, ", 2)
s = open("/src/src/main.c", newline="").read()
i = s.index("#include")
open("/src/src/main.c", "w", newline="").write('#include "connection.h"\nvoid bot_command(Connection *c, const char *player, const char *message);\n' + s[i:])
edit("/src/src/command.c", "if (strcmp(c->bot.admin_name, player_name) != 0) {", "if (0) { /* checked in bot_cmd.c */", 1)
edit("/src/CMakeLists.txt", "src/command.c", "src/command.c\n    src/bot_cmd.c", 1)
