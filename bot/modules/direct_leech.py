import os
import re
import time
import uuid
import shutil
import asyncio
import aiohttp
import psutil
from urllib.parse import unquote
from wzgram import filters
from wzgram.types import InlineKeyboardMarkup, InlineKeyboardButton
from bot import LOGGER
from bot.core.config_manager import ZxConfig
from bot.core.db_manager import DbManager
from bot.core.zx_client import ZxClient
from bot.helper.utils import format_size, format_time, get_progress_bar
from bot.helper.security import is_authorized, is_admin, check_storage_and_limit
from bot.helper.media_utils import is_video, is_audio, get_media_info, take_thumbnail, split_file, split_video_media
from bot.modules.user_settings import THUMB_DIR
from bot.helper.status_ui import build_status_text, render_task_text, find_task, user_label, task_owner_id, all_tasks
from bot.helper.upload_utils import make_upload_reply_anchor, send_task_completed, safe_name, send_with_optional_reply
from bot.helper.qbt_manager import QBT
from bot.helper.fmt import block, note, kv, notice, denied, esc, ok
from bot.helper.buttons import btn, markup
from bot.helper.restart import TaskDict
from bot.helper.leech_flags import parse_flags, FLAGS_HELP
from bot.helper.leech_opts import final_name, caption as leech_caption, mediainfo_on
from bot.helper.mediainfo import mediainfo_link
from bot.helper.buttons import btn as make_btn, markup as make_markup
from bot.helper.fmt import tree as tree_flags
from bot.helper.task_msgs import cancelled_text, failed_text

ACTIVE_TASKS = TaskDict()
MEDIA_KEYS = ("document", "video", "audio", "animation", "voice", "video_note")

async def _auto_refresh_status(gid: str, status_msg):
    """Refresh the visible status every 10 seconds, even between progress hooks."""
    while gid in ACTIVE_TASKS:
        await asyncio.sleep(10)
        task = ACTIVE_TASKS.get(gid)
        if not task or task.get("cancelled"):
            return
        try:
            await status_msg.edit_text(render_task_text(task), reply_markup=get_status_buttons(gid))
        except Exception:
            pass


def sanitize_filename(name: str, fallback: str) -> str:
    name = re.sub(r'[\\/*?:"<>|]', "_", name).strip()
    if not name:
        return fallback
    if len(name) > 100:
        base, ext = os.path.splitext(name)
        name = base[:90] + ext[:10]
    return name

def apply_user_affixes(name: str, user_data: dict) -> str:
    """Regex remname, prefix and suffix from /us."""
    return final_name(name, user_data)


def get_status_buttons(gid: str) -> InlineKeyboardMarkup:
    from bot.helper.status_ui import status_keyboard
    return status_keyboard(gid)


async def _cancel_shared_task(gid, reply_target=None, edit_message=None):
    """Cancel a task registered by either direct_leech or advanced_leech."""
    task = ACTIVE_TASKS.get(gid)
    owner = "direct"
    if task is None:
        from bot.modules import advanced_leech
        task = advanced_leech.TASKS.get(gid)
        owner = "advanced_leech"
    if not task:
        return False

    task["cancelled"] = True
    task["cancel_notified"] = True
    task["stage_before"] = task.get("stage", "")
    task["stage"] = "Cancelled"

    status_msg = task.get("status_msg") or task.get("message")
    source = task.get("source_message") or task.get("origin_message")
    file_name = task.get("file_name") or task.get("name") or "Preparing task"
    user_mention = task.get("user_mention")
    if not user_mention:
        user = getattr(source, "from_user", None)
        user_mention = user.mention if user else "User"

    if owner == "advanced_leech":
        from bot.modules import advanced_leech
        torrent_hash = task.get("torrent_hash")
        qbt_client = QBT.client
        if torrent_hash and qbt_client:
            try:
                await asyncio.to_thread(
                    qbt_client.torrents_delete,
                    torrent_hashes=torrent_hash,
                    delete_files=True,
                )
            except Exception:
                pass

    process = task.get("process")
    if process and getattr(process, "returncode", None) is None:
        try:
            process.terminate()
        except Exception:
            pass

    runner = task.get("runner")
    if runner and runner is not asyncio.current_task() and not runner.done():
        runner.cancel()

    if status_msg:
        try:
            await status_msg.delete()
        except Exception:
            pass

    confirmation = cancelled_text(file_name, gid, user_mention, task.get("stage_before", ""), task.get("mode_engine", "Direct"), task.get("started_at"))
    if edit_message:
        try:
            await edit_message.edit_text(confirmation)
            return True
        except Exception:
            pass
    target = reply_target or source
    if target:
        try:
            await target.reply_text(confirmation)
        except Exception:
            pass
    return True


def load_leech_handlers():
    bot = ZxClient.bot
    suffix = ZxConfig.CMD_SUFFIX

    @bot.on_callback_query(filters.regex(r"^zx_refresh_"))
    async def refresh_callback(_, query):
        gid = query.data.replace("zx_refresh_", "", 1)
        task = find_task(gid)
        if not task:
            return await query.answer("Task already finished or cancelled.", show_alert=True)
        try:
            await query.message.edit_text(render_task_text(task), reply_markup=get_status_buttons(gid))
        except Exception:
            pass
        await query.answer("Refreshed")

    def _can_cancel(user_id, task):
        return user_id == task_owner_id(task) or is_admin(user_id)

    @bot.on_message(filters.regex(rf"^/c(?:ancel)?{re.escape(suffix)}_([a-zA-Z0-9]+)"))
    async def cancel_gid_cmd(_, message):
        gid = message.matches[0].group(1)
        task = find_task(gid)
        if not task:
            return await message.reply_text(f"GID: <code>{esc(gid)}</code> Not Found.")
        if not message.from_user or not _can_cancel(message.from_user.id, task):
            return await message.reply_text("This task is not for you!")
        await message.reply_text(
            f"{task.get('user_label') or 'User'}\n<b>Cancel this task?</b>\n<code>{esc(task.get('file_name') or 'Task')}</code>",
            reply_to_message_id=message.id,
            reply_markup=markup([[
                btn("✓ Yes, Cancel", f"zx_cyes_{gid}", "danger"),
                btn("✘ No", f"zx_cno_{gid}", "primary"),
            ]]),
        )

    @bot.on_callback_query(filters.regex(r"^zx_c(yes|no)_"))
    async def cancel_confirm_callback(_, query):
        _, kind, gid = query.data.split("_", 2)
        task = find_task(gid)
        if task and not _can_cancel(query.from_user.id, task):
            return await query.answer("Only the task owner or an admin can do this.", show_alert=True)
        command_message = query.message.reply_to_message
        if kind == "no" or not task:
            await query.answer("Task kept." if kind == "no" else "Task already finished.")
            try:
                await query.message.delete()
            except Exception:
                pass
        else:
            await _cancel_shared_task(gid, edit_message=query.message)
            await query.answer("Task cancelled.")
        if command_message:
            try:
                await command_message.delete()
            except Exception:
                pass

    def _own_tasks(user_id):
        return [t for t in all_tasks() if task_owner_id(t) == user_id]

    @bot.on_message(filters.command([f"cancelall{suffix}", f"ca{suffix}"]))
    async def cancel_all_cmd(_, message):
        if not message.from_user:
            return
        tasks = _own_tasks(message.from_user.id)
        if not tasks:
            return await message.reply_text("You have no running tasks.")
        uid = message.from_user.id
        await message.reply_text(
            f"<b>Cancel all your tasks?</b>\nTasks: <b>{len(tasks)}</b>",
            reply_to_message_id=message.id,
            reply_markup=markup([[
                btn("✓ Yes, Cancel", f"zx_caall_yes_{uid}", "danger"),
                btn("✘ No", f"zx_caall_no_{uid}", "primary"),
            ]]),
        )

    @bot.on_callback_query(filters.regex(r"^zx_caall_"))
    async def cancel_all_callback(_, query):
        _, _, kind, uid = query.data.split("_")
        uid = int(uid)
        if query.from_user.id != uid and not is_admin(query.from_user.id):
            return await query.answer("Only the task owner or an admin can do this.", show_alert=True)
        command_message = query.message.reply_to_message
        if kind == "yes":
            count = 0
            for task in _own_tasks(uid):
                if await _cancel_shared_task(task["gid"]):
                    count += 1
            await query.message.edit_text(ok(f"Tasks Cancelled: {count}"))
            await query.answer("Tasks cancelled.")
        else:
            await query.answer("Tasks kept.")
            try:
                await query.message.delete()
            except Exception:
                pass
        if command_message:
            try:
                await command_message.delete()
            except Exception:
                pass

    @bot.on_message(filters.command([f"leech{suffix}", f"l{suffix}"]))
    async def leech_cmd(_, message):
        if not is_authorized(message):
            return await message.reply_text(denied())

        if ZxConfig.DISABLE_LEECH:
            return await message.reply_text(
                "Leech is disabled by the owner."
            )

        uid = message.from_user.id if message.from_user else 0
        user_mention = message.from_user.mention if message.from_user else "User"
        user_data = DbManager.get_user_data(uid)

        command_text = message.text or message.caption or ""
        parts = command_text.split(maxsplit=1)
        try:
            args, flags = parse_flags(parts[1] if len(parts) > 1 else "")
        except ValueError as error:
            return await message.reply_text(esc(str(error)))
        custom_name = flags.get("n")
        reply_source = message.reply_to_message
        telegram_source = None
        url = args
        file_name = None
        own_media = any(getattr(message, key, None) for key in MEDIA_KEYS)
        if not url:
            if own_media:
                telegram_source = message
            elif reply_source:
                reply_body = reply_source.text or reply_source.caption or ""
                url_match = re.search(r"https?://\S+", reply_body)
                if url_match:
                    url = url_match.group(0).rstrip(")]>.,")
                elif any(getattr(reply_source, key, None) for key in MEDIA_KEYS):
                    telegram_source = reply_source
        if telegram_source is not None:
            media = next(getattr(telegram_source, key) for key in MEDIA_KEYS if getattr(telegram_source, key, None))
            suggested = getattr(media, "file_name", None) or getattr(media, "file_unique_id", None) or f"telegram_file_{message.id}"
            file_name = sanitize_filename(suggested, f"zx_file_{message.id}")
        if not url and telegram_source is None:
            rows = [f"<code>/leech{suffix} https://link.com</code>",
                    f"Reply to a file or video with <code>/leech{suffix}</code>"]
            flag_rows = [f"<code>{flag}</code> : {text}" for flag, text in FLAGS_HELP]
            return await message.reply_text(
                note("Leech Command Usage", "\n".join(rows))
                + "\n<i>Flags you can add:</i>\n" + tree_flags(flag_rows)
            )

        if telegram_source is None and not url.startswith(("http://", "https://")):
            return await message.reply_text(
                "Send a valid HTTP or HTTPS link."
            )

        gid = f"zx{uuid.uuid4().hex[:6]}"
        raw_url_name = unquote(url.split("/")[-1].split("?")[0])
        if telegram_source:
            file_name = sanitize_filename(custom_name or file_name, f"zx_file_{gid}")
        else:
            file_name = sanitize_filename(custom_name or raw_url_name, f"zx_file_{gid}")
        start_time = time.time()
        dl_dir = os.path.abspath(os.path.join("downloads", gid))
        os.makedirs(dl_dir, exist_ok=True)

        ACTIVE_TASKS[gid] = {
            "gid": gid, "cancelled": False, "last_text": "", "runner": asyncio.current_task(),
            "file_name": file_name, "user_mention": user_mention, "engine_name": "Direct",
            "mode_engine": "Direct", "started_at": time.time(), "user_label": user_label(message.from_user),
            "stage": "Initializing", "status_msg": None, "source_message": message,
            "pct": 0, "done_size": "0 B", "total_size": "0 B", "speed": "0 B", "eta": "00s",
        }
        init_text = build_status_text(
            file_name=file_name, pct=0, stage_status="Initializing",
            done_size="0 B", total_size="0 B", speed="0 B", eta="0s",
            engine_name="Direct", user_mention=user_mention, gid=gid,
        )
        ACTIVE_TASKS[gid]["last_text"] = init_text
        status_msg = await message.reply_text(init_text, reply_markup=get_status_buttons(gid))
        ACTIVE_TASKS[gid]["status_msg"] = status_msg
        auto_refresh_task = asyncio.create_task(_auto_refresh_status(gid, status_msg))

        try:
            if telegram_source:
                if custom_name:
                    file_name = sanitize_filename(custom_name, file_name)
                file_name = apply_user_affixes(file_name, user_data)
                file_path = os.path.join(dl_dir, file_name)
                tg_last = [0.0]

                async def tg_progress(current, total):
                    now = time.time()
                    if now - tg_last[0] < ZxConfig.STATUS_REFRESH_SEC and current < total:
                        return
                    tg_last[0] = now
                    elapsed = max(0.01, now - start_time)
                    speed = current / elapsed
                    status_text = build_status_text(
                        file_name=file_name, pct=(current * 100 / total) if total else 0,
                        stage_status="Downloading", done_size=format_size(current),
                        total_size=format_size(total), speed=format_size(speed),
                        eta=format_time((total - current) / speed) if speed and total else "0s",
                        engine_name="Telegram", user_mention=user_mention, gid=gid,
                    )
                    try:
                        await status_msg.edit_text(status_text, reply_markup=get_status_buttons(gid))
                    except Exception:
                        pass

                # Pyrogram resolves relative paths against the folder of the main script
                # (bot/), so always pass an absolute path and trust the returned one.
                saved = await telegram_source.download(file_name=file_path, progress=tg_progress)
                if saved:
                    file_path = str(saved)
                if not os.path.isfile(file_path):
                    raise Exception("Telegram file could not be downloaded")
                total_size = os.path.getsize(file_path)
                ok, reason = check_storage_and_limit(total_size, ZxConfig.DIRECT_LIMIT)
                if not ok:
                    raise Exception(reason)
                ACTIVE_TASKS[gid]["file_name"] = file_name
                ACTIVE_TASKS[gid]["stage"] = "Downloaded"
            else:
                async with aiohttp.ClientSession() as session:
                    async with session.get(url) as resp:
                        if resp.status != 200:
                            raise Exception(f"HTTP Error {resp.status}")

                        if not custom_name:
                            cd = resp.headers.get("Content-Disposition", "")
                            if "filename=" in cd:
                                match = re.findall(r'filename\*?=(?:UTF-8\'\')?["\']?([^"\';]+)', cd, flags=re.IGNORECASE)
                                if match:
                                    file_name = sanitize_filename(unquote(match[0]), file_name)

                        total_size = int(resp.headers.get("Content-Length", 0))
                        ok, reason = check_storage_and_limit(total_size, ZxConfig.DIRECT_LIMIT)
                        if not ok:
                            raise Exception(reason)

                        file_name = apply_user_affixes(file_name, user_data)
                        ACTIVE_TASKS[gid]["file_name"] = file_name
                        file_path = os.path.join(dl_dir, file_name)
                        downloaded = 0
                        last_update = time.time()

                        with open(file_path, "wb") as f:
                            async for chunk in resp.content.iter_chunked(1024 * 512):
                                if ACTIVE_TASKS.get(gid, {}).get("cancelled"):
                                    raise asyncio.CancelledError("Stopped during Downloading")

                                f.write(chunk)
                                downloaded += len(chunk)

                                now = time.time()
                                if now - last_update >= ZxConfig.STATUS_REFRESH_SEC:
                                    elapsed = now - start_time
                                    speed = downloaded / elapsed if elapsed > 0 else 0
                                    pct = (downloaded / total_size * 100) if total_size > 0 else 0
                                    eta = ((total_size - downloaded) / speed) if (total_size > 0 and speed > 0) else 0

                                    status_text = build_status_text(
                                        file_name=file_name, pct=pct, stage_status="Downloading",
                                        done_size=format_size(downloaded), total_size=format_size(total_size),
                                        speed=format_size(speed), eta=format_time(eta), engine_name="Direct",
                                        user_mention=user_mention, gid=gid,
                                    )
                                    ACTIVE_TASKS[gid].update(
                                        pct=pct, stage="Downloading", done_size=format_size(downloaded),
                                        total_size=format_size(total_size), speed=format_size(speed), eta=format_time(eta),
                                        last_text=status_text,
                                    )
                                    try:
                                        await status_msg.edit_text(status_text, reply_markup=get_status_buttons(gid))
                                    except Exception:
                                        pass
                                    last_update = now

            # Split handling
            safe_bot_limit = 2097152000
            max_allowed = ZxClient.MAX_SPLIT_SIZE if ZxClient.IS_PREMIUM_USER else safe_bot_limit
            user_split = flags.get("sp") or user_data.get("split_size", ZxConfig.DEFAULT_SPLIT_SIZE)
            split_limit = min(user_split, max_allowed)
            equal_splits = user_data.get("equal_splits", ZxConfig.EQUAL_PARTS)

            as_media = user_data.get("upload_as_media", ZxConfig.UPLOAD_AS_MEDIA)
            if flags.get("d"):
                as_media = False
            elif flags.get("med"):
                as_media = True
            split_status = "Splitting video for Telegram" if as_media and is_video(file_path) else "Splitting file"
            ACTIVE_TASKS[gid]["last_text"] = build_status_text(
                file_name=file_name, pct=0, stage_status=split_status,
                done_size="0 B", total_size=format_size(os.path.getsize(file_path)),
                speed="0 B", eta="Calculating", engine_name="Direct",
                user_mention=user_mention, gid=gid,
            )
            ACTIVE_TASKS[gid]["stage"] = "Splitting"
            await status_msg.edit_text(ACTIVE_TASKS[gid]["last_text"], reply_markup=get_status_buttons(gid))
            split_started = time.time()
            split_last_update = [0.0]
            async def split_progress(current, total):
                now = time.time()
                if now - split_last_update[0] < 3 and current < total:
                    return
                split_last_update[0] = now
                elapsed = max(0.01, now - split_started)
                speed = current / elapsed
                pct = current * 100 / total if total else 0
                text = build_status_text(
                    file_name=file_name, pct=pct, stage_status="Splitting",
                    done_size=format_size(current), total_size=format_size(total),
                    speed=format_size(speed), eta="Calculating", engine_name="Direct",
                    user_mention=user_mention, gid=gid,
                )
                ACTIVE_TASKS[gid].update(last_text=text, pct=pct, done_size=format_size(current),
                                         total_size=format_size(total), speed=format_size(speed), stage="Splitting")
                try:
                    await status_msg.edit_text(text, reply_markup=get_status_buttons(gid))
                except Exception:
                    pass

            if as_media and is_video(file_path) and os.path.getsize(file_path) > split_limit:
                files_to_upload = await split_video_media(file_path, split_limit, split_progress)
            else:
                files_to_upload = await split_file(file_path, split_limit, equal_splits, split_progress)
            total_parts = len(files_to_upload)

            user_dest = user_data.get("leech_dest", "Current Chat")
            if ZxConfig.BOT_PM and uid:
                target_chat = uid
            elif str(user_dest).lstrip("-").isdigit():
                target_chat = int(user_dest)
            elif str(ZxConfig.EL_CHANNEL).lstrip("-").isdigit():
                target_chat = int(ZxConfig.EL_CHANNEL)
            else:
                target_chat = message.chat.id

            uploader_client = ZxClient.user if (ZxConfig.USER_TRANSMISSION and ZxClient.user) else ZxClient.bot
            upload_source = message.reply_to_message or message
            upload_reply_id = await make_upload_reply_anchor(upload_source, uploader_client, target_chat)
            uploaded_size = 0
            overall_upload_total = sum(os.path.getsize(p) for p in files_to_upload)
            overall_upload_name = os.path.basename(file_path)

            user_thumb_file = os.path.join(THUMB_DIR, f"{uid}.jpg")
            custom_thumb = user_thumb_file if os.path.exists(user_thumb_file) else None

            # MediaInfo button under every file (bots only: a user session cannot send buttons)
            file_buttons = None
            if mediainfo_on(user_data) and uploader_client is ZxClient.bot and files_to_upload:
                ACTIVE_TASKS[gid]["stage"] = "MediaInfo"
                link = await mediainfo_link(files_to_upload[0], os.path.basename(file_path))
                if link:
                    file_buttons = make_markup([[make_btn("MediaInfo", url=link, style="primary")]])

            for idx, part_path in enumerate(files_to_upload, start=1):
                part_name = os.path.basename(part_path)
                up_start = time.time()
                last_up_update = time.time()

                async def upload_progress(current, total):
                    nonlocal last_up_update
                    if ACTIVE_TASKS.get(gid, {}).get("cancelled"):
                        raise Exception("Stopped during Uploading")

                    now = time.time()
                    if now - last_up_update >= ZxConfig.STATUS_REFRESH_SEC:
                        elapsed = now - up_start
                        speed = current / elapsed if elapsed > 0 else 0
                        overall_done = min(overall_upload_total, uploaded_size + current)
                        pct = (overall_done / overall_upload_total * 100) if overall_upload_total > 0 else 0
                        eta = ((overall_upload_total - overall_done) / speed) if speed > 0 else 0

                        status_text = build_status_text(
                            file_name=overall_upload_name, pct=pct, stage_status="Uploading",
                            done_size=format_size(overall_done), total_size=format_size(overall_upload_total),
                            speed=format_size(speed), eta=format_time(eta), engine_name="Telegram",
                            user_mention=user_mention, gid=gid,
                        )
                        ACTIVE_TASKS[gid].update(
                            file_name=overall_upload_name, pct=pct, stage="Uploading",
                            done_size=format_size(overall_done), total_size=format_size(overall_upload_total),
                            speed=format_size(speed), eta=format_time(eta), last_text=status_text,
                        )
                        try:
                            await status_msg.edit_text(status_text, reply_markup=get_status_buttons(gid))
                        except Exception:
                            pass
                        last_up_update = now

                part_size = os.path.getsize(part_path)
                caption = leech_caption(part_name, part_size, user_data)

                if as_media and is_video(part_path):
                    dur, w, h = await get_media_info(part_path)
                    thumb = custom_thumb or await take_thumbnail(part_path, dl_dir, dur)
                    await send_with_optional_reply(uploader_client, "send_video",
                        chat_id=target_chat,
                        video=part_path,
                        caption=caption,
                        duration=dur,
                        width=w,
                        height=h,
                        thumb=thumb,
                        supports_streaming=True,
                        progress=upload_progress,
                        reply_to_message_id=upload_reply_id,
                        reply_markup=file_buttons,
                    )
                elif as_media and is_audio(part_path):
                    await send_with_optional_reply(uploader_client, "send_audio",
                        chat_id=target_chat,
                        audio=part_path,
                        caption=caption,
                        thumb=custom_thumb,
                        progress=upload_progress,
                        reply_to_message_id=upload_reply_id,
                        reply_markup=file_buttons,
                    )
                else:
                    await send_with_optional_reply(uploader_client, "send_document",
                        chat_id=target_chat,
                        document=part_path,
                        caption=caption,
                        thumb=custom_thumb,
                        progress=upload_progress,
                        reply_to_message_id=upload_reply_id,
                        reply_markup=file_buttons,
                    )
                uploaded_size += part_size

            await status_msg.delete()
            await send_task_completed(
                message, file_name=file_name, total_size=uploaded_size,
                mode="Direct", started=start_time, user_mention=user_mention,
                files=total_parts,
            )

        except asyncio.CancelledError:
            try:
                await status_msg.delete()
            except Exception:
                pass
            if not ACTIVE_TASKS.get(gid, {}).get("cancel_notified"):
                cancel_text = cancelled_text(file_name, gid, user_mention, ACTIVE_TASKS.get(gid, {}).get("stage", ""), "Direct", start_time)
                try:
                    await message.reply_text(cancel_text)
                except Exception:
                    pass
        except Exception as e:
            err_str = str(e)
            if ACTIVE_TASKS.get(gid, {}).get("cancelled") or "Stopped" in err_str:
                try:
                    await status_msg.delete()
                except Exception:
                    pass
                if not ACTIVE_TASKS.get(gid, {}).get("cancel_notified"):
                    cancel_text = cancelled_text(file_name, gid, user_mention, ACTIVE_TASKS.get(gid, {}).get("stage", ""), "Direct", start_time)
                    await message.reply_text(cancel_text)
            else:
                LOGGER.error(f"Leech Error: {err_str}")
                fail_text = failed_text(file_name, ACTIVE_TASKS.get(gid, {}).get("stage"), err_str, user_mention, "Direct", start_time)
                await status_msg.edit_text(fail_text)

        finally:
            if 'auto_refresh_task' in locals():
                auto_refresh_task.cancel()
            ACTIVE_TASKS.pop(gid, None)
            if os.path.exists(dl_dir):
                shutil.rmtree(dl_dir, ignore_errors=True)
