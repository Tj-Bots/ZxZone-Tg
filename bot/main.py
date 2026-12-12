import asyncio
from uvloop import install

install()

from wzgram.types import (
    BotCommand,
    BotCommandScopeAllChatAdministrators,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllPrivateChats,
    BotCommandScopeDefault,
)
from bot import LOGGER
from bot.core.config_manager import ZxConfig
from bot.core.db_manager import DbManager
from bot.core.zx_client import ZxClient
from bot.helper.restart import send_restart_notice
from bot.modules.basic import load_basic_handlers
from bot.modules.direct_leech import load_leech_handlers
from bot.modules.advanced_leech import load_advanced_leech_handlers
from bot.modules.user_settings import load_usetting_handlers
from bot.modules.bot_settings import load_bsetting_handlers
from bot.modules.mediainfo import load_mediainfo_handlers

async def clear_stale_menu_commands():
    # Telegram keeps a separate list per scope and language, and these take
    # priority over the default list, so old alias entries can survive there.
    scopes = (
        BotCommandScopeDefault(),
        BotCommandScopeAllPrivateChats(),
        BotCommandScopeAllGroupChats(),
        BotCommandScopeAllChatAdministrators(),
    )
    for scope in scopes:
        for language_code in ("", "en"):
            # The default list without a language is overwritten by set_bot_commands.
            if isinstance(scope, BotCommandScopeDefault) and not language_code:
                continue
            try:
                await ZxClient.bot.delete_bot_commands(scope=scope, language_code=language_code)
            except Exception as e:
                LOGGER.warning(f"Could not clear old menu commands: {e}")

async def register_menu_commands():
    suffix = ZxConfig.CMD_SUFFIX
    commands = [
        BotCommand(f"start{suffix}", "Start the bot"),
        BotCommand(f"help{suffix}", "Show all commands"),
        BotCommand(f"status{suffix}", "Show running tasks"),
        BotCommand(f"stats{suffix}", "Show bot and server stats"),
        BotCommand(f"ping{suffix}", "Check the bot latency"),
        BotCommand(f"cancelall{suffix}", "Cancel all your tasks"),
        BotCommand(f"mediainfo{suffix}", "MediaInfo of a file or link"),
        BotCommand(f"leech{suffix}", "Leech a direct link"),
        BotCommand(f"ytdlleech{suffix}", "Leech a video with yt-dlp"),
        BotCommand(f"qbleech{suffix}", "Leech a torrent or magnet"),
        BotCommand(f"usetting{suffix}", "Open your settings"),
        BotCommand(f"bsetting{suffix}", "Open the bot settings"),
        BotCommand(f"auth{suffix}", "Authorize a user or chat"),
        BotCommand(f"unauth{suffix}", "Remove an authorization"),
        BotCommand(f"addadmin{suffix}", "Promote a user to admin"),
        BotCommand(f"rmadmin{suffix}", "Demote an admin"),
        BotCommand(f"log{suffix}", "Get the log file"),
        BotCommand(f"restart{suffix}", "Restart the bot"),
    ]
    await clear_stale_menu_commands()
    await ZxClient.bot.set_bot_commands(commands)
    LOGGER.info("Telegram Menu Commands updated!")

async def main():
    ZxConfig.load()
    DbManager.connect()
    DbManager.load_saved_bot_config()
    await ZxClient.start_clients()

    load_basic_handlers()
    load_leech_handlers()
    load_advanced_leech_handlers()
    load_usetting_handlers()
    load_bsetting_handlers()
    load_mediainfo_handlers()

    await register_menu_commands()
    await send_restart_notice(ZxClient.bot)
    LOGGER.info("ZxZone Engine is fully operational!")
    await asyncio.Event().wait()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        LOGGER.info("Shutting down ZxZone...")
