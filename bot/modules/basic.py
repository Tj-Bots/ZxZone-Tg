from time import time
from wzgram import filters
from wzgram.types import InlineKeyboardMarkup, InlineKeyboardButton
from bot import bot_start_time
from bot.core.config_manager import ZxConfig
from bot.core.zx_client import ZxClient
from bot.helper.ui import panel, notice, title, header, tree, SEP

def load_basic_handlers():
    bot = ZxClient.bot
    suffix = ZxConfig.CMD_SUFFIX

    @bot.on_message(filters.command([f"start{suffix}"]))
    async def start_cmd(_, message):
        buttons = []
        row = []
        if ZxConfig.UPDATES_CHANNEL_URL:
            row.append(InlineKeyboardButton("Updates", url=ZxConfig.UPDATES_CHANNEL_URL))
        if ZxConfig.SUPPORT_GROUP_URL:
            row.append(InlineKeyboardButton("Support", url=ZxConfig.SUPPORT_GROUP_URL))
        if row:
            buttons.append(row)

        user_mention = message.from_user.mention if message.from_user else "User"
        text = panel("ZxZone Cloud Engine", [
            ("User", user_mention),
            ("Status", "Online and operational"),
            ("Engine", "Direct | yt-dlp | qBittorrent"),
            ("Help", f"Send /help{suffix} for commands"),
        ])
        await message.reply_text(
            text,
            reply_markup=InlineKeyboardMarkup(buttons) if buttons else None,
            disable_web_page_preview=True,
        )

    @bot.on_message(filters.command([f"help{suffix}"]))
    async def help_cmd(_, message):
        text = (
            f"{title('ZxZone Command Guide')}\n"
            f"{SEP}\n"
            f"{header('General')}\n"
            + tree([
                (f"/start{suffix}", "Check bot status"),
                (f"/ping{suffix}", "Check server latency"),
            ])
            + f"\n{header('Leech')}\n"
            + tree([
                (f"/leech{suffix} (/l)", "Direct HTTP link or replied Telegram file"),
                (f"/ytdlleech{suffix} (/yt)", "Video with quality selection"),
                (f"/qbleech{suffix} (/ql)", "Torrent or magnet via qBittorrent"),
            ])
            + f"\n{header('Settings')}\n"
            + tree([
                (f"/usetting{suffix} (/us)", "User settings"),
                (f"/bsetting{suffix} (/bs)", "Owner settings"),
            ])
        )
        await message.reply_text(text)

    @bot.on_message(filters.command([f"ping{suffix}"]))
    async def ping_cmd(_, message):
        t1 = time()
        msg = await message.reply_text("Checking latency ...")
        t2 = time()
        ms = round((t2 - t1) * 1000, 2)
        text = panel("ZxZone System Ping", [
            ("Latency", f"<code>{ms} ms</code>"),
            ("Uptime", f"<code>{round(time() - bot_start_time)}s</code>"),
        ])
        await msg.edit_text(text)
