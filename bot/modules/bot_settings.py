import json
import os
import sys

from wzgram import filters

from bot.core.config_info import describe, is_sensitive
from bot.core.config_manager import ZxConfig
from bot.core.db_manager import DbManager
from bot.core.zx_client import ZxClient
from bot.helper.buttons import btn, markup
from bot.helper.fmt import denied, esc, notice, ok, title, tree
from bot.helper.restart import RESTART_FILE, save_tasks
from bot.helper.security import is_owner

OWNER_INPUT_STATE = {}
PRIVATE_DIR = "private_files"
PER_PAGE = 10
PAGE_ROW = 6

CATEGORIES = [
    ("vars", "Config Variables"),
    ("session", "User Session"),
    ("files", "Private Files"),
    ("aria", "Aria2c Settings"),
    ("short", "Shortener Settings"),
    ("io", "Import/Export Settings"),
]

# Categories that are a short list of config variables.
GROUPS = {
    "session": ("User Session", ["SESSION_STRING", "USER_TRANSMISSION"]),
    "aria": ("Aria2c Settings", ["ARIA2_OPTIONS"]),
    "short": ("Shortener Settings", ["SHORTENER_DOMAIN", "SHORTENER_API_KEY", "VERIFY_TOKEN_ENABLED", "TOKEN_EXPIRY_HOURS"]),
}

PRIVATE_FILES = {
    "cookies": ("Cookies.txt", "Cookies used by yt-dlp for users who have no cookies of their own."),
    "token": ("Token.pickle", "Google Drive token file for cloud uploads."),
    "rclone": ("rclone.conf", "rclone configuration file."),
}


def private_path(key):
    return os.path.join(PRIVATE_DIR, PRIVATE_FILES[key][0])


def _value_text(name):
    value = getattr(ZxConfig, name, "")
    if is_sensitive(name):
        return "Set" if value not in ("", None, 0) else "Not Set"
    if value in ("", None):
        return "Not Set"
    return esc(str(value)[:200])


def _default_text(name):
    default = ZxConfig.default(name)
    if is_sensitive(name) or default in ("", None):
        return "Not Set"
    return esc(str(default)[:200])


def _rows(buttons, per_row=2):
    return [buttons[i:i + per_row] for i in range(0, len(buttons), per_row)]


def _bottom(back):
    return [btn("Back", back, "primary"), btn("Close", "bs|close", "danger")]


# ---- screens ------------------------------------------------------------

def main_ui():
    text = "㊂ <b><u>Bot Settings :</u></b>\n\n<i>Select a category below to view or edit configuration:</i>"
    rows = [[btn(label, f"bs|cat|{key}")] for key, label in CATEGORIES]
    rows.append([btn("Close", "bs|close", "danger")])
    return text, markup(rows)


def vars_ui(page=1):
    names = ZxConfig.names()
    total = max(1, -(-len(names) // PER_PAGE))
    page = max(1, min(page, total))
    chunk = names[(page - 1) * PER_PAGE: page * PER_PAGE]
    rows = _rows([btn(n, f"bs|var|{n}|{page}") for n in chunk])
    rows.append(_bottom("bs|main"))
    numbers = [
        btn(f"» {i} «", f"bs|vars|{i}", "success") if i == page else btn(str(i), f"bs|vars|{i}")
        for i in range(1, total + 1)
    ]
    rows += [numbers[i:i + PAGE_ROW] for i in range(0, len(numbers), PAGE_ROW)]
    text = f"<b>Config Variables</b> | <b>Page: {page}</b>"
    return text, markup(rows)


def group_ui(key):
    name, variables = GROUPS[key]
    rows = [[btn(v, f"bs|var|{v}|{key}")] for v in variables]
    rows.append(_bottom("bs|main"))
    if key == "session":
        client = "Running" if ZxClient.user else "Stopped"
        premium = "Yes" if ZxClient.IS_PREMIUM_USER else "No"
        info = tree([
            ("Session", _value_text("SESSION_STRING")),
            ("User Client", client),
            ("Premium", premium),
            "Changing the session string needs a restart.",
        ])
    elif key == "aria":
        info = tree([
            ("Options", _value_text("ARIA2_OPTIONS")),
            "Saved for aria2c downloads. The current direct engine does not use them yet.",
        ])
    else:
        info = tree([
            ("Domain", _value_text("SHORTENER_DOMAIN")),
            ("Verification", _value_text("VERIFY_TOKEN_ENABLED")),
            "Select a variable to edit it.",
        ])
    return f"{title(name)}\n{info}", markup(rows)


def var_ui(name, origin):
    back = f"bs|vars|{origin}" if str(origin).isdigit() else f"bs|cat|{origin}"
    text = f"{title(esc(name))}\n" + tree([
        ("Value", f"<code>{_value_text(name)}</code>"),
        ("Default", f"<code>{_default_text(name)}</code>"),
        esc(describe(name)),
    ])
    rows = []
    if isinstance(ZxConfig.default(name), bool):
        rows.append([btn("True", f"bs|set|{name}|1|{origin}", "success"),
                     btn("False", f"bs|set|{name}|0|{origin}", "success")])
    else:
        rows.append([btn("Edit Value", f"bs|edit|{name}|{origin}", "success")])
    if ZxConfig.is_changed(name):
        rows.append([btn("Reset", f"bs|reset|{name}|{origin}", "danger")])
    rows.append(_bottom(back))
    return text, markup(rows)


def edit_ui(name, origin, error=None):
    default = ZxConfig.default(name)
    kind = "a whole number" if isinstance(default, int) and not isinstance(default, bool) else "the new value"
    rows = [f"Send {kind} now.", "Send <code>none</code> to clear it."]
    if error:
        rows.insert(0, f"✘ {esc(error)}")
    text = f"{title(esc(name))}\n{tree(rows)}"
    return text, markup([[btn("Stop Edit", f"bs|stop|{name}|{origin}", "danger")]])


def files_ui():
    rows = [[btn(label, f"bs|pf|{key}")] for key, (label, _) in PRIVATE_FILES.items()]
    rows.append(_bottom("bs|main"))
    lines = [(label, "Uploaded" if os.path.isfile(private_path(key)) else "Not Set")
             for key, (label, _) in PRIVATE_FILES.items()]
    return f"{title('Private Files')}\n{tree(lines)}", markup(rows)


def file_ui(key):
    label, description = PRIVATE_FILES[key]
    present = os.path.isfile(private_path(key))
    text = f"{title(label)}\n" + tree([
        ("Status", "Uploaded" if present else "Not Set"),
        esc(description),
    ])
    rows = [[btn("Upload File", f"bs|pfup|{key}", "success")]]
    if present:
        rows.append([btn("Remove", f"bs|pfrm|{key}", "danger")])
    rows.append(_bottom("bs|cat|files"))
    return text, markup(rows)


def io_ui(note=None):
    rows = ["Export saves the current values of non-secret variables to a JSON file.",
            "Import reads a JSON file of the same format and applies it."]
    if note:
        rows.insert(0, note)
    text = f"{title('Import/Export Settings')}\n{tree(rows)}"
    buttons = [
        [btn("Export Settings", "bs|export", "success"), btn("Import Settings", "bs|import", "success")],
        _bottom("bs|main"),
    ]
    return text, markup(buttons)


# ---- actions ------------------------------------------------------------

def apply_var(name, value):
    ZxConfig.set(name, value)
    DbManager.update_bot_config(name, value)


def reset_var(name):
    ZxConfig.set(name, ZxConfig.default(name))
    DbManager.delete_bot_config(name)


def parse_value(name, raw):
    raw = raw.strip()
    default = ZxConfig.default(name)
    if raw.lower() == "none" and isinstance(default, str):
        return ""
    value = ZxConfig.coerce(name, raw)
    if name == "STATUS_REFRESH_SEC":
        value = max(3, value)
    return value


async def _close(query):
    reply = query.message.reply_to_message
    await query.message.delete()
    if reply:
        try:
            await reply.delete()
        except Exception:
            pass


def load_bsetting_handlers():
    bot = ZxClient.bot
    suffix = ZxConfig.CMD_SUFFIX

    @bot.on_message(filters.command([f"bsetting{suffix}", "bs"]))
    async def bsetting_cmd(_, message):
        if not message.from_user or not is_owner(message.from_user.id):
            return await message.reply_text(denied("Only the owner can open the bot settings."))
        OWNER_INPUT_STATE.pop(message.from_user.id, None)
        text, buttons = main_ui()
        await message.reply_text(text, reply_markup=buttons, reply_to_message_id=message.id)

    @bot.on_message(filters.command([f"auth{suffix}", f"unauth{suffix}"]))
    async def auth_cmd(_, message):
        if not message.from_user or not is_owner(message.from_user.id):
            return await message.reply_text(denied("Owner only command."))

        is_add = message.command[0].startswith("auth")
        if message.reply_to_message and message.reply_to_message.from_user:
            target_id = message.reply_to_message.from_user.id
        elif len(message.command) > 1 and message.command[1].lstrip("-").isdigit():
            target_id = int(message.command[1])
        else:
            target_id = message.chat.id

        auth_list = list(DbManager.get_bot_config().get("auth_chats", []))
        if is_add:
            if target_id not in auth_list:
                auth_list.append(target_id)
                DbManager.update_bot_config("auth_chats", auth_list)
            text = ok("Access Granted", [("ID", f"<code>{target_id}</code>")])
        else:
            if target_id in auth_list:
                auth_list.remove(target_id)
                DbManager.update_bot_config("auth_chats", auth_list)
            text = ok("Access Removed", [("ID", f"<code>{target_id}</code>")])
        await message.reply_text(text)

    @bot.on_message(filters.command([f"addadmin{suffix}", f"rmadmin{suffix}"]))
    async def admin_cmd(_, message):
        if not message.from_user or not is_owner(message.from_user.id):
            return await message.reply_text(denied("Owner only command."))

        is_add = message.command[0].startswith("addadmin")
        if message.reply_to_message and message.reply_to_message.from_user:
            target_id = message.reply_to_message.from_user.id
        elif len(message.command) > 1 and message.command[1].isdigit():
            target_id = int(message.command[1])
        else:
            return await message.reply_text(notice("Reply to a user or send a user ID."))

        DbManager.update_user_data(target_id, {"is_admin": is_add})
        await message.reply_text(ok("Admin Promoted" if is_add else "Admin Removed",
                                    [("User", f"<code>{target_id}</code>")]))

    @bot.on_message(filters.command([f"log{suffix}"]))
    async def log_cmd(_, message):
        if not message.from_user or not is_owner(message.from_user.id):
            return
        if os.path.exists("zxzone.log"):
            await message.reply_document("zxzone.log", caption=title("System Log"))
        else:
            await message.reply_text(notice("No log file found.", "Log", "fail"))

    @bot.on_message(filters.command([f"restart{suffix}"]))
    async def restart_cmd(_, message):
        if not message.from_user or not is_owner(message.from_user.id):
            return await message.reply_text(denied("Owner only command."))
        sent = await message.reply_text(notice("Restarting the bot. Running tasks will stop.", "Restarting"))
        try:
            with open(RESTART_FILE, "w", encoding="utf-8") as handle:
                json.dump({"chat_id": sent.chat.id, "message_id": sent.id}, handle)
        except OSError:
            pass
        save_tasks()
        try:
            await ZxClient.stop_clients()
        except Exception:
            pass
        os.execl(sys.executable, sys.executable, "-m", "bot.main")

    @bot.on_callback_query(filters.regex(r"^bs\|"))
    async def bsetting_callbacks(_, query):
        if not is_owner(query.from_user.id):
            return await query.answer("Owner only panel.", show_alert=True)

        uid = query.from_user.id
        parts = query.data.split("|")
        action = parts[1]
        msg = query.message

        if action == "close":
            OWNER_INPUT_STATE.pop(uid, None)
            return await _close(query)

        if action in ("main", "cat", "vars", "var", "pf") or action in ("stop",):
            OWNER_INPUT_STATE.pop(uid, None)

        if action == "main":
            text, buttons = main_ui()
        elif action == "cat":
            key = parts[2]
            if key == "vars":
                text, buttons = vars_ui(1)
            elif key == "files":
                text, buttons = files_ui()
            elif key == "io":
                text, buttons = io_ui()
            else:
                text, buttons = group_ui(key)
        elif action == "vars":
            text, buttons = vars_ui(int(parts[2]))
        elif action in ("var", "stop"):
            text, buttons = var_ui(parts[2], parts[3])
        elif action == "set":
            name, value, origin = parts[2], parts[3] == "1", parts[4]
            apply_var(name, value)
            text, buttons = var_ui(name, origin)
        elif action == "reset":
            reset_var(parts[2])
            text, buttons = var_ui(parts[2], parts[3])
        elif action == "edit":
            name, origin = parts[2], parts[3]
            OWNER_INPUT_STATE[uid] = {"kind": "var", "name": name, "origin": origin, "msg": msg}
            text, buttons = edit_ui(name, origin)
        elif action == "pf":
            text, buttons = file_ui(parts[2])
        elif action == "pfup":
            key = parts[2]
            OWNER_INPUT_STATE[uid] = {"kind": "file", "key": key, "msg": msg}
            text = f"{title(PRIVATE_FILES[key][0])}\n{tree(['Send the file as a document now.'])}"
            buttons = markup([[btn("Stop Edit", f"bs|pf|{key}", "danger")]])
        elif action == "pfrm":
            key = parts[2]
            try:
                os.remove(private_path(key))
            except OSError:
                pass
            text, buttons = file_ui(key)
        elif action == "export":
            data = {n: getattr(ZxConfig, n) for n in ZxConfig.names() if not is_sensitive(n)}
            os.makedirs(PRIVATE_DIR, exist_ok=True)
            path = os.path.join(PRIVATE_DIR, "zxzone_settings.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2, ensure_ascii=False)
            await query.message.reply_document(path, caption=title("Settings Export"))
            os.remove(path)
            return await query.answer("Exported")
        elif action == "import":
            OWNER_INPUT_STATE[uid] = {"kind": "import", "msg": msg}
            text = f"{title('Import Settings')}\n{tree(['Send the exported JSON file as a document now.'])}"
            buttons = markup([[btn("Stop Edit", "bs|cat|io", "danger")]])
        else:
            return await query.answer()
        try:
            await msg.edit_text(text, reply_markup=buttons, disable_web_page_preview=True)
        except Exception:
            pass
        await query.answer()

    @bot.on_message(filters.private | filters.group, group=6)
    async def capture_owner_input(_, message):
        if not message.from_user or message.from_user.id not in OWNER_INPUT_STATE:
            return
        if message.text and message.text.startswith("/"):
            return
        uid = message.from_user.id
        state = OWNER_INPUT_STATE[uid]
        panel_msg = state["msg"]
        kind = state["kind"]

        async def drop():
            try:
                await message.delete()
            except Exception:
                pass

        if kind == "var":
            name, origin = state["name"], state["origin"]
            try:
                value = parse_value(name, message.text or "")
            except ValueError as error:
                await drop()
                text, buttons = edit_ui(name, origin, str(error))
                return await panel_msg.edit_text(text, reply_markup=buttons)
            OWNER_INPUT_STATE.pop(uid, None)
            apply_var(name, value)
            await drop()
            text, buttons = var_ui(name, origin)
            return await panel_msg.edit_text(text, reply_markup=buttons)

        if kind == "file":
            if not message.document:
                return await message.reply_text(notice("Send the file as a document.", "Invalid File", "fail"))
            key = state["key"]
            os.makedirs(PRIVATE_DIR, exist_ok=True)
            await message.download(file_name=os.path.abspath(private_path(key)))
            OWNER_INPUT_STATE.pop(uid, None)
            await drop()
            text, buttons = file_ui(key)
            return await panel_msg.edit_text(text, reply_markup=buttons)

        if kind == "import":
            if not message.document:
                return await message.reply_text(notice("Send the JSON file as a document.", "Invalid File", "fail"))
            os.makedirs(PRIVATE_DIR, exist_ok=True)
            path = await message.download(file_name=os.path.abspath(os.path.join(PRIVATE_DIR, "import.json")))
            OWNER_INPUT_STATE.pop(uid, None)
            applied, skipped = 0, 0
            try:
                with open(path, encoding="utf-8") as handle:
                    data = json.load(handle)
                for name, raw in data.items():
                    if name in ZxConfig.names() and not is_sensitive(name):
                        try:
                            apply_var(name, ZxConfig.coerce(name, raw))
                            applied += 1
                        except ValueError:
                            skipped += 1
                    else:
                        skipped += 1
                note = f"✓ Imported {applied} values, skipped {skipped}."
            except (OSError, ValueError, AttributeError):
                note = "✘ The file is not a valid settings export."
            finally:
                try:
                    os.remove(path)
                except OSError:
                    pass
            await drop()
            text, buttons = io_ui(note)
            await panel_msg.edit_text(text, reply_markup=buttons)
