import time

def format_size(size_bytes: int) -> str:
    if not size_bytes or size_bytes < 0:
        return "0.00 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    idx = 0
    while size_bytes >= 1024 and idx < len(units) - 1:
        size_bytes /= 1024.0
        idx += 1
    return f"{size_bytes:.2f} {units[idx]}"

def format_time(seconds: float) -> str:
    if not seconds or seconds <= 0:
        return "0s"
    seconds = int(seconds)
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h}h {m}m {s}s"
    elif m > 0:
        return f"{m}m {s}s"
    return f"{s}s"

def get_progress_bar(percentage: float, length: int = 12) -> str:
    """12 blocks of the Go bot: full, one half block when the rest is at least half, empty."""
    pct = max(0.0, min(100.0, float(percentage or 0)))
    exact = pct * length / 100
    full = int(exact)
    bar = "⬤" * full
    if full < length and exact - full >= 0.5:
        bar += "◔"
        full += 1
    return bar + "○" * (length - full)


def parse_size(text) -> float:
    """'5.00 MB' -> bytes (0 when it cannot be read)."""
    try:
        number, unit = str(text).split()
        units = {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3, "TB": 1024 ** 4}
        return float(number) * units.get(unit.upper(), 1)
    except (ValueError, AttributeError):
        return 0.0
