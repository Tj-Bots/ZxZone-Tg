"""Messages sent when a task is cancelled, fails or finishes."""
from bot.helper.fmt import esc, fail, panel


def cancelled_text(name, gid, user):
    return panel("Task Cancelled", [
        ("Name", f"<code>{esc(name)}</code>"),
        ("GID", f"<code>{esc(gid)}</code>"),
        ("User", user),
    ])


def failed_text(name, stage, reason, user):
    heading = "Upload Failed" if str(stage).startswith(("Upload", "Split")) else "Download Failed"
    return fail(heading, [
        ("Name", f"<code>{esc(name)}</code>"),
        ("Reason", f"<code>{esc(str(reason)[:700])}</code>"),
        ("User", user),
    ])
