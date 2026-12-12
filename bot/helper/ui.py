"""Shared text builders for the bot's Telegram HTML messages.

Style: a title line, a separator, then a tree inside a blockquote.
Text and layout only; no behaviour lives here.
"""

SEP = "━" * 20


def title(text):
    return f"㊂ <b>{text}</b>"


def header(text):
    return f"⌬ <b>{text}</b>"


def tree(rows):
    """Render (label, value) pairs, or plain strings, as a ╭ ┠ ╰ tree in a blockquote."""
    lines = []
    last = len(rows) - 1
    for i, row in enumerate(rows):
        if isinstance(row, (tuple, list)):
            label, value = row
            body = f"➲ {label} : {value}"
        else:
            body = f"➲ {row}"
        if last == 0:
            mark = "╰"
        elif i == 0:
            mark = "╭"
        elif i == last:
            mark = "╰"
        else:
            mark = "┠"
        lines.append(f"{mark} {body}")
    return "<blockquote>" + "\n".join(lines) + "</blockquote>"


def panel(name, rows, footer=None):
    text = f"{title(name)}\n{SEP}\n{tree(rows)}"
    if footer:
        text += f"\n{footer}"
    return text


def notice(name, message):
    return f"{title(name)}\n{SEP}\n{tree([message])}"
