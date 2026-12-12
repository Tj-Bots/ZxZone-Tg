"""Status message: per-task blocks, the Bot Stats block and the page buttons.

    <b>╭</b> <b>Name:</b> <code>file.mkv</code>
    ┠ [●●●●○○○○○○○○] <i>33.3%</i>
    ┠ <b>Status:</b> <i>Downloading</i>
    ...
    <b>╰</b> <b>Cancel:</b> /c_zxabc123
"""
import shutil
import time

import psutil

from bot import bot_start_time
from bot.core.config_manager import ZxConfig
from bot.helper.buttons import btn, markup
from bot.helper.fmt import esc, mode_tag
from bot.helper.utils import format_size, format_time, get_progress_bar

_net = {"time": 0.0, "sent": 0, "recv": 0, "up": 0.0, "down": 0.0}


def format_uptime():
    seconds = max(0, int(time.time() - bot_start_time))
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)
    if days:
        return f"{days}d {hours}h {minutes}m"
    if hours:
        return f"{hours}h {minutes}m {seconds}s"
    if minutes:
        return f"{minutes}m {seconds}s"
    return f"{seconds}s"


def _net_speed():
    """Network speed since the previous call, in bytes per second."""
    now = time.time()
    try:
        io = psutil.net_io_counters()
    except Exception:
        return 0.0, 0.0
    if _net["time"] and now - _net["time"] >= 1:
        span = now - _net["time"]
        _net["up"] = max(0, io.bytes_sent - _net["sent"]) / span
        _net["down"] = max(0, io.bytes_recv - _net["recv"]) / span
    if not _net["time"] or now - _net["time"] >= 1:
        _net.update(time=now, sent=io.bytes_sent, recv=io.bytes_recv)
    return _net["down"], _net["up"]


def all_tasks():
    """Tasks of both engines, oldest first."""
    from bot.modules import advanced_leech, direct_leech
    tasks = list(direct_leech.ACTIVE_TASKS.values()) + list(advanced_leech.TASKS.values())
    tasks.sort(key=lambda t: t.get("started_at", 0))
    return tasks


def find_task(gid):
    from bot.modules import advanced_leech, direct_leech
    return direct_leech.ACTIVE_TASKS.get(gid) or advanced_leech.TASKS.get(gid)


def user_label(user):
    """'@username' or the first name, as plain text."""
    if not user:
        return "User"
    if getattr(user, "username", None):
        return f"@{user.username}"
    return esc(getattr(user, "first_name", None) or "User")


def task_owner_id(task):
    source = task.get("source_message")
    user = getattr(source, "from_user", None)
    return user.id if user else 0


def _status_word(task):
    stage = esc(task.get("stage") or "Working")
    if task.get("queue_pos"):
        stage += f" (#{task['queue_pos']} of {task.get('queue_total', task['queue_pos'])})"
    if not ZxConfig.DELETE_LINKS:
        try:
            link = getattr(task.get("source_message"), "link", None)
        except Exception:
            link = None
        if link:
            return f'<a href="{link}">{stage}</a>'
    return stage


def task_block(task):
    gid = task["gid"]
    pct = max(0.0, min(100.0, float(task.get("pct") or 0)))
    engine = task.get("engine_name") or "Direct"
    stage = str(task.get("stage") or "")
    started = task.get("started_at") or time.time()
    label = task.get("user_label") or esc(task.get("user_mention") or "User")
    lines = [
        f"<b>╭</b> <b>Name:</b> <code>{esc(task.get('file_name') or 'Preparing task')}</code>",
        f"┠ [{get_progress_bar(pct)}] <i>{pct:.1f}%</i>",
        f"┠ <b>Status:</b> <i>{_status_word(task)}</i>",
        f"┠ <b>Processed:</b> {esc(task.get('done_size') or '0 B')} of {esc(task.get('total_size') or '0 B')}",
        f"┠ <b>Speed:</b> {esc(task.get('speed') or '0 B')}/s",
        f"┠ <b>ETA:</b> {esc(task.get('eta') or '0s')} | <b>Elapsed:</b> {format_time(time.time() - started)}",
    ]
    if engine == "qBittorrent" and stage.startswith("Downloading"):
        lines.append(
            f"┠ <b>Seeders:</b> {task.get('seeders', 0)} | <b>Leechers:</b> {task.get('leechers', 0)}"
        )
    lines += [
        f"┠ <b>Engine:</b> {esc(engine)}",
        f"┠ <b>Mode:</b> {esc(mode_tag(task.get('mode_engine') or engine))}",
        f"┠ <b>User:</b> <code>{label}</code>",
        f"<b>╰</b> <b>Cancel:</b> /c{ZxConfig.CMD_SUFFIX}_{gid}",
    ]
    text = "\n".join(lines)
    if ZxConfig.STATUS_QUOTE:
        text = f"<blockquote>{text}</blockquote>"
    return text


def bot_stats(active):
    cpu = psutil.cpu_percent()
    ram = psutil.virtual_memory().percent
    try:
        free = format_size(shutil.disk_usage(".").free)
    except OSError:
        free = "N/A"
    down, up = _net_speed()
    return (
        "⌬ <b><i>Bot Stats</i></b>\n"
        f"<blockquote><b>╭</b> <b>Active Tasks:</b> {active}\n"
        f"┠ <b>Ram:</b> {ram:.0f}% | <b>Cpu:</b> {cpu:.0f}%\n"
        f"┠ <b>Uptime:</b> {format_uptime()}\n"
        f"┠ <b>Free:</b> {free}\n"
        f"<b>╰</b> <b>DL:</b> {format_size(down)}/s | <b>Ul:</b> {format_size(up)}/s</blockquote>"
    )


def _header():
    header = (ZxConfig.STATUS_HEADER or "").strip()
    return f"{header}\n\n" if header else ""


def render_task_text(task):
    """The message shown under one task: its block and the bot stats."""
    return f"{task_block(task)}\n\n{bot_stats(len(all_tasks()))}"


def build_status_text(*, gid, **fields):
    """Store the latest progress values on the task and render its message."""
    task = find_task(gid)
    if task is None:
        task = {"gid": gid}
    mapping = {
        "file_name": "file_name", "pct": "pct", "stage_status": "stage", "done_size": "done_size",
        "total_size": "total_size", "speed": "speed", "eta": "eta", "engine_name": "engine_name",
    }
    for key, target in mapping.items():
        if key in fields:
            task[target] = fields[key]
    if fields.get("user_mention") and not task.get("user_mention"):
        task["user_mention"] = fields["user_mention"]
    return render_task_text(task)


def pages(tasks):
    size = max(1, int(ZxConfig.STATUS_PAGE_LIMIT or 4))
    return max(1, -(-len(tasks) // size)), size


def build_status_page(page=1, uid=None):
    """Return (text, markup) for /status, or (None, None) when nothing is running.

    With uid only that user's tasks are listed (/status me).
    """
    tasks = all_tasks()
    if uid:
        tasks = [t for t in tasks if task_owner_id(t) == uid]
    prefix = "st_mine" if uid else "st_page"
    if not tasks:
        return None, None
    total, size = pages(tasks)
    page = max(1, min(page, total))
    chunk = tasks[(page - 1) * size: page * size]
    body = "\n\n".join(task_block(t) for t in chunk)
    text = f"{_header()}{body}\n\n{bot_stats(len(tasks))}"
    if total == 1:
        rows = [[btn("⟳ Refresh", f"{prefix}_1", "primary")]]
    else:
        rows = [[
            btn("⫷", f"{prefix}_{page - 1 if page > 1 else total}", "primary"),
            btn(f"⌬ Pages {page}/{total}", f"{prefix}_{page}", "primary"),
            btn("⫸", f"{prefix}_{page + 1 if page < total else 1}", "primary"),
        ]]
    return text, markup(rows)


def build_stats_only():
    return f"{_header()}{bot_stats(0)}"


def status_keyboard(gid):
    return markup([[btn("⟳ Refresh", f"zx_refresh_{gid}", "primary")]])
