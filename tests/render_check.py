"""Offline render check: builds every message and keyboard and validates them.

Run: API_ID=1 API_HASH=x BOT_TOKEN=x OWNER_ID=1 python tests/render_check.py
"""
import re
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, ".")
from bot.core.config_manager import ZxConfig

ZxConfig.load()

from bot.helper import status_ui
from bot.modules import advanced_leech, bot_settings, basic, direct_leech, user_settings
from bot.helper import restart

ALLOWED = set("㊂⌬➲╭┠╰✓✘━●○⟳⫷⫸⬤◔") | set("ᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ")
BUTTON_EXTRA = set("»«")  # page marker "» n «" required by the design
failures = []


def check_text(label, text):
    if len(text) > 4096:
        failures.append(f"{label}: longer than 4096")
    for ch in text:
        if ord(ch) > 127 and ch not in ALLOWED:
            failures.append(f"{label}: disallowed character {ch!r}")
    for tag in ("b", "i", "u", "code", "blockquote", "a"):
        if len(re.findall(rf"<{tag}[ >]", text)) != text.count(f"</{tag}>"):
            failures.append(f"{label}: unbalanced <{tag}>")


def check_markup(label, mk):
    for row in mk.inline_keyboard:
        for b in row:
            if b.callback_data and len(str(b.callback_data).encode()) > 64:
                failures.append(f"{label}: callback too long {b.callback_data}")
            for ch in b.text:
                if ord(ch) > 127 and ch not in ALLOWED | BUTTON_EXTRA:
                    failures.append(f"{label}: button char {ch!r} in {b.text!r}")


def screen(label, result):
    text, mk = result
    check_text(label, text)
    check_markup(label, mk)
    return text, mk


user = SimpleNamespace(id=7, username="tester", first_name="Tester", mention="<a href='tg://user?id=7'>Tester</a>")
msg = SimpleNamespace(from_user=user, link="https://t.me/c/1/2")
for i, (stage, engine) in enumerate([("Downloading", "Direct"), ("Downloading", "qBittorrent"), ("Uploading", "yt-dlp"), ("Splitting", "Direct"), ("Downloading", "Direct")]):
    gid = f"zx{i}abc"
    direct_leech.ACTIVE_TASKS[gid] = {
        "gid": gid, "file_name": f"File <{i}>.mkv", "stage": stage, "pct": 33.3 * (i % 3), "done_size": "1.00 GB",
        "total_size": "3.00 GB", "speed": "5.00 MB", "eta": "4m 2s", "engine_name": engine, "mode_engine": engine,
        "user_label": "@tester", "source_message": msg, "started_at": time.time() - 90, "seeders": 12, "leechers": 3,
    }

text, mk = screen("status", status_ui.build_status_page(1))
print(text, "\n---\n", [[b.text for b in r] for r in mk.inline_keyboard])
text, mk = screen("status p2", status_ui.build_status_page(2))
print([[b.text for b in r] for r in mk.inline_keyboard])
check_text("stats", status_ui.build_stats_only())
check_text("single", status_ui.render_task_text(direct_leech.ACTIVE_TASKS["zx1abc"]))
print("---\n", status_ui.render_task_text(direct_leech.ACTIVE_TASKS["zx1abc"]))
ZxConfig.STATUS_QUOTE = True
check_text("quote", status_ui.build_status_page(1)[0])
ZxConfig.STATUS_QUOTE = False

screen("bs main", bot_settings.main_ui())
total = len(ZxConfig.names())
print("variables:", total)
for page in range(1, (total + 9) // 10 + 1):
    screen(f"vars {page}", bot_settings.vars_ui(page))
for name in ZxConfig.names():
    screen(f"var {name}", bot_settings.var_ui(name, 1))
    screen(f"edit {name}", (bot_settings.edit_ui(name, 1, False, "bad")))
for key in bot_settings.GROUPS:
    screen(f"group {key}", bot_settings.group_ui(key))
    for v in bot_settings.GROUPS[key][1]:
        screen(f"gvar {v}", bot_settings.var_ui(v, key))
screen("files", bot_settings.files_ui())
screen("io", bot_settings.io_ui("note"))
print(bot_settings.var_ui("DISABLE_LEECH", 1)[0])
ZxConfig.DISABLE_LEECH = True
print([[b.text for b in r] for r in bot_settings.var_ui("DISABLE_LEECH", 1)[1].inline_keyboard])
ZxConfig.DISABLE_LEECH = False

screen("us main", user_settings.main_ui(user))
screen("us universal", user_settings.universal_ui(user))
screen("us leech", user_settings.leech_ui(user))
print(user_settings.leech_ui(user)[0])
for key in user_settings.PAGES:
    screen(f"us page {key}", user_settings.page_ui(key, 7))
    screen(f"us edit {key}", user_settings.page_ui(key, 7, editing=True, error="bad"))
print(user_settings.page_ui("lprefix", 7, editing=True)[0])
check_text("quick", basic._quick_guide(""))
for page in ("basic", "users", "admin"):
    check_text(f"help {page}", basic.help_page(page, ""))
check_markup("help menu", basic.help_menu(1, True))
from bot.helper import sys_stats
check_text("stats bot", sys_stats.render_bot_stats())
check_text("stats os", sys_stats.render_os_stats())
from bot.helper.leech_flags import parse_flags
assert parse_flags("https://x.y/f.mkv -n My New Name.mkv -d -sp 1.5GB") == ("https://x.y/f.mkv", {"n": "My New Name.mkv", "d": True, "sp": 1610612736}), "flags"
assert parse_flags("-n Name") == ("", {"n": "Name"}), "flags name only"
check_text("short", basic._short_guide(""))
check_text("full", basic.full_help(""))
print(basic.full_help("")[:600])
check_text("restart", restart.restart_text([{"name": "a<b", "user": "@x", "user_id": 7}]))
print(restart.restart_text([{"name": "a<b", "user": "@x", "user_id": 7}]))
from bot.helper.task_msgs import cancelled_text, failed_text
from bot.helper.upload_utils import send_task_completed
check_text("cancel", cancelled_text("n", "zx1", "u", "Downloading", "Direct", time.time() - 5))
print(cancelled_text("n", "zx1", "u", "Downloading", "Direct", time.time() - 5))
check_text("fail", failed_text("n", "Downloading", "boom <x>", "u"))
from bot.helper.fmt import denied
check_text("denied", denied())
print(failed_text("n", "Downloading", "boom <x>", "u"))

print("FAILURES:" if failures else "all checks passed")
for f in failures:
    print(" ", f)
sys.exit(1 if failures else 0)
