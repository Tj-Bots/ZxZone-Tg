"""Yt-dlp and qBittorrent leech handlers for ZxZone.

Only downloads streams/torrents the user is authorized to access. DRM-protected
streams are intentionally not decrypted or bypassed.
"""
import asyncio
import os
import re
import shutil
import time
import uuid
from pathlib import Path

import yt_dlp
from wzgram import filters
from wzgram.types import InlineKeyboardMarkup, InlineKeyboardButton

from bot import LOGGER
from bot.core.config_manager import ZxConfig
from bot.core.db_manager import DbManager
from bot.core.zx_client import ZxClient
from bot.helper.media_utils import is_video, is_audio, get_media_info, take_thumbnail, split_file, split_video_media
from bot.helper.utils import format_size, format_time, get_progress_bar
from bot.helper.security import is_authorized, check_storage_and_limit
from bot.modules.user_settings import THUMB_DIR
from bot.helper.qbt_manager import QBT
from bot.helper.status_ui import build_status_text, status_keyboard, render_task_text, user_label
from bot.helper.upload_utils import make_upload_reply_anchor, send_task_completed, safe_name, send_with_optional_reply
from bot.helper.fmt import note, denied, esc
from bot.helper.buttons import btn, markup
from bot.helper.leech_opts import final_name, caption as leech_caption, excluded, mediainfo_on, ytdlp_options
from bot.helper.mediainfo import mediainfo_link
from bot.helper.restart import TaskDict
from bot.helper.task_msgs import cancelled_text, failed_text

TASKS = TaskDict()
PENDING_YTDL = {}


def _buttons(gid):
    return status_keyboard(gid)


async def _status(
    task, *, file_name=None, pct=0, stage_status="Working",
    done_size="0 B", total_size="0 B", speed="0 B", eta="Calculating",
    engine_name=None,
):
    task["file_name"] = file_name or task.get("file_name") or "Preparing task"
    task["stage"] = stage_status
    task["pct"] = pct
    task["text"] = build_status_text(
        file_name=task["file_name"], pct=pct, stage_status=stage_status,
        done_size=done_size, total_size=total_size, speed=speed, eta=eta,
        engine_name=engine_name or task.get("engine_name", "Direct"),
        user_mention=task.get("user_mention", "User"), gid=task["gid"],
    )
    try:
        await task["message"].edit_text(task["text"], reply_markup=_buttons(task["gid"]))
    except Exception:
        pass


async def _auto_refresh(task):
    while not task.get("done"):
        await asyncio.sleep(10)
        if task.get("done"):
            break
        try:
            await task["message"].edit_text(render_task_text(task), reply_markup=_buttons(task["gid"]))
        except Exception:
            pass


def _clean_name(value, fallback):
    value = re.sub(r'[\\/*?:"<>|]', '_', value or '').strip().strip('.')
    return (value[:180] or fallback)



def _apply_leech_affixes(file_path, user_data):
    """Regex remname, prefix and suffix from /us, applied to the file on disk."""
    directory, filename = os.path.split(file_path)
    updated = _clean_name(final_name(filename, user_data), filename)
    destination = os.path.join(directory, updated)
    if destination != file_path:
        os.replace(file_path, destination)
    return destination

def _target_chat(message, user_data):
    dest = user_data.get("leech_dest", "Current Chat")
    if str(dest).lstrip('-').isdigit():
        return int(dest)
    if str(ZxConfig.EL_CHANNEL).lstrip('-').isdigit():
        return int(ZxConfig.EL_CHANNEL)
    return message.chat.id


async def _upload_result(task, file_path, start_time, mode):
    gid = task["gid"]
    message = task["source_message"]
    upload_source = task.get("upload_source_message") or message.reply_to_message or message
    uid = message.from_user.id if message.from_user else 0
    user_data = DbManager.get_user_data(uid)
    file_path = _apply_leech_affixes(file_path, user_data)
    uploader = ZxClient.user if (ZxConfig.USER_TRANSMISSION and ZxClient.user) else ZxClient.bot
    target = uid if (ZxConfig.BOT_PM and uid) else _target_chat(message, user_data)
    split_cap = ZxClient.MAX_SPLIT_SIZE if ZxClient.IS_PREMIUM_USER else 2_000_000_000
    split_size = min(int(user_data.get("split_size", ZxConfig.DEFAULT_SPLIT_SIZE)), split_cap)
    source_size = os.path.getsize(file_path)
    await _status(
        task, file_name=os.path.basename(file_path), pct=0, stage_status="Splitting",
        done_size="0 B", total_size=format_size(source_size), speed="0 B",
        eta="Calculating", engine_name=task["engine_name"],
    )
    split_started = time.time()
    split_last_update = [0.0]
    async def split_progress(current, total):
        now = time.time()
        if now - split_last_update[0] < 3 and current < total:
            return
        split_last_update[0] = now
        elapsed = max(0.01, now - split_started)
        speed = current / elapsed
        await _status(
            task, file_name=os.path.basename(file_path), pct=current * 100 / total if total else 0,
            stage_status="Splitting", done_size=format_size(current), total_size=format_size(total),
            speed=format_size(speed), eta="Calculating", engine_name=task["engine_name"],
        )
    as_media = user_data.get("upload_as_media", ZxConfig.UPLOAD_AS_MEDIA)
    if as_media and is_video(file_path) and source_size > split_size:
        parts = await split_video_media(file_path, split_size, split_progress)
    else:
        parts = await split_file(
            file_path, split_size, user_data.get("equal_splits", ZxConfig.EQUAL_PARTS), split_progress
        )
    upload_reply_id = await make_upload_reply_anchor(upload_source, uploader, target)
    thumb_file = os.path.join(THUMB_DIR, f"{uid}.jpg")
    custom_thumb = thumb_file if os.path.exists(thumb_file) else None
    file_buttons = None
    if mediainfo_on(user_data) and uploader is ZxClient.bot and parts:
        task["stage"] = "MediaInfo"
        link = await mediainfo_link(parts[0], os.path.basename(file_path))
        if link:
            file_buttons = markup([[btn("MediaInfo", url=link, style="primary")]])
    task.setdefault("uploaded_size", 0)
    task.setdefault("uploaded_names", [])
    # Keep one overall byte counter across all split parts of this source file.
    uploaded_before_file = 0
    overall_total = int(source_size)
    for idx, part in enumerate(parts, 1):
        if task.get("cancelled"):
            raise asyncio.CancelledError
        size = os.path.getsize(part)
        part_name = os.path.basename(part)
        user_mention = task["user_mention"]
        caption = leech_caption(part_name, size, user_data)
        last_progress = [time.monotonic(), 0]
        async def progress(current, total):
            if task.get("cancelled"):
                raise asyncio.CancelledError
            now = time.monotonic()
            if now - last_progress[0] >= 4:
                elapsed = max(0.01, now - last_progress[0])
                speed = max(0, current - last_progress[1]) / elapsed
                last_progress[:] = [now, current]
                overall_done = min(overall_total, uploaded_before_file + current)
                pct = overall_done * 100 / overall_total if overall_total else 0
                remaining = max(0, overall_total - overall_done)
                await _status(
                    task, file_name=os.path.basename(file_path), pct=pct,
                    stage_status="Uploading",
                    done_size=format_size(overall_done), total_size=format_size(overall_total),
                    speed=format_size(speed), eta=format_time(remaining / speed if speed else 0),
                    engine_name="Telegram",
                )
        if as_media and is_video(part):
            duration, width, height = await get_media_info(part)
            thumb = custom_thumb or await take_thumbnail(part, os.path.dirname(part), duration)
            await send_with_optional_reply(uploader, "send_video",
                chat_id=target, video=part, caption=caption, duration=duration,
                width=width, height=height, thumb=thumb,
                supports_streaming=True, progress=progress,
                reply_to_message_id=upload_reply_id,
                reply_markup=file_buttons,
            )
        elif as_media and is_audio(part):
            await send_with_optional_reply(uploader, "send_audio",
                chat_id=target, audio=part, caption=caption, progress=progress,
                reply_to_message_id=upload_reply_id,
                reply_markup=file_buttons,
            )
        else:
            await send_with_optional_reply(uploader, "send_document",
                chat_id=target, document=part, caption=caption,
                thumb=custom_thumb, progress=progress,
                reply_to_message_id=upload_reply_id,
                reply_markup=file_buttons,
            )
        task["uploaded_size"] += size
        task["uploaded_names"].append(part_name)


async def _run_ytdlp(task, url, quality, custom_name=None):
    gid = task["gid"]
    folder = task["folder"]
    os.makedirs(folder, exist_ok=True)
    started = time.time()
    task["engine_name"] = "yt-dlp"
    await _status(
        task, file_name=task["file_name"], pct=0, stage_status="Downloading",
        done_size="0 B", total_size="Unknown", speed="0 B", eta="Calculating",
        engine_name="yt-dlp",
    )
    loop = asyncio.get_running_loop()
    last_edit = [0.0]

    def hook(data):
        if task.get("cancelled"):
            raise yt_dlp.utils.DownloadError("Task cancelled by user")
        now = time.monotonic()
        if now - last_edit[0] < 3 and data.get("status") != "finished":
            return
        last_edit[0] = now
        downloaded = data.get("downloaded_bytes", 0) or 0
        total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
        speed = data.get("speed") or 0
        eta = data.get("eta") or 0
        filename = os.path.basename(data.get("filename") or task["file_name"])
        pct = downloaded * 100 / total if total else 0
        coro = _status(
            task, file_name=filename, pct=pct, stage_status="Downloading",
            done_size=format_size(downloaded),
            total_size=format_size(total) if total else "Unknown",
            speed=format_size(speed), eta=format_time(eta),
            engine_name="yt-dlp",
        )
        asyncio.run_coroutine_threadsafe(coro, loop)

    def download():
        uid = task["source_message"].from_user.id if task["source_message"].from_user else 0
        cookie_file = os.path.join("user_files", str(uid), "Cookies.txt")
        opts = {
            "format": quality,
            "outtmpl": os.path.join(folder, "%(title).150B.%(ext)s"),
            "merge_output_format": "mkv",
            "noplaylist": True,
            "progress_hooks": [hook],
            "quiet": True,
            "no_warnings": True,
            "continuedl": True,
        }
        opts.update(ytdlp_options(DbManager.get_user_data(uid)))
        shared_cookies = os.path.join("private_files", "Cookies.txt")
        if os.path.isfile(cookie_file):
            opts["cookiefile"] = cookie_file
        elif os.path.isfile(shared_cookies):
            opts["cookiefile"] = shared_cookies
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            return ydl.prepare_filename(info)

    path = await asyncio.to_thread(download)
    if task.get("cancelled"):
        raise asyncio.CancelledError
    if not os.path.exists(path):
        candidates = [str(p) for p in Path(folder).glob("*") if p.is_file()]
        if not candidates:
            raise RuntimeError("yt-dlp finished but no output file was found")
        path = max(candidates, key=os.path.getsize)
    if custom_name:
        new_path = os.path.join(folder, _clean_name(custom_name, os.path.basename(path)))
        if not os.path.splitext(new_path)[1]:
            new_path += os.path.splitext(path)[1]
        os.replace(path, new_path)
        path = new_path
    task["file_name"] = os.path.basename(path)
    ok, reason = check_storage_and_limit(os.path.getsize(path), ZxConfig.YTDLP_LIMIT)
    if not ok:
        raise RuntimeError(reason)
    await _upload_result(task, path, started, "Leech (yt-dlp)")


async def _run_qbt(task, magnet_or_url, custom_name=None):
    """Acquire the on-demand daemon, run the task, always release (auto-stops when idle)."""
    client = await QBT.acquire()
    try:
        await _run_qbt_inner(task, client, magnet_or_url, custom_name)
    finally:
        await QBT.release()


async def _run_qbt_inner(task, client, magnet_or_url, custom_name=None):
    gid = task["gid"]
    folder = task["folder"]
    os.makedirs(folder, exist_ok=True)
    started = time.time()
    task["engine_name"] = "qBittorrent"
    await _status(
        task, file_name=task["file_name"], pct=0, stage_status="Connecting to qBittorrent",
        done_size="0 B", total_size="Unknown", speed="0 B", eta="Calculating",
        engine_name="qBittorrent",
    )
    if task.get("cancelled"):
        raise asyncio.CancelledError
    before = {t.hash for t in await asyncio.to_thread(client.torrents_info)}
    await asyncio.to_thread(
        client.torrents_add, urls=magnet_or_url,
        save_path=os.path.abspath(folder), is_paused=False,
    )
    torrent = None
    for _ in range(40):
        if task.get("cancelled"):
            raise asyncio.CancelledError
        torrents = await asyncio.to_thread(client.torrents_info)
        added = [t for t in torrents if t.hash not in before]
        if added:
            torrent = added[0]
            break
        await asyncio.sleep(0.5)
    if not torrent:
        raise RuntimeError("qBittorrent did not register the torrent")
    task["torrent_hash"] = torrent.hash
    while True:
        if task.get("cancelled"):
            try:
                await asyncio.to_thread(client.torrents_delete, torrent_hashes=torrent.hash, delete_files=True)
            except Exception:
                pass
            raise asyncio.CancelledError
        info = await asyncio.to_thread(client.torrents_info, torrent_hashes=torrent.hash)
        if not info:
            raise RuntimeError("Torrent disappeared from qBittorrent")
        t = info[0]
        pct = float(t.progress) * 100
        state = str(t.state)
        total = int(t.size or 0)
        downloaded = int(t.downloaded or 0)
        speed = int(t.dlspeed or 0)
        eta = int(t.eta) if t.eta is not None and t.eta >= 0 else 0
        task["file_name"] = t.name
        task["seeders"] = int(getattr(t, "num_seeds", 0) or 0)
        task["leechers"] = int(getattr(t, "num_leechs", 0) or 0)
        await _status(
            task, file_name=t.name, pct=pct, stage_status=f"Downloading ({state})",
            done_size=format_size(downloaded), total_size=format_size(total),
            speed=format_size(speed), eta=format_time(eta),
            engine_name="qBittorrent",
        )
        if pct >= 99.99 and getattr(t, "amount_left", 0) == 0:
            break
        if state in ("error", "missingFiles"):
            raise RuntimeError(f"qBittorrent state: {state}")
        await asyncio.sleep(5)
    if custom_name:
        content = t.content_path
        if os.path.isfile(content):
            dest = os.path.join(folder, _clean_name(custom_name, os.path.basename(content)))
            os.replace(content, dest)
            content = dest
    else:
        content = t.content_path
    files = []
    if os.path.isfile(content):
        files = [content]
    elif os.path.isdir(content):
        files = [str(p) for p in Path(content).rglob("*") if p.is_file()]
    if not files:
        raise RuntimeError("Torrent completed but no downloaded files were found")
    await asyncio.to_thread(client.torrents_delete, torrent_hashes=torrent.hash, delete_files=False)
    owner = task["source_message"].from_user
    user_data = DbManager.get_user_data(owner.id if owner else 0)
    kept = [p for p in files if not excluded(os.path.basename(p), user_data)]
    if files and not kept:
        raise RuntimeError("Every file has an extension excluded in your settings")
    for path in kept:
        if task.get("cancelled"):
            raise asyncio.CancelledError
        task["file_name"] = os.path.basename(path)
        await _upload_result(task, path, started, "Leech (qBittorrent)")


async def _start_task(message, kind, source, quality=None, custom_name=None):
    gid = f"zx{uuid.uuid4().hex[:7]}"
    folder = os.path.abspath(os.path.join("downloads", gid))
    user = message.from_user
    user_mention = user.mention if user else "User"
    initial_name = custom_name or ("M3U8 stream" if kind == "yt-dlp" else "Torrent")
    engine = "yt-dlp" if kind == "yt-dlp" else "qBittorrent"
    task = {
        "gid": gid, "folder": folder, "message": None, "source_message": message,
        "text": "", "cancelled": False, "done": False, "runner": asyncio.current_task(),
        "file_name": initial_name, "user_mention": user_mention,
        "engine_name": engine, "mode_engine": engine, "stage": "Initializing",
        "user_label": user_label(user),
        "uploaded_size": 0, "uploaded_names": [], "started_at": time.time(),
        "upload_source_message": message.reply_to_message or message,
    }
    TASKS[gid] = task
    initial_text = build_status_text(
        file_name=initial_name, pct=0, stage_status=f"Initializing {kind}",
        done_size="0 B", total_size="Unknown", speed="0 B", eta="Calculating",
        engine_name=engine, user_mention=user_mention, gid=gid,
    )
    task["text"] = initial_text
    status_msg = await message.reply_text(initial_text, reply_markup=_buttons(gid))
    task["message"] = status_msg
    refresher = asyncio.create_task(_auto_refresh(task))
    try:
        if kind == "yt-dlp":
            await _run_ytdlp(task, source, quality, custom_name)
        else:
            await _run_qbt(task, source, custom_name)
        try:
            await status_msg.delete()
        except Exception:
            pass
        uploaded_names = task.get("uploaded_names", [])
        completed_name = uploaded_names[0] if uploaded_names else task.get("file_name", initial_name)
        if len(uploaded_names) > 1:
            completed_name += f" (+{len(uploaded_names) - 1} files)"
        await send_task_completed(
            message, file_name=completed_name, total_size=task.get("uploaded_size", 0),
            mode="yt-dlp" if kind == "yt-dlp" else "qBittorrent",
            started=task.get("started_at", time.time()), user_mention=user_mention,
            files=max(1, len(uploaded_names)),
        )
    except asyncio.CancelledError:
        task["cancelled"] = True
        try:
            await status_msg.delete()
        except Exception:
            pass
        if not task.get("cancel_notified"):
            await message.reply_text(
                cancelled_text(task.get("file_name", initial_name), gid, user_mention, task.get("stage", ""), engine, task.get("started_at"))
            )
    except Exception as exc:
        if task.get("cancelled"):
            try:
                await status_msg.delete()
            except Exception:
                pass
            if not task.get("cancel_notified"):
                await message.reply_text(
                    cancelled_text(task.get("file_name", initial_name), gid, user_mention, task.get("stage", ""), engine, task.get("started_at"))
                )
        else:
            LOGGER.exception("Advanced leech failed")
            try:
                await status_msg.edit_text(
                    failed_text(task.get("file_name", initial_name), task.get("stage"), str(exc), user_mention, engine, task.get("started_at"))
                )
            except Exception:
                pass
    finally:
        task["done"] = True
        refresher.cancel()
        TASKS.pop(gid, None)
        if os.path.isdir(folder):
            shutil.rmtree(folder, ignore_errors=True)


def load_advanced_leech_handlers():
    bot = ZxClient.bot
    suffix = ZxConfig.CMD_SUFFIX

    @bot.on_message(filters.command([f"ytdlleech{suffix}", f"yl{suffix}"]))
    async def ytdl_command(_, message):
        if not is_authorized(message):
            return await message.reply_text(denied())
        if ZxConfig.DISABLE_LEECH or ZxConfig.DISABLE_YTDLP:
            return await message.reply_text("yt-dlp leech is disabled by the owner.")
        args = message.text.split(maxsplit=1)
        if len(args) < 2 and message.reply_to_message:
            replied = message.reply_to_message.text or message.reply_to_message.caption or ""
            found = re.search(r"https?://\S+", replied)
            if found:
                args = [message.text, found.group(0).rstrip(")]>.,")]
        if len(args) < 2:
            return await message.reply_text(note("YT-DLP Usage", f"<code>/ytdlleech{suffix} M3U8_URL [-n filename.mkv]</code>"))
        raw = args[1].strip()
        custom = None
        match = re.search(r"\s+-n\s+(.+)$", raw)
        if match:
            custom = match.group(1).strip()
            raw = raw[:match.start()].strip()
        if not raw.startswith(("http://", "https://")):
            return await message.reply_text("Send a valid HTTP or HTTPS link.")
        try:
            info = await asyncio.to_thread(lambda: yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}).extract_info(raw, download=False))
            formats = info.get("formats") or []
            heights = sorted({int(f.get("height")) for f in formats if f.get("height")}, reverse=True)
            if not heights:
                heights = [0]
            token = uuid.uuid4().hex[:8]
            PENDING_YTDL[token] = (message, raw, custom, time.time())
            rows = []
            for h in heights[:8]:
                label = f"{h}p" if h else "Best available"
                fmt = f"bestvideo[height<={h}]+bestaudio/best[height<={h}]" if h else "best"
                rows.append([InlineKeyboardButton(label, callback_data=f"adv_quality_{token}_{h}")])
            await message.reply_text(note("YT-DLP", f"<code>{esc(info.get('title','M3U8 stream')[:100])}</code>") + "\n<i>Select a quality:</i>",
                                     reply_markup=InlineKeyboardMarkup(rows))
        except Exception as exc:
            await message.reply_text(note("YT-DLP Error", esc(str(exc)[:500])))

    @bot.on_callback_query(filters.regex(r"^adv_quality_"))
    async def quality_callback(_, query):
        bits = query.data.split("_")
        token, height = bits[2], int(bits[3])
        pending = PENDING_YTDL.pop(token, None)
        if not pending:
            return await query.answer("Selection expired. Send the command again.", show_alert=True)
        source_message, url, custom, created = pending
        if time.time() - created > 600:
            return await query.answer("Selection expired", show_alert=True)
        quality = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]" if height else "best"
        await query.answer(f"Starting {height or 'best'} quality")
        try:
            await query.message.edit_text(note("YT-DLP", f"{height or 'Best available'} quality selected.\n✓ Starting task"))
        except Exception:
            pass
        asyncio.create_task(_start_task(source_message, "yt-dlp", url, quality, custom))

    @bot.on_message(filters.command([f"qbleech{suffix}", f"ql{suffix}"]))
    async def qb_command(_, message):
        if not is_authorized(message):
            return await message.reply_text(denied())
        if ZxConfig.DISABLE_LEECH or ZxConfig.DISABLE_TORRENTS:
            return await message.reply_text("Torrent leech is disabled by the owner.")
        args = message.text.split(maxsplit=1)
        if len(args) < 2 and message.reply_to_message:
            replied = message.reply_to_message.text or message.reply_to_message.caption or ""
            found = re.search(r"(?:magnet:\?\S+|https?://\S+)", replied)
            if found:
                args = [message.text, found.group(0).rstrip(")]>.,")]
        if len(args) < 2:
            return await message.reply_text(note("Torrent Usage", f"<code>/qbleech{suffix} MAGNET_OR_TORRENT_URL [-n filename]</code>"))
        raw = args[1].strip()
        custom = None
        match = re.search(r"\s+-n\s+(.+)$", raw)
        if match:
            custom = match.group(1).strip()
            raw = raw[:match.start()].strip()
        if not (raw.startswith("magnet:?") or raw.startswith("http://") or raw.startswith("https://")):
            return await message.reply_text("Send a valid magnet or torrent link.")
        asyncio.create_task(_start_task(message, "qBittorrent", raw, custom_name=custom))
