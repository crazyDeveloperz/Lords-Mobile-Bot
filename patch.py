def edit(path, old, new, count=1):
    s = open(path, newline="").read()
    assert s.count(old) == count, (path, old, s.count(old))
    open(path, "w", newline="").write(s.replace(old, new))

def prepend(path, text):
    s = open(path, newline="").read()
    open(path, "w", newline="").write(text + s)

main = "/src/src/main.c"
edit(main, "BotTick(c);", "shield_tick(c);")
# Koi command ya extra request nahi
for line in ("command_handler(c, c->chat.player_name, c->chat.message);",
             "command_handler(c, c->mail.sender_name, c->mail.content);",
             "RequestRallyList(c);", "RequestAllianceMemberInfo(c);"):
    edit(main, "\t\t\t\t\t" + line, "")
prepend(main, '#include "connection.h"\nvoid shield_tick(Connection *c);\n')

# Login ke baad sirf heartbeat, item use aur chat packet jaate hain
edit("/src/src/connection.c", "if (enc) {",
     "int type = conn->data[2] | (conn->data[3] << 8);\n"
     "\tif (only_shield_packets && type != _MSG_REQUEST_ACTIVE && type != _MSG_REQUEST_USEITEM\n"
     "\t\t&& type != _MSG_REQUEST_SENDCHAT && type != 0x0b27 /* help */\n"
     "\t\t&& type != _MSG_REQUEST_ALLYPOINT && type != _MSG_REQUEST_SEND_RESHELP) return true;\n"
     '\tif (getenv("DEBUG_PACKETS")) printf("[TX] type=%d\\n", type);\n'
     "\tif (enc) {")
prepend("/src/src/connection.c", '#include <stdio.h>\n#include <stdlib.h>\n#include "packet_enum.h"\nextern int only_shield_packets;\n')
edit("/src/CMakeLists.txt", "src/command.c", "src/command.c\n    src/shield.c")
