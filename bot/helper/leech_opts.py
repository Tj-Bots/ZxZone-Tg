"""Per-user leech options from /us, used by every leech engine."""
import json
import os
import re

from bot.core.config_manager import ZxConfig
from bot.helper.fmt import esc
from bot.helper.utils import format_size


def _get(user_data, key, default):
    value = user_data.get(key)
    return default if value is None else value


def remname(base, user_data):
    """Apply 'pattern:replacement|pattern2:replacement2' (Regex Remname) to a file name."""
    rules = str(user_data.get("lremname") or "").strip()
    if not rules:
        return base
    for rule in rules.split("|"):
        if not rule:
            continue
        pattern, _, replacement = rule.partition(":")
        try:
            base = re.sub(pattern, replacement, base)
        except re.error:
            continue
    return base.strip() or "file"


def final_name(name, user_data):
    """Regex remname, then prefix and suffix around the base name."""
    base, ext = os.path.splitext(name)
    base = remname(base, user_data)
    prefix = _get(user_data, "file_prefix", ZxConfig.FILE_PREFIX)
    suffix = _get(user_data, "file_suffix", ZxConfig.FILE_SUFFIX)
    prefix = f"{prefix} " if prefix and not str(prefix).endswith(" ") else (prefix or "")
    suffix = f" {suffix}" if suffix and not str(suffix).startswith(" ") else (suffix or "")
    return f"{prefix}{base}{suffix}{ext}".strip()


def caption(name, size, user_data):
    """Leech Caption template with {filename} and {size}; the file name when none is set."""
    template = str(user_data.get("lcaption") or "")
    if not template:
        return esc(name)
    try:
        return template.replace("{filename}", esc(name)).replace("{size}", format_size(size))
    except Exception:
        return esc(name)


def excluded(name, user_data):
    """True when the extension is in the user's Excluded Ext list."""
    exts = str(user_data.get("lexcluded") or "").lower().split()
    if not exts:
        return False
    lower = name.lower()
    return any(lower.endswith(e if e.startswith(".") else f".{e}") for e in exts)


def ytdlp_options(user_data):
    """YT-DLP Options as 'key:value|key:value'; values are read as JSON when possible."""
    raw = str(user_data.get("ytopt") or "").strip()
    options = {}
    for part in raw.split("|"):
        key, sep, value = part.partition(":")
        key = key.strip()
        if not sep or not key:
            continue
        value = value.strip()
        try:
            options[key] = json.loads(value)
        except ValueError:
            options[key] = value
    return options


def mediainfo_on(user_data):
    return bool(_get(user_data, "mediainfo", ZxConfig.SHOW_MEDIAINFO))


def leech_dump(user_data):
    dest = str(user_data.get("leech_dest") or "")
    return int(dest) if dest.lstrip("-").isdigit() else None
