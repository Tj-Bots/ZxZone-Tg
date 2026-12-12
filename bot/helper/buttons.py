"""Inline button helpers with Telegram button colors.

Colors: primary = blue, success = green, danger = red. The installed wzgram
supports them through enums.ButtonStyle; if it does not, buttons are plain.
"""
from wzgram.types import InlineKeyboardButton, InlineKeyboardMarkup

try:
    from wzgram.enums import ButtonStyle
    _STYLES = {
        "primary": ButtonStyle.PRIMARY,
        "success": ButtonStyle.SUCCESS,
        "danger": ButtonStyle.DANGER,
    }
except Exception:  # older library: keep the layout, lose the colors
    _STYLES = {}


def btn(text, data=None, style=None, url=None):
    kwargs = {}
    if style and style in _STYLES:
        kwargs["style"] = _STYLES[style]
    if url:
        return InlineKeyboardButton(text, url=url, **kwargs)
    return InlineKeyboardButton(text, callback_data=data, **kwargs)


def markup(rows):
    return InlineKeyboardMarkup(rows)


def back_close(back_data, close_data):
    return [btn("Back", back_data, "primary"), btn("Close", close_data, "danger")]


def close_row(close_data):
    return [btn("Close", close_data, "danger")]
