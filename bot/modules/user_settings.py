"""/usetting: the user settings panel, laid out like the Go bot (azml-go).

Main -> Universal Settings / Leech Settings -> a page per setting with Set / Change, Delete,
Back and Close. Every value here is read by the leech engines (see bot/helper/leech_opts.py).
"""
import os
import time

from wzgram import filters

from bot.core.config_manager import ZxConfig
from bot.core.db_manager import DbManager
from bot.core.zx_client import ZxClient
from bot.helper.buttons import btn, markup
from bot.helper.fmt import denied, esc
from bot.helper.leech_flags import parse_size
from bot.helper.split_limits import max_split, normalize, split_size
from bot.helper.security import is_authorized
from bot.helper.utils import format_size

USER_INPUT_STATE = {}
THUMB_DIR = "thumbnails"
USER_FILES_DIR = "user_files"
os.makedirs(THUMB_DIR, exist_ok=True)
os.makedirs(USER_FILES_DIR, exist_ok=True)

# Value pages: key -> (title, label, description, ask, stored key)
PAGES = {
    "lcaption": ("Caption", "Leech Filename Caption",
                 "Leech Caption is the Custom Caption on the Leech Files Uploaded by the bot",
                 "Send Leech Caption. You can add HTML tags and <code>{filename}</code> <code>{size}</code>."),
    "lprefix": ("Prefix", "Leech Filename Prefix",
                "Leech Filename Prefix is the Front Part attached with the Filename of the Leech Files.",
                "Send Leech Filename Prefix, e.g. <code>[MyChannel]</code>"),
    "lsuffix": ("Suffix", "Leech Filename Suffix",
                "Leech Filename Suffix is the End Part attached with the Filename of the Leech Files",
                "Send Leech Filename Suffix, e.g. <code>@MyChannel</code>"),
    "lremname": ("Remname", "Leech Filename Remname",
                 "Leech Filename Remname is combination of Regex(s) used for removing or manipulating Filename of the Leech Files",
                 "Send Leech Filename Remname as <code>pattern:replacement</code>, several separated by <code>|</code>, e.g. <code>\\[TG\\]:</code>"),
    "ldump": ("User Dump", "Leech Filename User Dump",
              "Leech Files User Dump for Personal Use as a Storage.",
              "Send Leech Dump Channel ID, e.g. <code>-1001234567890</code>\n<b>NOTE:</b> Make the bot admin in the channel."),
    "lexcluded": ("Excluded Extensions", "Excluded Extensions",
                  "Files with these extensions are not uploaded (torrents with many files).",
                  "Send the extensions separated by space, e.g. <code>.txt .nfo .jpg</code>"),
    "split_size": ("Leech Splits", "Leech Split Size",
                   "Leech Splits Size is the size to split the Leeched File before uploading",
                   "Send Leech split size in any comfortable size, like <code>2GB</code>, <code>500MB</code> or <code>1.46GB</code>."),
    "thumb": ("Thumbnail", "Custom Thumbnail",
              "Custom Thumbnail to appear on the Leeched files uploaded by the bot",
              "Send a photo to save it as custom thumbnail."),
    "ytopt": ("YT-DLP Options", "Options",
              "Extra yt-dlp options added to every /ytdlleech task, as <code>key:value|key:value</code>.",
              "Send YT-DLP Options, e.g. <code>format:bv*+mergeall[vcodec=none]|nocheckcertificate:True</code>"),
    "ycookies": ("YT-DLP Cookies", "Cookies",
                 "Your own cookies.txt for /ytdlleech (sign-in, age limits, private videos). Without it the bot's cookies.txt is used.",
                 "Send your <code>cookies.txt</code> file as a document."),
}
STORED = {"lcaption": "lcaption", "lprefix": "file_prefix", "lsuffix": "file_suffix", "lremname": "lremname",
          "ldump": "leech_dest", "lexcluded": "lexcluded", "split_size": "split_size", "ytopt": "ytopt"}
UNIVERSAL_PAGES = {"ytopt", "ycookies"}


def _cookies(uid):
    folder = os.path.join(USER_FILES_DIR, str(uid))
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "Cookies.txt")


def _user_file(uid, kind):
    """Kept for older imports: the user's Cookies.txt or Token.pickle."""
    folder = os.path.join(USER_FILES_DIR, str(uid))
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "Cookies.txt" if kind == "cookies" else "Token.pickle")


def _thumb(uid):
    return os.path.join(THUMB_DIR, f"{uid}.jpg")


def _max_split():
    return max_split()


def _name_tag(user):
    name = esc(getattr(user, "first_name", None) or str(user.id))
    return f'<a href="tg://user?id={user.id}">{name}</a>'


def is_set(uid, data, key):
    if key == "thumb":
        return os.path.exists(_thumb(uid))
    if key == "ycookies":
        return os.path.isfile(_cookies(uid))
    value = data.get(STORED.get(key, key))
    return value not in (None, "", 0)


def _shown(uid, data, key):
    if key == "thumb":
        return "Exists" if is_set(uid, data, key) else "Not Exists"
    if key == "ycookies":
        if not is_set(uid, data, key):
            return "Not Exists"
        with open(_cookies(uid), errors="ignore") as handle:
            return f"Exists ({sum(1 for _ in handle)} lines)"
    if key == "split_size":
        size = data.get("split_size")
        return format_size(split_size(data)) if size else f"{format_size(split_size({}))} (Default)"
    value = data.get(STORED[key])
    if value in (None, ""):
        if key in ("lprefix", "lsuffix"):
            default = ZxConfig.FILE_PREFIX if key == "lprefix" else ZxConfig.FILE_SUFFIX
            return f"<code>{esc(default)}</code> (Default)" if default else "Not Exists"
        return "Not Exists"
    return f"<code>{esc(value)}</code>"


def _on_off(value):
    return "Enabled" if value else "Disabled"


def _toggle(label, on, data):
    return btn(f"✓ {label}", data, "success") if on else btn(label, data)


def _nav(uid, back):
    return [btn("Back", f"us|{back}|{uid}", "primary"), btn("Close", f"us|close|{uid}", "danger")]


# ---- menus --------------------------------------------------------------

def _any_set(uid, data):
    keys = ("upload_as_media", "equal_splits", "mediainfo", "thumb_file_id") + tuple(STORED.values())
    return any(k in data for k in keys) or os.path.exists(_thumb(uid)) or os.path.isfile(_cookies(uid))


def main_ui(user):
    uid = user.id
    data = DbManager.get_user_data(uid)
    username = f"@{user.username}" if getattr(user, "username", None) else "N/A"
    text = (
        "㊂ <b><u>User Settings :</u></b>\n\n"
        f"<blockquote><b>╭</b> <b>Name :</b> {_name_tag(user)} ( <code>{uid}</code> )\n"
        f"┠ <b>Username :</b> {esc(username)}\n"
        f"┠ <b>Telegram DC :</b> {esc(getattr(user, 'dc_id', None) or 'N/A')}\n"
        f"<b>╰</b> <b>Language :</b> {esc(getattr(user, 'language_code', None) or 'N/A')}</blockquote>"
    )
    rows = [[btn("Universal Settings", f"us|universal|{uid}")], [btn("Leech Settings", f"us|leech|{uid}")]]
    if _any_set(uid, data):
        rows.append([btn("Reset Setting", f"us|reset_all|{uid}", "danger")])
    rows.append([btn("Close", f"us|close|{uid}", "danger")])
    return text, markup(rows)


def universal_ui(user):
    uid = user.id
    data = DbManager.get_user_data(uid)
    mediainfo = data.get("mediainfo", ZxConfig.SHOW_MEDIAINFO)
    text = (
        f"㊂ <b><u>Universal Settings : {_name_tag(user)}</u></b>\n\n"
        f"<blockquote><b>╭</b> <b>YT-DLP Options :</b> <i>{'Exists' if is_set(uid, data, 'ytopt') else 'Not Exists'}</i>\n"
        f"┠ <b>YT-DLP Cookies :</b> <i>{'Exists' if is_set(uid, data, 'ycookies') else 'Not Exists'}</i>\n"
        f"<b>╰</b> <b>MediaInfo Mode :</b> <i>{_on_off(mediainfo)}</i></blockquote>"
    )
    rows = [
        [_toggle("YT-DLP Options", is_set(uid, data, "ytopt"), f"us|page|ytopt|{uid}"),
         _toggle("YT-DLP Cookies", is_set(uid, data, "ycookies"), f"us|page|ycookies|{uid}")],
        [_toggle("MediaInfo", mediainfo, f"us|mediainfo|{uid}")],
        _nav(uid, "main"),
    ]
    return text, markup(rows)


def leech_ui(user):
    uid = user.id
    data = DbManager.get_user_data(uid)
    as_media = data.get("upload_as_media", ZxConfig.UPLOAD_AS_MEDIA)
    equal = data.get("equal_splits", ZxConfig.EQUAL_PARTS)
    lines = [
        ("Leech Type", f"<i>{'MEDIA' if as_media else 'DOCUMENT'}</i>"),
        ("Custom Thumbnail", f"<i>{_shown(uid, data, 'thumb')}</i>"),
        ("Leech Split Size", f"<code>{_shown(uid, data, 'split_size')}</code>"),
        ("Equal Splits", f"<i>{_on_off(equal)}</i>"),
        ("Leech Caption", _shown(uid, data, "lcaption")),
        ("Leech Prefix", _shown(uid, data, "lprefix")),
        ("Leech Suffix", _shown(uid, data, "lsuffix")),
        ("Leech Dumps", _shown(uid, data, "ldump")),
        ("Regex Remname", _shown(uid, data, "lremname")),
        ("Excluded Ext", _shown(uid, data, "lexcluded")),
    ]
    body = []
    for i, (label, value) in enumerate(lines):
        mark = "<b>╭</b>" if i == 0 else "<b>╰</b>" if i == len(lines) - 1 else "┠"
        body.append(f"{mark} <b>{label} :</b> {value}")
    text = f"㊂ <b><u>Leech Settings for {_name_tag(user)}</u></b>\n\n<blockquote>" + "\n".join(body) + "</blockquote>"
    rows = [
        [btn("Send As Document" if as_media else "Send As Media", f"us|doc|{uid}"),
         _toggle("Thumbnail", is_set(uid, data, "thumb"), f"us|page|thumb|{uid}")],
        [_toggle("Leech Splits", is_set(uid, data, "split_size"), f"us|page|split_size|{uid}"),
         _toggle("Caption", is_set(uid, data, "lcaption"), f"us|page|lcaption|{uid}")],
        [_toggle("Prefix", is_set(uid, data, "lprefix"), f"us|page|lprefix|{uid}"),
         _toggle("Suffix", is_set(uid, data, "lsuffix"), f"us|page|lsuffix|{uid}")],
        [_toggle("Regex Remname", is_set(uid, data, "lremname"), f"us|page|lremname|{uid}"),
         _toggle("Dump", is_set(uid, data, "ldump"), f"us|page|ldump|{uid}")],
        [_toggle("Excluded Ext", is_set(uid, data, "lexcluded"), f"us|page|lexcluded|{uid}")],
        _nav(uid, "main"),
    ]
    return text, markup(rows)


def page_ui(key, uid, banner="", editing=False, error=""):
    data = DbManager.get_user_data(uid)
    title, label, description, ask = PAGES[key]
    value = _shown(uid, data, key)
    if key in ("thumb",):
        value = f"<i>{value}</i>"
    if key in ("ytopt", "ycookies"):
        text = (
            f"㊂ <b><u>{title} :</u></b>\n\n"
            f"<blockquote><b>╭</b> <b>{label} :</b> {value if key == 'ytopt' else f'<i>{value}</i>'}\n"
            f"<b>╰</b> <b>Description :</b> <i>{description}</i></blockquote>"
        )
    else:
        text = (
            f"㊂ <b><u>{title} Settings :</u></b>\n\n"
            f"➲ <b>{label} :</b> {value}\n\n"
            f"➲ <b>Description :</b> <i>{description}</i>"
        )
    if banner:
        text = f"{banner}\n\n{text}"
    back = "universal" if key in UNIVERSAL_PAGES else "leech"
    present = is_set(uid, data, key)
    rows = []
    if editing:
        extra = ""
        if key == "split_size":
            extra = f"\n<b>Max:</b> <code>{format_size(_max_split())}</code>"
        text += f"\n\n{ask}{extra}\n<b>Timeout:</b> 60 sec"
        if error:
            text += f"\n\n✘ <i>{esc(error)}</i>"
        row = [btn("Stop Change", f"us|page|{key}|{uid}")]
        if present:
            row.append(btn("Delete", f"us|del|{key}|{uid}"))
        rows.append(row)
    else:
        if key == "thumb" and present:
            rows.append([btn("View Thumbnail", f"us|vthumb|{uid}")])
        if key == "split_size":
            equal = data.get("equal_splits", ZxConfig.EQUAL_PARTS)
            rows.append([btn("Disable Equal Splits" if equal else "Enable Equal Splits", f"us|esplits|{uid}")])
        short = {"ytopt": "Options", "ycookies": "Cookies"}.get(key, title)
        row = [btn(f"{'Change' if present else 'Set'} {short}", f"us|edit|{key}|{uid}")]
        if present:
            row.append(btn("Delete", f"us|del|{key}|{uid}"))
        rows.append(row)
    rows.append(_nav(uid, back))
    return text, markup(rows)


def delete_value(uid, key):
    if key == "thumb":
        if os.path.exists(_thumb(uid)):
            os.remove(_thumb(uid))
        DbManager.unset_user_data(uid, "thumb_file_id")
    elif key == "ycookies":
        if os.path.isfile(_cookies(uid)):
            os.remove(_cookies(uid))
    else:
        DbManager.unset_user_data(uid, STORED[key])


def reset_all(uid):
    for key in PAGES:
        delete_value(uid, key)
    for key in ("upload_as_media", "equal_splits", "mediainfo"):
        DbManager.unset_user_data(uid, key)


def parse_value(uid, key, text):
    """Check and convert typed text; raises ValueError with a short reason."""
    value = text.strip()
    if key == "split_size":
        size = parse_size(value)
        if size < 10 * 1024 * 1024:
            raise ValueError("The minimum split size is 10MB")
        return min(normalize(size), _max_split())
    if key == "ldump":
        if not value.lstrip("-").isdigit():
            raise ValueError("Send a numeric chat ID such as -1001234567890")
        return value
    if key == "ytopt" and ":" not in value:
        raise ValueError("Send the options as key:value|key:value")
    return value


def load_usetting_handlers():
    bot = ZxClient.bot
    suffix = ZxConfig.CMD_SUFFIX

    @bot.on_message(filters.command([f"usetting{suffix}", f"us{suffix}"]))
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
        await message.reply_to_message.download(file_name=os.path.abspath(_thumb(uid)))
        DbManager.update_user_data(uid, {"thumb_file_id": photo.file_id})
        await message.reply_text("✓ <b>Custom thumbnail saved!</b> <i>It will be attached to all your future leeched files.</i>")

    @bot.on_callback_query(filters.regex(r"^us\|"))
    async def usetting_callbacks(_, query):
        parts = query.data.split("|")
        uid = int(parts[-1])
        if query.from_user.id != uid:
            return await query.answer("That's not yours!", show_alert=True)
        action = parts[1]
        msg = query.message
        user = query.from_user

        if action == "close":
            USER_INPUT_STATE.pop(uid, None)
            await query.answer("Closed")
            reply = msg.reply_to_message
            await msg.delete()
            if reply:
                try:
                    await reply.delete()
                except Exception:
                    pass
            return
        if action == "vthumb":
            await query.answer()
            if os.path.exists(_thumb(uid)):
                await msg.reply_photo(_thumb(uid), caption="㊂ <b><u>Custom Thumbnail :</u></b>",
                                      reply_markup=markup([[btn("Close", f"bt_close_{uid}", "danger")]]))
            return

        USER_INPUT_STATE.pop(uid, None)
        data = DbManager.get_user_data(uid)
        answer = ""
        if action == "main":
            text, buttons = main_ui(user)
        elif action == "universal":
            text, buttons = universal_ui(user)
        elif action == "leech":
            text, buttons = leech_ui(user)
        elif action == "page":
            text, buttons = page_ui(parts[2], uid)
        elif action == "edit":
            key = parts[2]
            USER_INPUT_STATE[uid] = {"key": key, "msg": msg, "expires": time.time() + 60}
            text, buttons = page_ui(key, uid, editing=True)
        elif action == "del":
            delete_value(uid, parts[2])
            text, buttons = page_ui(parts[2], uid)
            answer = "Deleted"
        elif action == "doc":
            DbManager.update_user_data(uid, {"upload_as_media": not data.get("upload_as_media", ZxConfig.UPLOAD_AS_MEDIA)})
            text, buttons = leech_ui(user)
        elif action == "esplits":
            DbManager.update_user_data(uid, {"equal_splits": not data.get("equal_splits", ZxConfig.EQUAL_PARTS)})
            text, buttons = page_ui("split_size", uid)
        elif action == "mediainfo":
            DbManager.update_user_data(uid, {"mediainfo": not data.get("mediainfo", ZxConfig.SHOW_MEDIAINFO)})
            text, buttons = universal_ui(user)
        elif action == "reset_all":
            reset_all(uid)
            text, buttons = main_ui(user)
            answer = "Settings reset"
        else:
            return await query.answer()
        await query.answer(answer)
        try:
            await msg.edit_text(text, reply_markup=buttons, disable_web_page_preview=True)
        except Exception:
            pass

    @bot.on_message(filters.private | filters.group, group=5)
    async def capture_user_input(_, message):
        if not message.from_user:
            return
        uid = message.from_user.id
        state = USER_INPUT_STATE.get(uid)
        if not state:
            return
        if time.time() > state["expires"]:
            USER_INPUT_STATE.pop(uid, None)
            return
        if message.text and message.text.startswith("/"):
            return
        key, panel = state["key"], state["msg"]

        async def drop():
            try:
                await message.delete()
            except Exception:
                pass

        async def retry(error):
            await drop()
            text, buttons = page_ui(key, uid, editing=True, error=error)
            await panel.edit_text(text, reply_markup=buttons, disable_web_page_preview=True)

        banner = ""
        if key == "thumb":
            if not message.photo:
                return await retry("Send a photo.")
            await message.download(file_name=os.path.abspath(_thumb(uid)))
            DbManager.update_user_data(uid, {"thumb_file_id": message.photo.file_id})
            banner = "✓ <b>Custom thumbnail saved successfully!</b>"
        elif key == "ycookies":
            if not message.document:
                return await retry("Send cookies.txt as a document.")
            await message.download(file_name=os.path.abspath(_cookies(uid)))
        else:
            if not message.text:
                return await retry("Send text.")
            try:
                value = parse_value(uid, key, message.text)
            except ValueError as error:
                return await retry(str(error))
            DbManager.update_user_data(uid, {STORED[key]: value})
        USER_INPUT_STATE.pop(uid, None)
        await drop()
        text, buttons = page_ui(key, uid, banner=banner)
        await panel.edit_text(text, reply_markup=buttons, disable_web_page_preview=True)
