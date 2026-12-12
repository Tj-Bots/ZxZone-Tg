"""Task persistence for the restart notice, and the notice itself."""
import json
import os
import time
from datetime import datetime

from bot import BOT_VERSION, LOGGER
from bot.core.config_manager import ZxConfig
from bot.helper.fmt import esc, head, tree

TASKS_FILE = "active_tasks.json"
RESTART_FILE = ".restartmsg"

_registries = []
_last_save = [0.0]


class TaskDict(dict):
    """A task registry that writes its names to disk whenever it changes."""

    def __init__(self):
        super().__init__()
        _registries.append(self)

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        save_tasks()

    def pop(self, *args):
        result = super().pop(*args)
        save_tasks()
        return result


def save_tasks(throttle=False):
    now = time.time()
    if throttle and now - _last_save[0] < 10:
        return
    _last_save[0] = now
    items = []
    for registry in _registries:
        for task in list(registry.values()):
            user = getattr(getattr(task.get("source_message"), "from_user", None), "id", 0)
            items.append({
                "name": str(task.get("file_name") or task.get("name") or "Task"),
                "user": task.get("user_label") or "User",
                "user_id": user,
            })
    try:
        if items:
            with open(TASKS_FILE, "w", encoding="utf-8") as handle:
                json.dump(items, handle)
        elif os.path.exists(TASKS_FILE):
            os.remove(TASKS_FILE)
    except OSError:
        pass


def _read_stopped():
    try:
        with open(TASKS_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
        os.remove(TASKS_FILE)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _now():
    try:
        if ZxConfig.TIMEZONE:
            from zoneinfo import ZoneInfo
            return datetime.now(ZoneInfo(ZxConfig.TIMEZONE))
    except Exception:
        pass
    return datetime.now().astimezone()


def restart_text(stopped, heading="Bot Restarted!"):
    now = _now()
    rows = [
        ("Date", now.strftime("%d/%m/%Y")),
        ("Time", now.strftime("%I:%M:%S %p")),
        ("TimeZone", esc(now.tzname() or "UTC")),
        ("Version", esc(BOT_VERSION)),
    ]
    text = f"{head(heading)}\n{tree(rows, sep=':')}"
    if stopped:
        by_user = {}
        for item in stopped:
            by_user.setdefault((item.get("user_id"), item["user"]), []).append(item)
        for (uid, name), items in by_user.items():
            who = f'<a href="tg://user?id={uid}">{esc(name)}</a>' if uid else esc(name)
            text += f"\n\n{who}: " + " ".join(f"{i} |" for i in range(1, len(items) + 1))
    return text


async def send_restart_notice(client):
    stopped = _read_stopped()
    text = restart_text(stopped)
    targets = []
    try:
        with open(RESTART_FILE, encoding="utf-8") as handle:
            saved = json.load(handle)
        os.remove(RESTART_FILE)
        await client.edit_message_text(saved["chat_id"], saved["message_id"], restart_text(stopped, "Restarted Successfully!"))
        if saved["chat_id"] == ZxConfig.OWNER_ID:
            return
    except Exception:
        pass
    if ZxConfig.OWNER_ID:
        targets.append(ZxConfig.OWNER_ID)
    log_chat = str(ZxConfig.BOT_LOG_CHANNEL).strip()
    if log_chat.lstrip("-").isdigit():
        targets.append(int(log_chat))
    for chat in targets:
        try:
            await client.send_message(chat, text)
        except Exception as error:
            LOGGER.warning(f"Could not send the restart notice to {chat}: {error}")
