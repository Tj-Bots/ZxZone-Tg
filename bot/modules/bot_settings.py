import json
import os
import sys
import time

from wzgram import filters

from bot.core.config_info import RESTART_ONLY, describe, is_sensitive, mask
from bot.core.config_manager import ZxConfig
from bot.core.db_manager import DbManager
from bot.core.zx_client import ZxClient
from bot.helper.buttons import btn, markup
from bot.helper.fmt import denied, esc, ok, title, tree
from bot.helper.utils import format_size
from bot.helper.restart import RESTART_FILE, save_tasks
from bot.helper.security import is_owner

OWNER_INPUT_STATE = {}
PRIVATE_DIR = "private_files"
PER_PAGE = 10
PAGE_ROW = 6

CATEGORIES = [
    ("vars", "Config Variables"),
    ("session", "User Session (4GB+)"),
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
    "cookies": ("Cookies.txt", "Netscape cookies for yt-dlp"),
    "token": ("Token.pickle", "Google Drive OAuth token"),
    "rclone": ("rclone.conf", "RClone remotes"),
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


def _rows(buttons, per_row=2):
    return [buttons[i:i + per_row] for i in range(0, len(buttons), per_row)]


def _bottom(back):
    return [btn("Back", back, "primary"), btn("Close", "bs|close", "danger")]


def _private(message):
    return str(getattr(getattr(message, "chat", None), "type", "")).lower().endswith("private")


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
    return f"<b>Config Variables</b> | <b>Page: {page}</b>", markup(rows)


def _var_text(name, private):
    value = getattr(ZxConfig, name, "")
    if value in ("", None):
        shown = "None"
    elif is_sensitive(name) and not private:
        shown = mask(value)
    else:
        shown = esc(str(value)[:300])
    text = (
        f"<b>Variable:</b> <code>{esc(name)}</code>\n\n"
        f"<b>Description:</b> {esc(describe(name))}\n\n"
        f'<b>Value:</b> <span class="tg-spoiler">{shown}</span>'
    )
    if name in RESTART_ONLY:
        text += "\n\n<i>Applies after /restart</i>"
    return text


def var_ui(name, origin, private=True, editing=False, error=None):
    back = f"bs|vars|{origin}" if str(origin).isdigit() else f"bs|cat|{origin}"
    text = _var_text(name, private)
    rows = []
    default = ZxConfig.default(name)
    if editing:
        if error:
            text += f"\n\n✘ <i>{esc(error)}</i>"
        text += "\n\n<i>Send a valid value for the above Var.</i> <b>Timeout:</b> 60 sec"
        rows.append([btn("Stop Edit", f"bs|stop|{name}|{origin}", "danger")])
    elif isinstance(default, bool):
        text += "\n\n<i>Choose a valid value for the above Var:</i>"
        on = bool(getattr(ZxConfig, name))
        rows.append([
            btn("✓ True", f"bs|set|{name}|1|{origin}", "success") if on else btn("True", f"bs|set|{name}|1|{origin}"),
            btn("False", f"bs|set|{name}|0|{origin}") if on else btn("✓ False", f"bs|set|{name}|0|{origin}", "success"),
        ])
        if ZxConfig.is_changed(name):
            rows.append([btn("Reset", f"bs|reset|{name}|{origin}", "danger")])
    else:
        row = [btn("Edit Value", f"bs|edit|{name}|{origin}", "success")]
        if ZxConfig.is_changed(name):
            row.append(btn("Reset", f"bs|reset|{name}|{origin}", "danger"))
        rows.append(row)
    rows.append(_bottom(back))
    return text, markup(rows)


def edit_ui(name, origin, private=True, error=None):
    return var_ui(name, origin, private, editing=True, error=error)


def _aria_lines():
    pairs = [p.split("=", 1) for p in str(ZxConfig.ARIA2_OPTIONS or "").split() if "=" in p]
    if not pairs:
        return "<blockquote><b>╰</b> <i>No extra options set.</i></blockquote>"
    rows = [(k, f"<code>{esc(v)}</code>") for k, v in pairs]
    return tree(rows, sep=":")


def group_ui(key, note=""):
    if key == "session":
        has = bool(ZxConfig.SESSION_STRING)
        if not has:
            status = "Not Configured (Standard 2GB Limit)"
        elif ZxClient.IS_PREMIUM_USER:
            status = "Active - Premium (4GB Uploads Enabled)"
        else:
            status = "Active - Non-Premium (2GB Uploads)"
        text = (
            "㊂ <b><u>User Session Settings :</u></b>\n\n"
            f"<blockquote><b>╭</b> <b>Status:</b> {status}\n"
            f"┠ <b>Max Split Size:</b> <code>{format_size(ZxClient.MAX_SPLIT_SIZE if ZxClient.IS_PREMIUM_USER else 2097152000)}</code>\n"
            f"┠ <b>User Transmission:</b> <code>{ZxConfig.USER_TRANSMISSION}</code>\n"
            f"<b>╰</b> <b>Session String:</b> <code>{mask(ZxConfig.SESSION_STRING) if has else 'Not Set'}</code></blockquote>\n\n"
            "<i>Supported session string formats: Pyrogram v2 / Pyrofork. A new session applies after /restart.</i>\n\n"
            "<i>Click <b>Set Session String</b> to save/update your user session for 4GB uploads:</i>"
        )
        rows = [[btn("Set Session String", "bs|edit|SESSION_STRING|session")]]
        if has:
            rows[0].append(btn("Reset Session", "bs|reset|SESSION_STRING|session", "danger"))
        rows.append([btn("User Transmission", "bs|var|USER_TRANSMISSION|session")])
    elif key == "aria":
        text = (
            "㊂ <b><u>Aria2c Settings :</u></b>\n\n"
            f"{_aria_lines()}\n\n"
            "<i>Extra aria2c options as key=value. Saved for aria2c downloads; the direct engine of this bot does not use aria2c yet.</i>"
        )
        rows = [[btn("Edit Options", "bs|edit|ARIA2_OPTIONS|aria", "success")]]
        if ZxConfig.ARIA2_OPTIONS:
            rows[0].append(btn("Reset", "bs|reset|ARIA2_OPTIONS|aria", "danger"))
    else:
        active = ZxConfig.VERIFY_TOKEN_ENABLED and ZxConfig.TOKEN_EXPIRY_HOURS > 0
        api = mask(ZxConfig.SHORTENER_API_KEY) if ZxConfig.SHORTENER_API_KEY else "Not Set"
        text = (
            "㊂ <b><u>Shortener Settings :</u></b>\n\n"
            f"<blockquote><b>╭</b> <b>Shortener Access :</b> <code>{'Enabled' if active else 'Disabled'}</code>\n"
            f"┠ <b>Token Validity :</b> <code>{f'{ZxConfig.TOKEN_EXPIRY_HOURS}h' if active else 'Disabled (None)'}</code>\n"
            f"┠ <b>Default Domain :</b> <code>{esc(ZxConfig.SHORTENER_DOMAIN) or 'Not Set'}</code>\n"
            f"<b>╰</b> <b>Default API Key :</b> <code>{api}</code></blockquote>\n\n"
            "<i>Saved for token verification; this build does not check tokens yet.</i>"
        )
        rows = [
            [btn("Set Domain", "bs|edit|SHORTENER_DOMAIN|short"), btn("Set API Key", "bs|edit|SHORTENER_API_KEY|short")],
            [btn("Token Validity", "bs|edit|TOKEN_EXPIRY_HOURS|short"),
             btn("Disable Shortener" if ZxConfig.VERIFY_TOKEN_ENABLED else "Enable Shortener",
                 f"bs|set|VERIFY_TOKEN_ENABLED|{0 if ZxConfig.VERIFY_TOKEN_ENABLED else 1}|short")],
        ]
    if note:
        text += f"\n\n{note}"
    rows.append(_bottom("bs|main"))
    return text, markup(rows)


def files_ui(note=""):
    names = list(PRIVATE_FILES.items())
    lines = []
    rows = []
    for i, (key, (label, description)) in enumerate(names):
        present = os.path.isfile(private_path(key))
        pre = "<b>╭</b>" if i == 0 else "<b>╰</b>" if i == len(names) - 1 else "┠"
        lines.append(f"{pre} {'✓' if present else '✘'} <code>{label}</code> - {description}")
        if present:
            rows.append([btn(f"Delete {label}", f"bs|pfrm|{key}")])
    text = (
        "㊂ <b><u>Private Files :</u></b>\n\n<blockquote>" + "\n".join(lines) + "</blockquote>\n\n"
        "<i>➲ To add or replace a file, send it as a document while this menu is open.\n"
        "➲ To delete one, press its Delete button.</i>"
    )
    if note:
        text += f"\n\n{note}"
    rows.append(_bottom("bs|main"))
    return text, markup(rows)


def io_ui(note=""):
    text = (
        "㊂ <b><u>Import/Export Settings :</u></b>\n\n"
        "<blockquote><b>╭</b> <b>Export :</b> <i>a file with every changed variable, sent here (PM only).</i>\n"
        "┠ <b>Import :</b> <i>send that file and the variables are set and saved.</i>\n"
        "<b>╰</b> <b>Never included :</b> <i>API_ID, API_HASH, BOT_TOKEN, MONGO_URI, SESSION_STRING and other secrets</i></blockquote>"
    )
    if note:
        text += f"\n\n{note}"
    buttons = [[btn("Export", "bs|export"), btn("Import", "bs|import")], _bottom("bs|main")]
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

    @bot.on_message(filters.command([f"bsetting{suffix}", f"bs{suffix}"]))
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
            text = ok(f"Access Granted: <code>{target_id}</code>")
        else:
            if target_id in auth_list:
                auth_list.remove(target_id)
                DbManager.update_bot_config("auth_chats", auth_list)
            text = ok(f"Access Removed: <code>{target_id}</code>")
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
            return await message.reply_text("Reply to a user or send a user ID.")

        DbManager.update_user_data(target_id, {"is_admin": is_add})
        await message.reply_text(ok(f"{'Admin Promoted' if is_add else 'Admin Removed'}: <code>{target_id}</code>"))

    @bot.on_message(filters.command([f"log{suffix}"]))
    async def log_cmd(_, message):
        if not message.from_user or not is_owner(message.from_user.id):
            return
        if os.path.exists("zxzone.log"):
            await message.reply_document("zxzone.log", caption="⌬ <b><i>System Log</i></b>")
        else:
            await message.reply_text("No log file found.")

    @bot.on_message(filters.command([f"restart{suffix}"]))
    async def restart_cmd(_, message):
        if not message.from_user or not is_owner(message.from_user.id):
            return await message.reply_text(denied("Owner only command."))
        sent = await message.reply_text("<i>Restarting the bot. Running tasks will stop.</i>")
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

        if action in ("main", "cat", "vars", "var", "stop", "set", "reset"):
            OWNER_INPUT_STATE.pop(uid, None)

        if action == "main":
            text, buttons = main_ui()
        elif action == "cat":
            key = parts[2]
            if key == "vars":
                text, buttons = vars_ui(1)
            elif key == "files":
                OWNER_INPUT_STATE[uid] = {"kind": "pfile", "msg": msg, "expires": time.time() + 300}
                text, buttons = files_ui()
            elif key == "io":
                text, buttons = io_ui()
            else:
                text, buttons = group_ui(key)
        elif action == "vars":
            text, buttons = vars_ui(int(parts[2]))
        elif action == "stop" and parts[3] in GROUPS:
            text, buttons = group_ui(parts[3], "✘ <i>Edit cancelled.</i>")
        elif action in ("var", "stop"):
            text, buttons = var_ui(parts[2], parts[3], _private(msg))
        elif action == "set":
            name, value, origin = parts[2], parts[3] == "1", parts[4]
            apply_var(name, value)
            if origin in GROUPS and name == "VERIFY_TOKEN_ENABLED":
                text, buttons = group_ui(origin)
            else:
                text, buttons = var_ui(name, origin, _private(msg))
        elif action == "reset":
            reset_var(parts[2])
            if parts[3] in GROUPS:
                text, buttons = group_ui(parts[3], f"✓ <i>{parts[2]} reset.</i>")
            else:
                text, buttons = var_ui(parts[2], parts[3], _private(msg))
        elif action == "edit":
            name, origin = parts[2], parts[3]
            OWNER_INPUT_STATE[uid] = {"kind": "var", "name": name, "origin": origin, "msg": msg, "expires": time.time() + 60}
            text, buttons = edit_ui(name, origin, _private(msg))
        elif action == "pfrm":
            key = parts[2]
            try:
                os.remove(private_path(key))
            except OSError:
                pass
            OWNER_INPUT_STATE[uid] = {"kind": "pfile", "msg": msg, "expires": time.time() + 300}
            text, buttons = files_ui(f"✓ <i>{PRIVATE_FILES[key][0]} deleted.</i>")
        elif action == "export":
            if not _private(msg):
                text, buttons = io_ui("✘ <i>Export works only in the bot PM: open /bsetting there.</i>")
            else:
                data = {n: getattr(ZxConfig, n) for n in ZxConfig.names()
                        if not is_sensitive(n) and ZxConfig.is_changed(n)}
                os.makedirs(PRIVATE_DIR, exist_ok=True)
                path = os.path.join(PRIVATE_DIR, "zxzone_settings.json")
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(data, handle, indent=2, ensure_ascii=False)
                await msg.reply_document(path, caption="⌬ <b><i>Settings Export</i></b>")
                os.remove(path)
                text, buttons = io_ui("✓ <i>Exported: the file is below.</i>")
        elif action == "import":
            OWNER_INPUT_STATE[uid] = {"kind": "import", "msg": msg, "expires": time.time() + 60}
            text = io_ui()[0] + "\n\n<i>Send the file</i> <code>zxzone_settings.json</code> <i>(from Export).</i> <b>Timeout:</b> 60 sec"
            buttons = markup([[btn("Stop Edit", "bs|cat|io", "danger")], _bottom("bs|main")])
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
        if time.time() > state.get("expires", time.time() + 60):
            OWNER_INPUT_STATE.pop(uid, None)
            return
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
                text, buttons = edit_ui(name, origin, _private(panel_msg), str(error))
                return await panel_msg.edit_text(text, reply_markup=buttons)
            OWNER_INPUT_STATE.pop(uid, None)
            apply_var(name, value)
            await drop()
            if origin in GROUPS:
                text, buttons = group_ui(origin, f"✓ <i>{name} saved.</i>")
            else:
                text, buttons = var_ui(name, origin, _private(panel_msg))
            return await panel_msg.edit_text(text, reply_markup=buttons)

        if kind == "pfile":
            if not message.document:
                return
            sent_name = (message.document.file_name or "").lower()
            key = next((k for k, (label, _) in PRIVATE_FILES.items() if label.lower() == sent_name), None)
            await drop()
            if key is None:
                known = ", ".join(label for label, _ in PRIVATE_FILES.values())
                text, buttons = files_ui(f"✘ <i>Unknown file. Send one of: {known}</i>")
                return await panel_msg.edit_text(text, reply_markup=buttons)
            os.makedirs(PRIVATE_DIR, exist_ok=True)
            await message.download(file_name=os.path.abspath(private_path(key)))
            state["expires"] = time.time() + 300
            text, buttons = files_ui(f"✓ <i>{PRIVATE_FILES[key][0]} saved.</i>")
            return await panel_msg.edit_text(text, reply_markup=buttons)

        if kind == "import":
            if not message.document:
                return await message.reply_text("Send the JSON file as a document.")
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
                note = f"✓ <i>Imported {applied} values, skipped {skipped}.</i>"
            except (OSError, ValueError, AttributeError):
                note = "✘ <i>The file is not a valid settings export.</i>"
            finally:
                try:
                    os.remove(path)
                except OSError:
                    pass
            await drop()
            text, buttons = io_ui(note)
            await panel_msg.edit_text(text, reply_markup=buttons)
