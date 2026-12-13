import os
import json
import math
import asyncio
import subprocess
from bot import LOGGER

VIDEO_EXTS = (".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".wmv", ".m4v")
AUDIO_EXTS = (".mp3", ".m4a", ".flac", ".wav", ".ogg", ".opus", ".aac")

def is_video(file_path: str) -> bool:
    return file_path.lower().endswith(VIDEO_EXTS)

def is_audio(file_path: str) -> bool:
    return file_path.lower().endswith(AUDIO_EXTS)

async def get_media_info(file_path: str) -> tuple[int, int, int]:
    """Returns (duration, width, height) using ffprobe."""
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", file_path
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    stdout, _ = await proc.communicate()
    duration, width, height = 0, 0, 0
    try:
        data = json.loads(stdout.decode())
        duration = int(float(data.get("format", {}).get("duration", 0)))
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video":
                width = int(stream.get("width", 0))
                height = int(stream.get("height", 0))
                break
    except Exception as e:
        LOGGER.warning(f"ffprobe failed: {e}")
    return duration, width, height

async def take_thumbnail(video_path: str, out_dir: str, duration: int) -> str | None:
    """Captures a thumbnail frame from the middle of the video."""
    thumb_path = os.path.join(out_dir, "zx_auto_thumb.jpg")
    seek_sec = max(1, duration // 2) if duration > 2 else 1
    cmd = [
        "ffmpeg", "-y", "-ss", str(seek_sec), "-i", video_path,
        "-vframes", "1", "-vf", "scale=320:-1", thumb_path
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    await proc.communicate()
    return thumb_path if os.path.exists(thumb_path) else None

async def split_file(file_path: str, max_size: int, equal_splits: bool = False, progress_callback=None) -> list[str]:
    """Splits files larger than max_size into uploadable parts."""
    total_size = os.path.getsize(file_path)
    if total_size <= max_size:
        return [file_path]

    parts = math.ceil(total_size / max_size)
    part_limit = math.ceil(total_size / parts) if equal_splits else max_size

    LOGGER.info(f"Splitting {os.path.basename(file_path)} into {parts} parts...")
    part_paths = []
    chunk_size = 1024 * 1024 * 10  # 10MB read/write buffer

    with open(file_path, "rb") as src:
        for i in range(1, parts + 1):
            part_name = f"{file_path}.part{i:03d}"
            written = 0
            with open(part_name, "wb") as dst:
                while written < part_limit:
                    to_read = min(chunk_size, part_limit - written)
                    buf = src.read(to_read)
                    if not buf:
                        break
                    dst.write(buf)
                    written += len(buf)
                    if progress_callback:
                        result = progress_callback(sum(os.path.getsize(x) for x in part_paths) + written, total_size)
                        if asyncio.iscoroutine(result):
                            await result
            part_paths.append(part_name)

    os.remove(file_path)
    return part_paths


async def _duration(path: str) -> float:
    proc = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    out, _ = await proc.communicate()
    try:
        return float(out.decode().strip())
    except (ValueError, TypeError):
        return 0.0


async def split_video_media(file_path: str, max_size: int, progress_callback=None, equal_splits: bool = False) -> list[str]:
    """Split a video into playable parts with stream copy (no re-encode).

    Each part is cut by size, not by an estimated time: ffmpeg copies from the
    part's start until the part reaches the target size (-fs), so parts fill the
    upload limit (1.95 GB, or 3.91 GB with Premium). The next part starts where the
    previous one ended (ffmpeg starts it at the keyframe before), so nothing is lost.
    With equal_splits the target is the file size divided evenly over the parts.
    """
    total_size = os.path.getsize(file_path)
    if total_size <= max_size:
        return [file_path]

    duration = await _duration(file_path) or (await get_media_info(file_path))[0]
    if duration <= 0:
        raise RuntimeError("Cannot split this video as playable media: duration could not be detected.")

    margin = 2_000_000  # -fs stops on a cluster (1 MB) boundary, plus the index written after it
    target = max_size - margin
    if equal_splits:
        parts_needed = math.ceil(total_size / max_size)
        target = min(target, math.ceil(total_size / parts_needed * 1.02))

    root, _source_ext = os.path.splitext(file_path)
    parts = []
    start = 0.0
    index = 1
    map_all = True
    while start < duration - 4:
        out_path = f"{root}.media-part{index:03d}.mkv"
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-progress", "pipe:1", "-nostats",
               "-ss", str(start), "-i", file_path, "-fs", str(target)]
        if map_all:
            cmd += ["-map", "0"]
        cmd += ["-map_chapters", "-1", "-c", "copy", "-avoid_negative_ts", "make_zero",
                "-cluster_size_limit", "1M", "-cluster_time_limit", "1000", out_path]
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stderr_task = asyncio.create_task(proc.stderr.read())
        while True:
            line = await proc.stdout.readline()
            if not line:
                break
            if progress_callback and line.startswith(b"out_time_ms="):
                try:
                    seconds = start + int(line.split(b"=", 1)[1].strip()) / 1_000_000
                    result = progress_callback(min(total_size, int(total_size * seconds / duration)), total_size)
                    if asyncio.iscoroutine(result):
                        await result
                except (ValueError, ZeroDivisionError):
                    pass
        await proc.wait()
        stderr = await stderr_task
        if proc.returncode != 0:
            if os.path.exists(out_path):
                os.remove(out_path)
            if map_all:
                map_all = False  # some files cannot copy every stream: retry with the default ones
                continue
            raise RuntimeError(f"Playable media splitting failed: {stderr.decode(errors='ignore')[-500:]}")
        size = os.path.getsize(out_path)
        if size > max_size:
            os.remove(out_path)
            target -= (size - max_size) + margin
            continue
        part_duration = await _duration(out_path)
        if part_duration <= 0:
            os.remove(out_path)
            raise RuntimeError("Playable media splitting failed: a part has no duration.")
        if part_duration <= 3 and parts:
            os.remove(out_path)
            break
        parts.append(out_path)
        if start + part_duration >= duration - 1:
            break
        start += max(part_duration - 1, 1)
        index += 1

    if len(parts) < 2:
        for part in parts:
            os.remove(part)
        raise RuntimeError("Media splitter did not create multiple playable parts.")
    os.remove(file_path)
    return parts
