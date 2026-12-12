"""/stats pages: Bot Stats and OS Stats, laid out like the Go bot."""
import os
import platform
import shutil
import time

import psutil

from bot.helper.status_ui import format_uptime
from bot.helper.utils import format_size, get_progress_bar

STATS_HOME = "⌬ <b><i>Bot & OS Statistics!</i></b>"


def _bar(percent):
    return f"{get_progress_bar(percent)} {percent:.1f}%"


def render_bot_stats():
    mem = psutil.virtual_memory()
    swap = psutil.swap_memory()
    try:
        disk = shutil.disk_usage(".")
        disk_total, disk_used, disk_free = disk.total, disk.used, disk.free
    except OSError:
        disk_total = disk_used = disk_free = 0
    disk_percent = disk_used * 100 / disk_total if disk_total else 0
    try:
        io = psutil.disk_io_counters()
        read, write = format_size(io.read_bytes), format_size(io.write_bytes)
    except Exception:
        read = write = "Access Denied"
    app_ram = psutil.Process(os.getpid()).memory_info().rss
    return (
        "⌬ <b><i>BOT STATISTICS :</i></b>\n"
        f"<blockquote>➲ <b>Bot Uptime :</b> {format_uptime()}</blockquote>\n\n"
        "<blockquote><b>╭</b> <b><i>RAM ( MEMORY ) :</i></b>\n"
        f"┠ {_bar(mem.percent)}\n"
        f"┠ <b>App RAM :</b> <code>{format_size(app_ram)}</code>\n"
        f"<b>╰</b> <b>U :</b> {format_size(mem.used)} | <b>F :</b> {format_size(mem.available)} | <b>T :</b> {format_size(mem.total)}</blockquote>\n\n"
        "<blockquote><b>╭</b> <b><i>SWAP MEMORY :</i></b>\n"
        f"┠ {_bar(swap.percent)}\n"
        f"<b>╰</b> <b>U :</b> {format_size(swap.used)} | <b>F :</b> {format_size(swap.free)} | <b>T :</b> {format_size(swap.total)}</blockquote>\n\n"
        "<blockquote><b>╭</b> <b><i>DISK :</i></b>\n"
        f"┠ {_bar(disk_percent)}\n"
        f"┠ <b>Total Disk Read :</b> {read}\n"
        f"┠ <b>Total Disk Write :</b> {write}\n"
        f"<b>╰</b> <b>U :</b> {format_size(disk_used)} | <b>F :</b> {format_size(disk_free)} | <b>T :</b> {format_size(disk_total)}</blockquote>"
    )


def render_os_stats():
    cpu = psutil.cpu_percent(interval=0.3)
    cores = psutil.cpu_count(logical=True) or 0
    try:
        load = " ".join(f"{x:.2f}" for x in os.getloadavg())
    except (OSError, AttributeError):
        load = "N/A"
    net = psutil.net_io_counters()
    boot = max(0, int(time.time() - psutil.boot_time()))
    days, rest = divmod(boot, 86400)
    hours, rest = divmod(rest, 3600)
    return (
        "⌬ <b><i>OS STATISTICS :</i></b>\n"
        "<blockquote><b>╭</b> <b><i>SYSTEM :</i></b>\n"
        f"┠ <b>OS :</b> {platform.system()} {platform.release()}\n"
        f"┠ <b>Arch :</b> {platform.machine()}\n"
        f"┠ <b>Python :</b> {platform.python_version()}\n"
        f"<b>╰</b> <b>OS Uptime :</b> {days}d {hours}h {rest // 60}m</blockquote>\n\n"
        "<blockquote><b>╭</b> <b><i>CPU :</i></b>\n"
        f"┠ {_bar(cpu)}\n"
        f"┠ <b>Cores :</b> {cores}\n"
        f"<b>╰</b> <b>Load :</b> {load}</blockquote>\n\n"
        "<blockquote><b>╭</b> <b><i>NETWORK :</i></b>\n"
        f"┠ <b>Total Upload :</b> {format_size(net.bytes_sent)}\n"
        f"<b>╰</b> <b>Total Download :</b> {format_size(net.bytes_recv)}</blockquote>"
    )
