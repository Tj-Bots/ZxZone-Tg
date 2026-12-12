import shutil
import time

import psutil

from bot import bot_start_time
from bot.helper.ui import SEP, title, tree
from bot.helper.utils import format_size, format_time, get_progress_bar


def format_uptime():
    seconds = max(0, int(time.time() - bot_start_time))
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}h{minutes}m{seconds}s"
    if minutes:
        return f"{minutes}m{seconds}s"
    return f"{seconds}s"


def build_status_text(
    *,
    file_name,
    pct,
    stage_status,
    done_size,
    total_size,
    speed,
    eta,
    engine_name,
    user_mention,
    gid,
):
    pct = max(0.0, min(100.0, float(pct or 0)))
    bar = get_progress_bar(pct)
    cpu = psutil.cpu_percent()
    ram = psutil.virtual_memory().percent
    try:
        free_disk = format_size(shutil.disk_usage(".").free)
    except OSError:
        free_disk = "N/A"
    return (
        f"{title('ZxZone Cloud Engine')}\n"
        f"{SEP}\n"
        f"⌬ <code>{file_name}</code>\n"
        f"{bar} {pct:.2f}%\n"
        + tree([
            ("Status", stage_status),
            ("Size", f"{done_size} / {total_size}"),
            ("Speed", f"{speed}/s"),
            ("ETA", eta),
            ("Engine", engine_name),
            ("User", user_mention),
            ("Stop", f"/cancel_{gid}"),
        ])
        + f"\n{SEP}\n"
        + tree([
            ("CPU", f"{cpu}%"),
            ("RAM", f"{ram}%"),
            ("Free", free_disk),
            ("Uptime", format_uptime()),
        ])
    )


def status_keyboard(gid):
    from wzgram.types import InlineKeyboardMarkup, InlineKeyboardButton
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("Refresh", callback_data=f"zx_refresh_{gid}")]]
    )
