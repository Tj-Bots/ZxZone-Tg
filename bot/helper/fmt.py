"""Message text builders: a title line, then a blockquote tree.

    ㊂ <b>Title</b>
    <blockquote>╭ ➲ <b>Label:</b> value
    ┠ ➲ ...
    ╰ ➲ ...</blockquote>

Failures use "✘ <b>Title</b>", successes "✓ <b>Title</b>". Text only.
"""
import html

OK = "✓"
FAIL = "✘"
MARK = "㊂"


def esc(value):
    return html.escape(str(value if value is not None else ""))


def title(text, mark=MARK):
    return f"{mark} <b>{text}</b>"


def tree(rows, bullet="➲"):
    """Rows are (label, value) pairs or plain strings. Rendered inside a blockquote."""
    lines = []
    last = len(rows) - 1
    for i, row in enumerate(rows):
        if isinstance(row, (tuple, list)):
            body = f"{bullet} <b>{row[0]}:</b> {row[1]}" if bullet else f"<b>{row[0]}:</b> {row[1]}"
        else:
            body = f"{bullet} {row}" if bullet else str(row)
        if last == 0 or i == last:
            mark = "╰"
        elif i == 0:
            mark = "╭"
        else:
            mark = "┠"
        lines.append(f"{mark} {body}")
    return "<blockquote>" + "\n".join(lines) + "</blockquote>"


def panel(name, rows, kind="info"):
    mark = {"ok": OK, "fail": FAIL}.get(kind, MARK)
    return f"{title(name, mark)}\n{tree(rows)}"


def ok(name, rows):
    return panel(name, rows, "ok")


def fail(name, rows):
    return panel(name, rows, "fail")


def notice(message, name="Notice", kind="info"):
    return panel(name, [message], kind)


def denied(message="You are not allowed to use this command."):
    return panel("Access Denied", [message], "fail")


def mode_tag(engine):
    """Mode line such as '#Leech | #ytdlp'."""
    tag = {"Direct": "Direct", "yt-dlp": "ytdlp", "qBittorrent": "qBit"}.get(engine, str(engine))
    return f"#Leech | #{tag}"
