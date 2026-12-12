import os

from wzgram import filters

from bot.core.config_manager import ZxConfig
from bot.core.db_manager import DbManager
from bot.core.zx_client import ZxClient
from bot.helper.buttons import btn, markup
from bot.helper.fmt import denied, esc, notice, ok, title, tree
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

def main_ui(uid):
    text = "㊂ <b><u>User Settings :</u></b>\n\n<i>Select a category below to view or edit your settings:</i>"
    rows = [[btn(label, f"us|cat|{key}|{uid}")] for key, label in CATEGORIES]
    rows.append([btn("Close", f"us|close|{uid}", "danger")])
    return text, markup(rows)


def category_ui(cat, uid):
    label = dict(CATEGORIES)[cat]
    data = DbManager.get_user_data(uid)
    items = ITEMS[cat]
    rows = []
    buttons = [btn(item[1], f"us|item|{cat}|{item[0]}|{uid}") for item in items]
    rows += [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([btn("Back", f"us|main|{uid}", "primary"), btn("Close", f"us|close|{uid}", "danger")])
    lines = [(item[1], f"<code>{_show(uid, data, item)}</code>") for item in items]
    return f"{title(label)}\n{tree(lines)}", markup(rows)


def item_ui(cat, key, uid):
    item = _item(cat, key)
    _, label, kind, _, description = item
    data = DbManager.get_user_data(uid)
    text = f"{title(esc(label))}\n" + tree([
        ("Value", f"<code>{_show(uid, data, item)}</code>"),
        ("Default", f"<code>{_show(uid, data, item, 'default') if kind not in ('file', 'thumb') else 'Not Set'}</code>"),
        esc(description),
    ])
    rows = []
    if kind == "bool":
        rows.append([btn("True", f"us|set|{cat}|{key}|1|{uid}", "success"),
                     btn("False", f"us|set|{cat}|{key}|0|{uid}", "success")])
    elif kind in ("file", "thumb"):
        rows.append([btn("Upload" if kind == "file" else "Set Thumbnail", f"us|edit|{cat}|{key}|{uid}", "success")])
    else:
        rows.append([btn("Edit Value", f"us|edit|{cat}|{key}|{uid}", "success")])
    if _is_set(uid, data, key, kind):
        rows.append([btn("Reset", f"us|reset|{cat}|{key}|{uid}", "danger")])
    rows.append([btn("Back", f"us|cat|{cat}|{uid}", "primary"), btn("Close", f"us|close|{uid}", "danger")])
    return text, markup(rows)


def edit_ui(cat, key, uid, error=None):
    _, label, kind, _, _ = _item(cat, key)
    prompts = {
        "thumb": "Send a photo now.",
        "file": "Send the file as a document now.",
        "mb": "Send the size in MB now (minimum 10).",
    }
    rows = [prompts.get(kind, "Send the new value now."), "Send <code>none</code> to clear it."] \
        if kind not in ("thumb", "file") else [prompts[kind]]
    if error:
        rows.insert(0, f"✘ {esc(error)}")
    return f"{title(esc(label))}\n{tree(rows)}", markup([[btn("Stop Edit", f"us|item|{cat}|{key}|{uid}", "danger")]])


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
            return await message.reply_text(denied("You are not authorized to use the bot."))
        USER_INPUT_STATE.pop(message.from_user.id, None)
        text, buttons = main_ui(message.from_user.id)
        await message.reply_text(text, reply_markup=buttons, reply_to_message_id=message.id)

    @bot.on_message(filters.command([f"t{suffix}"]))
    async def thumb_cmd(_, message):
        if not message.from_user or not is_authorized(message):
            return await message.reply_text(denied("You are not authorized to use the bot."))
        photo = message.reply_to_message.photo if message.reply_to_message else None
        if not photo:
            return await message.reply_text(notice(f"Reply to a photo with /t{suffix} to set it as your thumbnail."))
        uid = message.from_user.id
        await message.reply_to_message.download(file_name=os.path.abspath(os.path.join(THUMB_DIR, f"{uid}.jpg")))
        DbManager.update_user_data(uid, {"thumb_file_id": photo.file_id})
        await message.reply_text(ok("Thumbnail Saved", ["Your thumbnail is set."]))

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
            text, buttons = main_ui(uid)
        elif action == "cat":
            text, buttons = category_ui(parts[2], uid)
        elif action == "item":
            text, buttons = item_ui(parts[2], parts[3], uid)
        elif action == "set":
            cat, key, value = parts[2], parts[3], parts[4] == "1"
            DbManager.update_user_data(uid, {key: value})
            text, buttons = item_ui(cat, key, uid)
        elif action == "reset":
            cat, key = parts[2], parts[3]
            reset_item(uid, key, _item(cat, key)[2])
            text, buttons = item_ui(cat, key, uid)
        elif action == "edit":
            cat, key = parts[2], parts[3]
            USER_INPUT_STATE[uid] = {"cat": cat, "key": key, "kind": _item(cat, key)[2], "msg": msg}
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
