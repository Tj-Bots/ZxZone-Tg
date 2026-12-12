"""MediaInfo of a file as a Telegraph page."""
import asyncio
import shutil

from bot import LOGGER
from bot.helper.telegraph import create_page

SECTIONS = ("General", "Video", "Audio", "Text", "Subtitle", "Menu", "Image")


async def run_mediainfo(path):
    for cmd in (["mediainfo", path], ["ffprobe", "-hide_banner", path]):
        if not shutil.which(cmd[0]):
            continue
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        out, err = await proc.communicate()
        text = (out or err or b"").decode(errors="replace").strip()
        if text:
            return text
    return "No MediaInfo could be extracted."


def to_nodes(name, text):
    """A header for every section and its lines in a <pre>."""
    nodes = [{"tag": "h4", "children": [name]}]
    block = []

    def flush():
        if "".join(block).strip():
            nodes.append({"tag": "pre", "children": ["\n".join(block).rstrip()]})
        block.clear()

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(SECTIONS) and ":" not in stripped:
            flush()
            nodes.append({"tag": "h4", "children": [stripped]})
        else:
            block.append(line)
    flush()
    return nodes


async def mediainfo_link(path, name):
    """Telegraph page of a local file, or '' when it fails."""
    try:
        text = await run_mediainfo(path)
        return await create_page("MediaInfo", to_nodes(name, text))
    except Exception as error:
        LOGGER.warning(f"[MediaInfo] Telegraph failed for {name}: {error}")
        return ""
