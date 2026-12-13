"""Split size checks: 2GB = 1.95 GB (2097152000 bytes), 4GB = 3.91 GB (4194304000 bytes).

Run: API_ID=1 API_HASH=x BOT_TOKEN=x OWNER_ID=1 python tests/split_check.py [--big]
--big also splits real 2.1 GB and 4.1 GB files (needs about 9 GB of free disk).
--video PATH [--premium-video PATH] runs /leech on real videos (above 1.95 GB / 3.91 GB) as media.
"""
import asyncio
import os
import sys
import tempfile

sys.path.insert(0, ".")
from bot.core.config_manager import ZxConfig

ZxConfig.load()

from bot.core.zx_client import ZxClient
from bot.helper import split_limits as sl
from bot.helper.leech_flags import parse_size
from bot.helper.media_utils import split_file
from bot.helper.utils import format_size

ok = True


def check(label, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + label)
    ok = ok and cond


GB = 1024 ** 3
check("2GB limit is 2097152000 bytes", sl.TG_MAX == 2097152000)
check("2GB limit shows 1.95 GB", format_size(sl.TG_MAX) == "1.95 GB")
check("4GB limit is 4194304000 bytes", sl.TG_PREMIUM_MAX == 4194304000)
check("4GB limit shows 3.91 GB", format_size(sl.TG_PREMIUM_MAX) == "3.91 GB")
check("default split is 1.95 GB", format_size(sl.split_size({})) == "1.95 GB")

# Without a Premium session: everything stays at or below 1.95 GB
ZxClient.user, ZxClient.IS_PREMIUM_USER = None, False
check("no session: max 1.95 GB", sl.max_split() == sl.TG_MAX)
check("no session: -sp 2GB -> 1.95 GB", sl.split_size({}, parse_size("2GB")) == sl.TG_MAX)
check("no session: -sp 4GB -> 1.95 GB", sl.split_size({}, parse_size("4GB")) == sl.TG_MAX)
check("no session: old 2 GiB setting -> 1.95 GB", sl.split_size({"split_size": 2 * GB}) == sl.TG_MAX)
check("smaller sizes stay", sl.split_size({}, parse_size("500MB")) == 500 * 1024 ** 2)

# Premium session that uploads (USER_TRANSMISSION on): up to 3.91 GB
premium = object()
ZxClient.user, ZxClient.IS_PREMIUM_USER = premium, True
ZxConfig.USER_TRANSMISSION = True
check("premium: max 3.91 GB", sl.max_split() == sl.TG_PREMIUM_MAX and format_size(sl.max_split()) == "3.91 GB")
check("premium: -sp 4GB -> 3.91 GB", sl.split_size({}, parse_size("4GB"), premium) == sl.TG_PREMIUM_MAX)
check("premium: -sp 2GB -> 1.95 GB", sl.split_size({}, parse_size("2GB"), premium) == sl.TG_MAX)
check("premium: 5GB -> 3.91 GB", sl.split_size({}, parse_size("5GB"), premium) == sl.TG_PREMIUM_MAX)
check("premium: default is 3.91 GB", sl.split_size({}, None, premium) == sl.TG_PREMIUM_MAX)
ZxConfig.DEFAULT_SPLIT_SIZE = 1024 ** 3
check("premium: owner default 1 GB kept", sl.split_size({}, None, premium) == GB)
ZxConfig.DEFAULT_SPLIT_SIZE = sl.TG_MAX
# Premium session present but the bot uploads: the bot limit applies
bot_client = object()
check("premium but bot uploads: 1.95 GB", sl.split_size({}, parse_size("4GB"), bot_client) == sl.TG_MAX)
ZxConfig.USER_TRANSMISSION = False
check("premium, USER_TRANSMISSION off: 1.95 GB", sl.max_split() == sl.TG_MAX)


async def real_split(total, limit, label):
    folder = tempfile.mkdtemp(dir=".")
    path = os.path.join(folder, "big.bin")
    with open(path, "wb") as handle:
        handle.truncate(total)  # sparse source file
    parts = await split_file(path, limit, False)
    sizes = [os.path.getsize(p) for p in parts]
    for p in parts:
        os.remove(p)
    os.rmdir(folder)
    check(f"{label}: parts {[format_size(s) for s in sizes]}, none above {format_size(limit)}",
          max(sizes) <= limit and sum(sizes) == total and sizes[0] == limit)


if "--big" in sys.argv:
    asyncio.run(real_split(2 * GB + 100 * 1024 ** 2, sl.TG_MAX, "2.10 GB file at 1.95 GB"))
    asyncio.run(real_split(4 * GB + 100 * 1024 ** 2, sl.TG_PREMIUM_MAX, "4.10 GB file at 3.91 GB"))

async def leech_end_to_end(total, premium, label, expected_limit, video=None):
    """Run the real /leech handler on a Telegram file and record the size of every uploaded part."""
    from types import SimpleNamespace
    uploaded = []

    class FakeClient:
        def __init__(self):
            self.msg = []

        def on_message(self, flt, group=0):
            return lambda fn: (self.msg.append(fn), fn)[1]

        def on_callback_query(self, flt):
            return lambda fn: fn

        async def send_document(self, **kw):
            uploaded.append(os.path.getsize(kw["document"]))

        async def send_video(self, **kw):
            uploaded.append(os.path.getsize(kw["video"]))

    class Msg:
        def __init__(self, text=None):
            self.id, self.text, self.caption = 7, text, None
            self.from_user = SimpleNamespace(id=1, username="u", first_name="U", mention="U")
            self.chat = SimpleNamespace(id=1)
            self.reply_to_message = None
            self.document = self.video = self.audio = self.animation = self.voice = self.video_note = None
            self.link = None

        async def reply_text(self, text, **kw):
            return Msg()

        async def edit_text(self, *a, **kw):
            pass

        async def delete(self):
            pass

    class Source(Msg):
        def __init__(self):
            super().__init__()
            self.document = SimpleNamespace(file_name="big.mkv" if video else "big.bin", file_unique_id="x")

        async def download(self, file_name=None, progress=None):
            if video:
                import shutil
                shutil.copy(video, file_name)
            else:
                with open(file_name, "wb") as handle:
                    handle.truncate(total)
            return file_name

    bot = FakeClient()
    ZxClient.bot = bot
    ZxClient.user = bot if premium else None
    ZxClient.IS_PREMIUM_USER = premium
    ZxConfig.USER_TRANSMISSION = premium
    ZxConfig.UPLOAD_AS_MEDIA = bool(video)
    ZxConfig.OWNER_ID = 1
    from bot.modules import direct_leech
    direct_leech.load_leech_handlers()
    leech = [f for f in bot.msg if f.__name__ == "leech_cmd"][-1]
    message = Msg("/leech")
    message.reply_to_message = Source()
    await leech(None, message)
    if video:
        check(f"{label}: uploaded video parts {[format_size(x) for x in uploaded]}",
              len(uploaded) >= 2 and uploaded[0] <= expected_limit and uploaded[0] > expected_limit * 0.99)
    else:
        check(f"{label}: uploaded parts {[format_size(x) for x in uploaded]}",
              len(uploaded) == 2 and max(uploaded) == expected_limit and sum(uploaded) == total)


if "--big" in sys.argv:
    asyncio.run(leech_end_to_end(2 * GB + 100 * 1024 ** 2, False, "/leech 2.10 GB, bot upload", sl.TG_MAX))
    asyncio.run(leech_end_to_end(4 * GB + 100 * 1024 ** 2, True, "/leech 4.10 GB, Premium session upload", sl.TG_PREMIUM_MAX))

if "--video" in sys.argv:
    # --video PATH: a real video above 1.95 GB, uploaded as streamable media
    path = sys.argv[sys.argv.index("--video") + 1]
    asyncio.run(leech_end_to_end(os.path.getsize(path), False, f"/leech {format_size(os.path.getsize(path))} video as media",
                                 sl.TG_MAX, video=path))
    if "--premium-video" in sys.argv:
        path = sys.argv[sys.argv.index("--premium-video") + 1]
        asyncio.run(leech_end_to_end(os.path.getsize(path), True, f"/leech {format_size(os.path.getsize(path))} video, Premium",
                                     sl.TG_PREMIUM_MAX, video=path))

print("ALL PASSED" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
