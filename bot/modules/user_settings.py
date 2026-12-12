import os
import time

from wzgram import filters

from bot.core.config_manager import ZxConfig
from bot.core.db_manager import DbManager
from bot.core.zx_client import ZxClient
from bot.helper.buttons import btn, markup
from bot.helper.fmt import block, denied, esc, kv, title
from bot.helper.security import is_authorized

USER_INPUT_STATE = {}
THUMB_DIR = "thumbnails"
USER_FILES_DIR = "user_files"
os.makedirs(THUMB_DIR, exist_ok=True)
os.makedirs(USER_FILES_DIR, exist_ok=True)

# key -> (label, kind, default getter, description)
#   kind: str, bool, mb (stored in bytes), thumb, file
CATEGORIES = [
    ("leech", "Leech Settings"),
    ("mirror", "Mirror Settings"),
    ("files", "Files"),
]

ITEMS = {
    "leech": [
        ("file_prefix", "Leech Prefix", "str", lambda: ZxConfig.FILE_PREFIX, "Text added before the name of every file you leech."),
        ("file_suffix", "Leech Suffix", "str", lambda: ZxConfig.FILE_SUFFIX, "Text added after the name of every file you leech."),
        ("upload_as_media", "Upload As Media", "bool", lambda: ZxConfig.UPLOAD_AS_MEDIA, "Send videos and audio as media instead of documents."),
        ("equal_splits", "Equal Splits", "bool", lambda: ZxConfig.EQUAL_PARTS, "Split large files into parts of equal size."),
        ("split_size", "Split Size", "mb", lambda: ZxConfig.DEFAULT_SPLIT_SIZE, "Largest size of one uploaded part, in MB. Minimum 10."),
        ("leech_dest", "Leech Destination", "str", lambda: "Current Chat", "Chat ID that receives your files. Used when private delivery is off."),
        ("thumb", "Thumbnail", "thumb", lambda: "", "Cover image used for your uploaded files."),
    ],
    "mirror": [
        ("mirror_prefix", "Mirror Prefix", "str", lambda: "", "Text added before the name of every mirrored file."),
        ("mirror_suffix", "Mirror Suffix", "str", lambda: "", "Text added after the name of every mirrored file."),
        ("gofile_token", "Gofile Token", "secret", lambda: "", "Your Gofile account token."),
        ("gdrive_id", "GDrive ID", "str", lambda: "", "Your Google Drive folder ID for mirrored files."),
    ],
    "files": [
        ("cookies", "Cookies.txt", "file", lambda: "", "Cookies used by yt-dlp for sites that need a login."),
        ("token", "Token.pickle", "file", lambda: "", "Google Drive token file for your own Drive uploads."),
    ],
}


def _user_file(uid, kind):
    folder = os.path.join(USER_FILES_DIR, str(uid))
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "Cookies.txt" if kind == "cookies" else "Token.pickle")


def _item(cat, key):
    for item in ITEMS[cat]:
        if item[0] == key:
            return item
    raise KeyError(key)


def _has_thumb(uid, data):
    return os.path.exists(os.path.join(THUMB_DIR, f"{uid}.jpg")) or bool(data.get("thumb_file_id"))


def _is_set(uid, data, key, kind):
    if kind == "file":
        return os.path.isfile(_user_file(uid, key))
    if kind == "thumb":
        return _has_thumb(uid, data)
    return key in data and data[key] not in (None, "")


def _show(uid, data, item, which="value"):
    key, _, kind, default, _ = item
    if kind == "file":
        return "Uploaded" if os.path.isfile(_user_file(uid, key)) else "Not Set"
    if kind == "thumb":
        return "Set" if _has_thumb(uid, data) else "Not Set"
    value = default() if which == "default" else data.get(key, default())
    if kind == "secret":
        return "Set" if value else "Not Set"
    if kind == "bool":
        return "True" if value else "False"
    if kind == "mb":
        return f"{int(value) // (1024 * 1024)} MB" if value else "Not Set"
    return esc(str(value)) if value not in ("", None) else "Not Set"


# ---- screens ------------------------------------------------------------

def _user_tag(user):
    name = esc(getattr(user, "first_name", None) or str(user.id))
    return f'<a href="tg://user?id={user.id}">{name}</a>'


def _any_changed(uid, data):
    for cat, items in ITEMS.items():
        for key, _, kind, *_rest in items:
            if _is_set(uid, data, key, kind):
                return True
    return False


def main_ui(user):
    uid = user.id
    data = DbManager.get_user_data(uid)
    username = f"@{user.username}" if getattr(user, "username", None) else "N/A"
    dc = getattr(user, "dc_id", None) or "N/A"
    lang = getattr(user, "language_code", None) or "N/A"
    text = block("User Settings", [
        ("Name", f"{_user_tag(user)} ( <code>{uid}</code> )"),
        ("Username", esc(username)),
        ("Telegram DC", esc(dc)),
        ("Language", esc(lang)),
    ])
    rows = [[btn(label, f"us|cat|{key}|{uid}")] for key, label in CATEGORIES]
    if _any_changed(uid, data):
        rows.append([btn("Reset Setting", f"us|resetall|{uid}", "danger")])
    rows.append([btn("Close", f"us|close|{uid}", "danger")])
    return text, markup(rows)


def _display(uid, data, item):
    key, _, kind, default, _ = item
    value = _show(uid, data, item)
    if kind in ("bool",):
        return f"<i>{value}</i>"
    return f"<i>{value}</i>" if value in ("Not Set", "Set", "Uploaded") else f"<code>{value}</code>"


def category_ui(cat, user):
    uid = user.id
    label = dict(CATEGORIES)[cat]
    data = DbManager.get_user_data(uid)
    items = ITEMS[cat]
    lines = [(item[1], _display(uid, data, item)) for item in items]
    buttons = []
    for item in items:
        key, name, kind, *_ = item
        if kind == "bool":
            on = bool(data.get(key, item[3]()))
            buttons.append(btn(f"✓ {name}" if on else name, f"us|tog|{cat}|{key}|{uid}", "success" if on else None))
        else:
            is_set = _is_set(uid, data, key, kind)
            buttons.append(btn(f"✓ {name}" if is_set else name, f"us|item|{cat}|{key}|{uid}", "success" if is_set else None))
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([btn("Back", f"us|main|{uid}", "primary"), btn("Close", f"us|close|{uid}", "danger")])
    return block(f"{label} for {_user_tag(user)}", lines), markup(rows)


def item_ui(cat, key, uid):
    item = _item(cat, key)
    _, label, kind, _, description = item
    data = DbManager.get_user_data(uid)
    text = (
        f"{title(esc(label) + ' Settings')}"
        f"{kv(esc(label), _display(uid, data, item))}\n\n"
        f"{kv('Description', f'<i>{esc(description)}</i>')}"
    )
    is_set = _is_set(uid, data, key, kind)
    verb = "Change" if is_set else "Set"
    row = [btn(f"{verb} {label}", f"us|edit|{cat}|{key}|{uid}", "success")]
    if is_set:
        row.append(btn("Delete", f"us|reset|{cat}|{key}|{uid}", "danger"))
    rows = [row, [btn("Back", f"us|cat|{cat}|{uid}", "primary"), btn("Close", f"us|close|{uid}", "danger")]]
    return text, markup(rows)


def edit_ui(cat, key, uid, error=None):
    _, label, kind, _, _ = _item(cat, key)
    prompts = {
        "thumb": "Send a photo now.",
        "file": "Send the file as a document now.",
        "mb": "Send the size in MB now (minimum 10).",
    }
    prompt = prompts.get(kind, "Send the new value now, or <code>none</code> to clear it.")
    text = f"{title(esc(label) + ' Settings')}{prompt}\n\n<b>Timeout:</b> 60 sec"
    if error:
        text += f"\n\n✘ <i>{esc(error)}</i>"
    return text, markup([[btn("Stop Edit", f"us|item|{cat}|{key}|{uid}", "danger")]])


def reset_item(uid, key, kind):
    if kind == "file":
        path = _user_file(uid, key)
        if os.path.exists(path):
            os.remove(path)
    elif kind == "thumb":
        path = os.path.join(THUMB_DIR, f"{uid}.jpg")
        if os.path.exists(path):
            os.remove(path)
        DbManager.unset_user_data(uid, "thumb_file_id")
    else:
        DbManager.unset_user_data(uid, key)


def load_usetting_handlers():
    bot = ZxClient.bot
    suffix = ZxConfig.CMD_SUFFIX

    @bot.on_message(filters.command([f"usetting{suffix}", "us"]))
    async def usetting_cmd(_, message):
        if not message.from_user or not is_authorized(message):
            return await message.reply_text(denied())
        USER_INPUT_STATE.pop(message.from_user.id, None)
        text, buttons = main_ui(message.from_user)
        await message.reply_text(text, reply_markup=buttons, reply_to_message_id=message.id)

    @bot.on_message(filters.command([f"t{suffix}"]))
    async def thumb_cmd(_, message):
        if not message.from_user or not is_authorized(message):
            return await message.reply_text(denied())
        photo = message.reply_to_message.photo if message.reply_to_message else None
        if not photo:
            return await message.reply_text(f"Reply to a photo with <code>/t{suffix}</code> to set it as your thumbnail.")
        uid = message.from_user.id
        await message.reply_to_message.download(file_name=os.path.abspath(os.path.join(THUMB_DIR, f"{uid}.jpg")))
        DbManager.update_user_data(uid, {"thumb_file_id": photo.file_id})
        await message.reply_text("✓ <b>Custom thumbnail saved!</b> <i>It will be attached to all your future leeched files.</i>")

    @bot.on_callback_query(filters.regex(r"^us\|"))
    async def usetting_callbacks(_, query):
        parts = query.data.split("|")
        uid = int(parts[-1])
        if query.from_user.id != uid:
            return await query.answer("This settings menu belongs to another user.", show_alert=True)
        action = parts[1]
        msg = query.message

        if action == "close":
            USER_INPUT_STATE.pop(uid, None)
            reply = msg.reply_to_message
            await msg.delete()
            if reply:
                try:
                    await reply.delete()
                except Exception:
                    pass
            return

        USER_INPUT_STATE.pop(uid, None)
        if action == "main":
            text, buttons = main_ui(query.from_user)
        elif action == "cat":
            text, buttons = category_ui(parts[2], query.from_user)
        elif action == "tog":
            cat, key = parts[2], parts[3]
            item = _item(cat, key)
            current = bool(DbManager.get_user_data(uid).get(key, item[3]()))
            DbManager.update_user_data(uid, {key: not current})
            text, buttons = category_ui(cat, query.from_user)
        elif action == "resetall":
            for items in ITEMS.values():
                for item in items:
                    reset_item(uid, item[0], item[2])
            text, buttons = main_ui(query.from_user)
        elif action == "item":
            text, buttons = item_ui(parts[2], parts[3], uid)
        elif action == "reset":
            cat, key = parts[2], parts[3]
            reset_item(uid, key, _item(cat, key)[2])
            text, buttons = item_ui(cat, key, uid)
        elif action == "edit":
            cat, key = parts[2], parts[3]
            USER_INPUT_STATE[uid] = {"cat": cat, "key": key, "kind": _item(cat, key)[2], "msg": msg, "expires": time.time() + 60}
            text, buttons = edit_ui(cat, key, uid)
        else:
            return await query.answer()
        try:
            await msg.edit_text(text, reply_markup=buttons)
        except Exception:
            pass
        await query.answer()

    @bot.on_message(filters.private | filters.group, group=5)
    async def capture_user_input(_, message):
        if not message.from_user:
            return
        uid = message.from_user.id
        state = USER_INPUT_STATE.get(uid)
        if not state:
            return
        if message.text and message.text.startswith("/"):
            return
        if time.time() > state.get("expires", time.time() + 60):
            USER_INPUT_STATE.pop(uid, None)
            return
        cat, key, kind, panel = state["cat"], state["key"], state["kind"], state["msg"]

        async def finish():
            USER_INPUT_STATE.pop(uid, None)
            try:
                await message.delete()
            except Exception:
                pass
            text, buttons = item_ui(cat, key, uid)
            await panel.edit_text(text, reply_markup=buttons)

        async def retry(error):
            try:
                await message.delete()
            except Exception:
                pass
            text, buttons = edit_ui(cat, key, uid, error)
            await panel.edit_text(text, reply_markup=buttons)

        if kind == "file":
            if not message.document:
                return await retry("Send the file as a document.")
            await message.download(file_name=os.path.abspath(_user_file(uid, key)))
            return await finish()
        if kind == "thumb":
            if not message.photo:
                return await retry("Send a valid photo.")
            await message.download(file_name=os.path.abspath(os.path.join(THUMB_DIR, f"{uid}.jpg")))
            DbManager.update_user_data(uid, {"thumb_file_id": message.photo.file_id})
            return await finish()

        value = (message.text or "").strip()
        if not value:
            return await retry("Send text.")
        if value.lower() == "none":
            DbManager.unset_user_data(uid, key)
            return await finish()
        if kind == "mb":
            try:
                mb = int(value)
                if mb < 10:
                    raise ValueError
            except ValueError:
                return await retry("Send a whole number, minimum 10.")
            value = mb * 1024 * 1024
        DbManager.update_user_data(uid, {key: value})
        await finish()
