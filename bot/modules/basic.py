import asyncio
from time import time

from wzgram import filters

from bot import bot_start_time
from bot.core.config_manager import ZxConfig
from bot.core.zx_client import ZxClient
from bot.helper.buttons import btn, markup
from bot.helper.fmt import denied, esc, notice, panel, title, tree
from bot.helper.security import is_admin, is_authorized
from bot.helper.status_ui import build_stats_only, build_status_page, format_uptime


def _quick_guide(suffix):
    return (
        f"{title(esc(ZxConfig.BOT_HEADER_TEXT))}\n"
        "<i>Quick Guide</i>\n"
        + tree([
            f"Send /leech{suffix} with a direct link to leech it",
            f"Use /ytdlleech{suffix} for video streams and /qbleech{suffix} for torrents",
            f"Open /status{suffix} to watch your tasks",
            "Tap Help for the short guide",
        ])
    )


def _short_guide(suffix):
    return (
        f"{title('Help')}\n"
        + tree([
            f"/leech{suffix} link - direct link or replied file",
            f"/ytdlleech{suffix} link - video with quality choice",
            f"/qbleech{suffix} link - magnet or torrent link",
            "Add -n NewName to rename the result",
            f"/status{suffix} - running tasks, /c{suffix}_ID cancels one",
            f"/usetting{suffix} - your own settings",
        ])
    )


def full_help(suffix):
    def section(name, rows):
        body = "\n".join(f"➲ /{cmd}{suffix} - {text}" for cmd, text in rows)
        return f"{title(name)}\n<blockquote>{body}</blockquote>"

    parts = [
        section("General", [
            ("start", "Open the quick guide"),
            ("help", "Show all commands"),
            ("status", "Show running tasks and bot stats"),
            ("ping", "Check the bot latency"),
        ]),
        section("Leech", [
            ("leech", "Leech a direct link or a replied file"),
            ("ytdlleech", "Leech a video stream with yt-dlp"),
            ("qbleech", "Leech a magnet or torrent link"),
        ]),
        section("Settings", [
            ("usetting", "Open your personal settings"),
        ]),
        f"{title('Cancel')}\n<blockquote>➲ /c{suffix}_ID - Cancel the task with that ID</blockquote>",
    ]
    owner = section("Owner", [
        ("bsetting", "Open the bot settings"),
        ("auth", "Authorize a user or chat"),
        ("unauth", "Remove an authorization"),
        ("addadmin", "Promote a user to admin"),
        ("rmadmin", "Demote an admin"),
        ("log", "Get the log file"),
        ("restart", "Restart the bot"),
    ])
    return "\n\n".join(parts[:3] + [parts[3], owner])


def load_basic_handlers():
    bot = ZxClient.bot
    suffix = ZxConfig.CMD_SUFFIX

    def _can_use(query, uid):
        return query.from_user.id == uid or is_admin(query.from_user.id)

    def _start_buttons(uid):
        return markup([[btn("Help", f"bt_help_{uid}", "primary"), btn("Close", f"bt_close_{uid}", "danger")]])

    @bot.on_message(filters.command([f"start{suffix}"]))
    async def start_cmd(_, message):
        uid = message.from_user.id if message.from_user else 0
        await message.reply_text(
            _quick_guide(suffix), reply_markup=_start_buttons(uid), disable_web_page_preview=True
        )

    @bot.on_message(filters.command([f"help{suffix}"]))
    async def help_cmd(_, message):
        uid = message.from_user.id if message.from_user else 0
        await message.reply_text(
            full_help(suffix),
            reply_markup=markup([[btn("Close", f"bt_close_{uid}", "danger")]]),
            disable_web_page_preview=True,
        )

    @bot.on_callback_query(filters.regex(r"^bt_"))
    async def basic_callbacks(_, query):
        action, uid = query.data[3:].rsplit("_", 1)
        uid = int(uid)
        if not _can_use(query, uid):
            return await query.answer("This message belongs to another user.", show_alert=True)
        if action == "close":
            reply = query.message.reply_to_message
            await query.message.delete()
            if reply:
                try:
                    await reply.delete()
                except Exception:
                    pass
            return
        if action == "start":
            text, rows = _quick_guide(suffix), [[btn("Help", f"bt_help_{uid}", "primary"), btn("Close", f"bt_close_{uid}", "danger")]]
        elif action == "help":
            text = _short_guide(suffix)
            rows = [[
                btn("Full Help", f"bt_full_{uid}", "primary"),
                btn("Back", f"bt_start_{uid}", "primary"),
                btn("Close", f"bt_close_{uid}", "danger"),
            ]]
        else:
            text = full_help(suffix)
            rows = [[btn("Back", f"bt_help_{uid}", "primary"), btn("Close", f"bt_close_{uid}", "danger")]]
        await query.message.edit_text(text, reply_markup=markup(rows), disable_web_page_preview=True)

    @bot.on_message(filters.command([f"ping{suffix}"]))
    async def ping_cmd(_, message):
        t1 = time()
        msg = await message.reply_text(notice("Checking latency"))
        ms = round((time() - t1) * 1000, 2)
        await msg.edit_text(panel("Pong", [
            ("Latency", f"<code>{ms} ms</code>"),
            ("Uptime", f"<code>{format_uptime()}</code>"),
        ]))

    @bot.on_message(filters.command([f"status{suffix}", "st"]))
    async def status_cmd(_, message):
        if not message.from_user or not is_authorized(message):
            return await message.reply_text(denied())
        text, keyboard = build_status_page(1)
        if text is None:
            sent = await message.reply_text(build_stats_only(), disable_web_page_preview=True)

            async def clean():
                await asyncio.sleep(3)
                for item in (sent, message):
                    try:
                        await item.delete()
                    except Exception:
                        pass
            asyncio.create_task(clean())
            return
        await bot.send_message(
            message.chat.id, text, reply_markup=keyboard, disable_web_page_preview=True,
        )
        try:
            await message.delete()
        except Exception:
            pass

    @bot.on_callback_query(filters.regex(r"^st_page_"))
    async def status_page_callback(_, query):
        page = int(query.data.rsplit("_", 1)[1])
        text, keyboard = build_status_page(page)
        if text is None:
            await query.answer("No active tasks.")
            try:
                await query.message.delete()
            except Exception:
                pass
            return
        try:
            await query.message.edit_text(text, reply_markup=keyboard, disable_web_page_preview=True)
        except Exception:
            pass
        await query.answer("Refreshed")
