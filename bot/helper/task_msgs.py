"""Messages sent when a task is stopped, fails or finishes (Go bot wording)."""
import time

from bot.helper.fmt import mode_tag, stopped
from bot.helper.utils import format_time


def _stage_kind(stage):
    return "Upload" if str(stage).startswith(("Upload", "Split")) else "Download"


def cancelled_text(name, gid, user, stage="", engine="Direct", started=None):
    kind = _stage_kind(stage)
    reason = "Your upload has been stopped!" if kind == "Upload" else "Download stopped by user!"
    return stopped(f"{kind} Stopped!", user, reason, mode_tag(engine), format_time(time.time() - (started or time.time())))


def failed_text(name, stage, reason, user, engine="Direct", started=None):
    kind = _stage_kind(stage)
    return stopped(f"{kind} Stopped!", user, str(reason)[:700], mode_tag(engine), format_time(time.time() - (started or time.time())))
