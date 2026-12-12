"""/mediainfo: MediaInfo of a replied file or a download link, as a Telegraph page."""
import os
import re
import shutil
import tempfile
from urllib.parse import unquote, urlparse

import aiohttp
from wzgram import filters

from bot.core.config_manager import ZxConfig
from bot.core.zx_client import ZxClient
from bot.helper.buttons import btn, markup
from bot.helper.fmt import denied, esc
from bot.helper.mediainfo import mediainfo_link, run_mediainfo
from bot.helper.security import is_authorized

MEDIA_KEYS = ("document", "video", "audio", "animation", "voice", "video_note")
HEAD_BYTES = 5 * 1024 * 1024


def _close(uid):
    return markup([[btn("Close", f"bt_close_{uid}", "danger")]])


async def _telegram_head(message, dest):
    """The first few MB of a Telegram file: enough for mediainfo."""
    written = 0
    with open(dest, "wb") as handle:
        async for chunk in ZxClient.bot.stream_media(message, limit=HEAD_BYTES // (1024 * 1024)):
            handle.write(chunk)
            written += len(chunk)
            if written >= HEAD_BYTES:
                break


async def _link_head(link, dest):
    headers = {"User-Agent": "Mozilla/5.0", "Range": f"bytes=0-{HEAD_BYTES}"}
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(link, headers=headers) as resp:
            if resp.status >= 400:
                raise RuntimeError(f"HTTP {resp.status}")
            with open(dest, "wb") as handle:
                written = 0
                async for chunk in resp.content.iter_chunked(256 * 1024):
                    handle.write(chunk)
                    written += len(chunk)
                    if written >= HEAD_BYTES:
                        break


def load_mediainfo_handlers():
    bot = ZxClient.bot
    suffix = ZxConfig.CMD_SUFFIX

    @bot.on_message(filters.command([f"mediainfo{suffix}", f"mi{suffix}"]))
    async def mediainfo_cmd(_, message):
        if not message.from_user or not is_authorized(message):
            return await message.reply_text(denied())
        uid = message.from_user.id
        parts = (message.text or message.caption or "").split(maxsplit=1)
        link = parts[1].strip() if len(parts) > 1 else ""
        reply = message.reply_to_message
        source = None
        for candidate in (message, reply):
            if candidate is not None and any(getattr(candidate, k, None) for k in MEDIA_KEYS):
                source = candidate
                break
        if not link and source is None and reply is not None:
            found = re.search(r"https?://\S+", reply.text or reply.caption or "")
            link = found.group(0) if found else ""
        if link and not link.startswith(("http://", "https://")):
            link = ""
        if not link and source is None:
            return await message.reply_text(
                "㊂ <b><u>MediaInfo Usage :</u></b>\n\n"
                f"<blockquote><b>╭</b> <code>/mediainfo{suffix} [download link]</code>\n"
                f"<b>╰</b> Reply to a file or a link with <code>/mediainfo{suffix}</code></blockquote>",
                reply_markup=_close(uid),
            )

        wait = await message.reply_text("<i>Generating MediaInfo...</i>")
        folder = tempfile.mkdtemp(prefix="mediainfo_")
        try:
            if source is not None and not link:
                media = next(getattr(source, k) for k in MEDIA_KEYS if getattr(source, k, None))
                name = getattr(media, "file_name", None) or "Media_File"
                dest = os.path.join(folder, "sample_media" + os.path.splitext(name)[1])
                await _telegram_head(source, dest)
            else:
                name = unquote(os.path.basename(urlparse(link).path)) or "Media_File"
                dest = os.path.join(folder, "sample_media")
                await _link_head(link, dest)
        except Exception as error:
            shutil.rmtree(folder, ignore_errors=True)
            return await wait.edit_text(
                f"✘ <b>Failed to read the file:</b> <code>{esc(str(error)[:300])}</code>", reply_markup=_close(uid)
            )
        try:
            page = await mediainfo_link(dest, name)
            if not page:
                text = await run_mediainfo(dest)
                return await wait.edit_text(
                    f"<b>MediaInfo Output:</b>\n<pre>{esc(text[:3000])}</pre>", reply_markup=_close(uid)
                )
            await wait.edit_text(
                f"㊂ <b><u>MediaInfo :</u></b>\n\n<blockquote>➲ <b>Name :</b> <code>{esc(name)}</code></blockquote>",
                reply_markup=markup([[btn("MediaInfo", url=page, style="primary"),
                                      btn("Close", f"bt_close_{uid}", "danger")]]),
            )
        finally:
            shutil.rmtree(folder, ignore_errors=True)
