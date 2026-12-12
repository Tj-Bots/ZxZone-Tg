"""Message text builders in the style of the Go bot (azml-go) and the Python bot (ZxZone-MLB).

    ㊂ <b><u>Title :</u></b>

    <blockquote><b>╭</b> <b>Label :</b> value
    ┠ <b>Label :</b> value
    <b>╰</b> <b>Label :</b> value</blockquote>

Single settings use "➲ <b>Label :</b> value" lines. Errors and finish messages use the
"Task for / Due To / Mode / Elapsed" tree. Text only.
"""
import html

MARK = "㊂"


def esc(value):
    return html.escape(str(value if value is not None else ""))


def title(name):
    return f"{MARK} <b><u>{name} :</u></b>\n\n"


def head(text):
    return f"⌬ <b><i>{text}</i></b>"


def tree(rows, sep=" :"):
    """Rows are (label, value) pairs or plain strings. Rendered inside a blockquote."""
    lines = []
    last = len(rows) - 1
    for i, row in enumerate(rows):
        if isinstance(row, (tuple, list)):
            body = f"<b>{row[0]}{sep}</b> {row[1]}"
        else:
            body = str(row)
        if last == 0 or i == last:
            mark = "╰"
        elif i == 0:
            mark = "╭"
        else:
            mark = "┠"
        lines.append(f"<b>{mark}</b> {body}" if mark in "╭╰" else f"{mark} {body}")
    return "<blockquote>" + "\n".join(lines) + "</blockquote>"


def block(name, rows, sep=" :"):
    return f"{title(name)}{tree(rows, sep)}"


def note(name, text):
    return f"{title(name)}<blockquote>{text}</blockquote>"


def kv(label, value):
    return f"➲ <b>{label} :</b> {value}"


def notice(text):
    return text


def ok(text):
    return f"✓ <b>{text}</b>"


def fail(text):
    return f"✘ <b>{text}</b>"


def denied(message=None):
    return (
        "⌬ <b>Access Denied!</b>\n"
        + (f"{message}\n" if message else "You are not authorized to use this bot.\n")
        + "Contact the bot owner to get authorization."
    )


def stopped(header, user, reason, mode, elapsed):
    """The Download / Upload Stopped! message."""
    return (
        f"<i><b>{header}</b></i>\n\n"
        f"<blockquote><b>╭</b> <b>Task for:</b> {user}\n"
        f"┠ <b>Due To:</b> {esc(reason)}\n"
        f"┠ <b>Mode:</b> {esc(mode)}\n"
        f"<b>╰</b> <b>Elapsed:</b> {elapsed}</blockquote>"
    )


_SMALL_CAPS = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "ᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ",
)


def sc(text):
    """Small caps, as the Go bot writes some buttons and headers."""
    return str(text).translate(_SMALL_CAPS)


def mode_tag(engine):
    """Mode line such as '#Leech | #ytdlp'."""
    tag = {"Direct": "Direct", "yt-dlp": "ytdlp", "qBittorrent": "qBit"}.get(engine, str(engine))
    return f"#Leech | #{tag}"
