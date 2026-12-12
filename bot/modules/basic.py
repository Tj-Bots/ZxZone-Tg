import asyncio
from time import time

from wzgram import filters

from bot.core.config_manager import ZxConfig
from bot.core.zx_client import ZxClient
from bot.helper.buttons import btn, markup
from bot.helper.fmt import block, denied
from bot.helper.security import is_admin, is_authorized
from bot.helper.status_ui import build_stats_only, build_status_page, format_uptime
from bot.helper.sys_stats import STATS_HOME, render_bot_stats, render_os_stats


UPDATES_URL = "https://t.me/Tj_Leech"
GROUP_URL = "https://t.me/Tj_Leech_Group"
OWNER_URL = "https://t.me/Tj_Bots"


def _quick_guide(suffix):
    return (
        "<blockquote><i>This bot downloads and leeches direct links, torrents, "
        "video streams and Telegram files straight back to Telegram.</i>\n\n"
        f"<i>Type /help{suffix} to see the available commands.</i>\n\n"
        f'<b>⌬ Powered by <a href="{OWNER_URL}">Tj Bots</a></b></blockquote>'
    )


def _short_guide(suffix):
    return block("Quick Guide", [
        f"<code>/leech{suffix}</code> link, or reply to a file or video",
        f"<code>/ytdlleech{suffix}</code> link for a video with quality choice",
        f"<code>/qbleech{suffix}</code> link for a magnet or torrent",
        f"<code>/status{suffix}</code> shows running tasks, <code>/c{suffix}_ID</code> cancels one",
        f"<code>/usetting{suffix}</code> opens your settings",
        f"Send <code>/leech{suffix}</code> alone to see all flags",
    ])


HELP_HEADER = (
    "㊂ <b><i>Help Guide Menu!</i></b>\n\n"
    "<b>NOTE: <i>Send a command alone to see all its options.</i></b>"
)


def help_page(page, suffix):
    def c(*names):
        return " or ".join(f"/{n}{suffix}" for n in names)

    if page == "basic":
        return (
            "⌬ <b><i>Basic Commands!</i></b>\n\n<blockquote>"
            "<b>Use Leech commands for upload to Telegram:</b>\n"
            f"<b>╭</b> {c('leech', 'l')}: Direct link, replied file or video to Telegram.\n"
            f"┠ {c('ytdlleech', 'yl')}: Video stream with quality buttons.\n"
            f"<b>╰</b> {c('qbleech', 'ql')}: Magnet or torrent link.\n\n"
            "<b>Cancel Tasks:</b>\n"
            f"<b>╭</b> /c{suffix}_ID: Cancel a task by its ID.\n"
            f"<b>╰</b> {c('cancelall', 'ca')}: Cancel all your tasks.</blockquote>"
        )
    if page == "users":
        return (
            "⌬ <b><i>Users Commands!</i></b>\n\n<blockquote>"
            "<b>Settings:</b>\n"
            f"<b>╭</b> {c('usetting', 'us')}: Open User Settings.\n"
            f"<b>╰</b> /t{suffix}: Reply to a photo to set it as your thumbnail.\n\n"
            "<b>Bot Stats:</b>\n"
            f"<b>╭</b> {c('status', 's')}: All the active tasks. Add <code>me</code> for yours only.\n"
            f"┠ {c('stats')}: Bot and server stats.\n"
            f"<b>╰</b> {c('ping')}: How long it takes to ping the bot.</blockquote>"
        )
    if page == "admin":
        return (
            "⌬ <b><i>Owner and Admin Commands!</i></b>\n\n<blockquote>"
            "<b>Bot Settings:</b>\n"
            f"<b>╭</b> {c('bsetting', 'bs')}: Open Bot Settings.\n"
            f"<b>╰</b> {c('restart')}: Restart the bot.\n\n"
            "<b>Authentication:</b>\n"
            f"<b>╭</b> {c('auth')}: Authorize a chat or a user.\n"
            f"┠ {c('unauth')}: Remove an authorization.\n"
            f"┠ {c('addadmin')}: Promote a user to admin.\n"
            f"<b>╰</b> {c('rmadmin')}: Demote an admin.\n\n"
            "<b>Logs:</b>\n"
            f"<b>╰</b> {c('log')}: Get the log file.</blockquote>"
        )
    return None


def full_help(suffix):
    """All pages in one message, for /help in places where buttons are not needed."""
    return "\n\n".join(help_page(p, suffix) for p in ("basic", "users", "admin"))


def help_menu(uid, back=True):
    rows = [
        [btn("Basic", f"bt_hg_basic_{uid}"), btn("Users", f"bt_hg_users_{uid}")],
        [btn("Owner & Admin", f"bt_hg_admin_{uid}")],
    ]
    last = []
    if back:
        last.append(btn("Back", f"bt_help_{uid}", "primary"))
    last.append(btn("Close", f"bt_close_{uid}", "danger"))
    rows.append(last)
    return markup(rows)


def load_basic_handlers():
    bot = ZxClient.bot
    suffix = ZxConfig.CMD_SUFFIX

    def _can_use(query, uid):
        return query.from_user.id == uid or is_admin(query.from_user.id)

    def _start_buttons(uid):
        return markup([
            [btn("Updates", url=ZxConfig.UPDATES_CHANNEL_URL or UPDATES_URL, style="primary"),
             btn("Group", url=ZxConfig.SUPPORT_GROUP_URL or GROUP_URL, style="primary")],
            [btn("Help", f"bt_help_{uid}", "primary"), btn("Close", f"bt_close_{uid}", "danger")],
        ])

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
            HELP_HEADER, reply_markup=help_menu(uid, back=False), disable_web_page_preview=True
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
            text, keyboard = _quick_guide(suffix), _start_buttons(uid)
        elif action == "help":
            text = _short_guide(suffix)
            keyboard = markup([[
                btn("Full Help", f"bt_full_{uid}", "primary"),
                btn("Back", f"bt_start_{uid}", "primary"),
                btn("Close", f"bt_close_{uid}", "danger"),
            ]])
        elif action == "full":
            text, keyboard = HELP_HEADER, help_menu(uid)
        elif action.startswith("hg_"):
            text = help_page(action[3:], suffix) or HELP_HEADER
            keyboard = markup([[btn("Back", f"bt_full_{uid}", "primary"), btn("Close", f"bt_close_{uid}", "danger")]])
        else:
            return await query.answer()
        await query.message.edit_text(text, reply_markup=keyboard, disable_web_page_preview=True)

    @bot.on_message(filters.command([f"ping{suffix}"]))
    async def ping_cmd(_, message):
        t1 = time()
        msg = await message.reply_text("<i>Pinging...</i>")
        ms = round((time() - t1) * 1000)
        uid = message.from_user.id if message.from_user else 0
        await msg.edit_text(
            f"⌬ <b>Pong!</b> <code>{ms} ms</code>",
            reply_markup=markup([[btn("Close", f"bt_close_{uid}", "danger")]]),
        )

    def _stats_keyboard(uid, home):
        if home:
            return markup([
                [btn("Bot Stats", f"sx_bot_{uid}", "primary"), btn("OS Stats", f"sx_os_{uid}", "primary")],
                [btn("Close", f"bt_close_{uid}", "danger")],
            ])
        return markup([[btn("Back", f"sx_home_{uid}", "primary"), btn("Close", f"bt_close_{uid}", "danger")]])

    @bot.on_message(filters.command([f"stats{suffix}"]))
    async def stats_cmd(_, message):
        if not message.from_user or not is_authorized(message):
            return await message.reply_text(denied())
        uid = message.from_user.id
        await message.reply_text(STATS_HOME, reply_markup=_stats_keyboard(uid, True))

    @bot.on_callback_query(filters.regex(r"^sx_"))
    async def stats_callback(_, query):
        view, uid = query.data[len("sx_"):].rsplit("_", 1)
        uid = int(uid)
        if not _can_use(query, uid):
            return await query.answer("This message belongs to another user.", show_alert=True)
        text = {"bot": render_bot_stats, "os": render_os_stats}.get(view, lambda: STATS_HOME)()
        try:
            await query.message.edit_text(text, reply_markup=_stats_keyboard(uid, view == "home"))
        except Exception:
            pass
        await query.answer()

    @bot.on_message(filters.command([f"status{suffix}", f"s{suffix}"]))
    async def status_cmd(_, message):
        if not message.from_user or not is_authorized(message):
            return await message.reply_text(denied())
        mine = len(message.command) > 1 and message.command[1].lower() == "me"
        text, keyboard = build_status_page(1, message.from_user.id if mine else None)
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

    @bot.on_callback_query(filters.regex(r"^st_(page|mine)_"))
    async def status_page_callback(_, query):
        page = int(query.data.rsplit("_", 1)[1])
        mine = query.data.startswith("st_mine_")
        text, keyboard = build_status_page(page, query.from_user.id if mine else None)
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
