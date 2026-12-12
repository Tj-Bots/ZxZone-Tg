"""Task flags of /leech: -n name, -d, -med, -sp size (same names as the Go bot)."""
import re

VALUE_FLAGS = {"-n", "-sp"}
SWITCH_FLAGS = {"-d", "-med"}
_UNITS = {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}


def parse_size(text):
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(B|KB|MB|GB)?", text.strip(), re.I)
    if not match:
        raise ValueError("Send a size such as 500MB or 1.5GB")
    return int(float(match.group(1)) * _UNITS[(match.group(2) or "MB").upper()])


def parse_flags(args):
    """Split '<link> -n Name -d -sp 1GB' into ('<link>', {'n': 'Name', 'd': True, 'sp': 1073741824})."""
    rest, flags, current = [], {}, None
    for token in args.split():
        low = token.lower()
        if low in VALUE_FLAGS:
            current = low
            flags[low[1:]] = []
        elif low in SWITCH_FLAGS:
            current = None
            flags[low[1:]] = True
        elif current:
            flags[current[1:]].append(token)
        else:
            rest.append(token)
    for key in ("n", "sp"):
        if key in flags:
            value = " ".join(flags[key]).strip()
            if not value:
                raise ValueError(f"-{key} needs a value")
            flags[key] = parse_size(value) if key == "sp" else value
    return " ".join(rest), flags


FLAGS_HELP = [
    ("-n name", "New file name"),
    ("-d", "Upload as document"),
    ("-med", "Upload as media"),
    ("-sp 1.5GB", "Split size for this task"),
]
