"""Drives the registered handlers with fake Telegram objects (no network).

Run: API_ID=1 API_HASH=x BOT_TOKEN=x OWNER_ID=1 python tests/handler_check.py
"""
import asyncio
import sys
from types import SimpleNamespace

sys.path.insert(0, ".")
from bot.core.config_manager import ZxConfig

ZxConfig.load()

from bot.core.zx_client import ZxClient


class FakeBot:
    def __init__(self):
        self.msg, self.cb = [], []
        self.sent = []

    def on_message(self, flt, group=0):
        return lambda fn: (self.msg.append((flt, fn)), fn)[1]

    def on_callback_query(self, flt):
        return lambda fn: (self.cb.append((flt, fn)), fn)[1]

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text, kw))
        return SimpleNamespace(id=99, chat=SimpleNamespace(id=chat_id))


bot = FakeBot()
ZxClient.bot = bot

from bot.modules.basic import load_basic_handlers
from bot.modules.direct_leech import load_leech_handlers, ACTIVE_TASKS
from bot.modules.bot_settings import load_bsetting_handlers, OWNER_INPUT_STATE
from bot.modules.user_settings import load_usetting_handlers, USER_INPUT_STATE

for loader in (load_basic_handlers, load_leech_handlers, load_bsetting_handlers, load_usetting_handlers):
    loader()

ok = True


def check(label, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + label)
    ok = ok and cond


class Msg:
    def __init__(self, uid=1, text="", reply=None):
        self.id, self.text, self.deleted, self.edits, self.replies = 5, text, False, [], []
        self.from_user = SimpleNamespace(id=uid, username="u", first_name="U", mention="U")
        self.chat = SimpleNamespace(id=uid)
        self.reply_to_message = reply
        self.command = text.lstrip("/").split()
        self.link = None
        self.document = self.photo = self.video = self.audio = self.animation = self.voice = self.video_note = None
        self.caption = None

    async def delete(self):
        self.deleted = True

    async def edit_text(self, text, **kw):
        self.edits.append((text, kw))

    async def reply_text(self, text, **kw):
        m = Msg(self.from_user.id, text)
        self.replies.append((text, kw))
        return m


class Query:
    def __init__(self, data, message, uid=1):
        self.data, self.message, self.answers = data, message, []
        self.from_user = SimpleNamespace(id=uid)

    async def answer(self, text=None, show_alert=False):
        self.answers.append((text, show_alert))


def find_cb(data):
    import re
    for flt, fn in bot.cb:
        if flt.__dict__.get("p") and flt.p.search(data):
            return fn
        if hasattr(flt, "p") and flt.p.search(data):
            return fn
    raise KeyError(data)


async def main():
    # /bs by owner, then walk the panel
    msg = Msg(1, "/bs")
    fn = [f for flt, f in bot.msg if f.__name__ == "bsetting_cmd"][0]
    await fn(None, msg)
    check("bs opens", "Bot Settings" in msg.replies[0][0])

    panel = Msg(1, "panel", reply=msg)
    for data, expect in [
        ("bs|cat|vars", "Config Variables"), ("bs|vars|2", "Page: 2"), ("bs|var|STATUS_QUOTE|2", "STATUS_QUOTE"),
        ("bs|cat|session", "User Session"), ("bs|cat|files", "Private Files"), ("bs|cat|io", "Import/Export"),
        ("bs|cat|aria", "Aria2c"), ("bs|cat|short", "Shortener"),
    ]:
        q = Query(data, panel)
        await find_cb(data)(None, q)
        check(f"bs {data}", expect in panel.edits[-1][0])

    q = Query("bs|set|STATUS_QUOTE|1|2", panel)
    await find_cb(q.data)(None, q)
    check("bool True applied", ZxConfig.STATUS_QUOTE is True)
    q = Query("bs|reset|STATUS_QUOTE|2", panel)
    await find_cb(q.data)(None, q)
    check("reset restores default", ZxConfig.STATUS_QUOTE is False)

    q = Query("bs|edit|STATUS_PAGE_LIMIT|1", panel)
    await find_cb(q.data)(None, q)
    check("edit state set", 1 in OWNER_INPUT_STATE and "Stop Edit" in str(panel.edits[-1][1]["reply_markup"].inline_keyboard[0][0].text))
    cap = [f for flt, f in bot.msg if f.__name__ == "capture_owner_input"][0]
    bad = Msg(1, "abc")
    await cap(None, bad)
    check("invalid number rejected, still editing", 1 in OWNER_INPUT_STATE and "Send a whole number" in panel.edits[-1][0])
    good = Msg(1, "7")
    await cap(None, good)
    check("valid number applied", ZxConfig.STATUS_PAGE_LIMIT == 7 and 1 not in OWNER_INPUT_STATE and good.deleted)
    q = Query("bs|reset|STATUS_PAGE_LIMIT|1", panel)
    await find_cb(q.data)(None, q)
    check("number reset", ZxConfig.STATUS_PAGE_LIMIT == 4)

    q = Query("bs|var|STATUS_QUOTE|1", panel, uid=2)
    await find_cb(q.data)(None, q)
    check("non-owner blocked", q.answers[-1][1] is True)

    q = Query("bs|close", panel)
    await find_cb(q.data)(None, q)
    check("close deletes panel and command", panel.deleted and msg.deleted)

    # cancel flow
    owner_msg = Msg(5, "/leech x")
    ACTIVE_TASKS["zxabc"] = {"gid": "zxabc", "file_name": "f.bin", "stage": "Downloading", "source_message": owner_msg,
                              "user_mention": "U", "cancelled": False, "runner": None, "status_msg": None}
    cancel_cmd = [f for flt, f in bot.msg if f.__name__ == "cancel_gid_cmd"][0]
    m = Msg(5, "/c_zxabc")
    import re
    m.matches = [re.match(r"^/c(?:ancel)?_([a-zA-Z0-9]+)", m.text)]
    await cancel_cmd(None, m)
    check("cancel asks to confirm", "Cancel this task?" in m.replies[0][0])
    kb = m.replies[0][1]["reply_markup"].inline_keyboard[0]
    check("confirm buttons", [b.text for b in kb] == ["✓ Yes, Cancel", "✘ No"])
    other = Msg(8, "/c_zxabc"); other.matches = m.matches
    await cancel_cmd(None, other)
    check("stranger refused", "not for you" in other.replies[0][0])
    conf = Msg(5, "confirm", reply=m)
    q = Query("zx_cyes_zxabc", conf, uid=5)
    await find_cb(q.data)(None, q)
    check("yes cancels the task", ACTIVE_TASKS["zxabc"]["cancelled"] and "Download Stopped!" in conf.edits[-1][0] and m.deleted)

    # /status with no tasks, then with tasks
    ACTIVE_TASKS.pop("zxabc")
    st = [f for flt, f in bot.msg if f.__name__ == "status_cmd"][0]
    m = Msg(1, "/status")
    from bot.modules import basic
    await st(None, m)
    check("status without tasks shows stats only", "Bot Stats" in m.replies[0][0] and "Name:" not in m.replies[0][0])

    # leech on a Telegram file: replied, own caption, with flags, and the usage text
    import os, tempfile
    from bot.modules import direct_leech
    ZxConfig.ALLOWED_GROUPS = "5"
    leech = [f for flt, f in bot.msg if f.__name__ == "leech_cmd"][0]
    seen = {}

    class Media:
        file_name = "movie.mkv"
        file_unique_id = "u1"

    class Source(Msg):
        def __init__(self):
            super().__init__(5, "")
            self.document = Media()

        async def download(self, file_name=None, progress=None):
            seen["path"] = file_name
            os.makedirs(os.path.dirname(file_name), exist_ok=True)
            open(file_name, "wb").write(b"x" * 100)
            return file_name

    async def run(msg):
        direct_leech.ACTIVE_TASKS.clear()
        stop = RuntimeError("stop after download")
        orig = direct_leech.split_file

        async def boom(*a, **k):
            raise stop
        direct_leech.split_file = boom
        try:
            await leech(None, msg)
        finally:
            direct_leech.split_file = orig

    reply_msg = Msg(5, "/l -n Renamed.mkv -d")
    reply_msg.reply_to_message = Source()
    reply_msg.id = 77
    reply_msg.chat = SimpleNamespace(id=5)
    await run(reply_msg)
    check("reply file: absolute download path", os.path.isabs(seen.get("path", "")))
    check("reply file: -n name used", seen.get("path", "").endswith("Renamed.mkv"))

    own = Source(); own.text = None; own.caption = "/l"; own.chat = SimpleNamespace(id=5)
    seen.clear()
    await run(own)
    check("command in the media caption", seen.get("path", "").endswith("movie.mkv"))

    usage = Msg(5, "/l"); usage.reply_to_message = None
    await leech(None, usage)
    check("bare /l shows the flags", "Leech Command Usage" in usage.replies[0][0] and "-sp 1.5GB" in usage.replies[0][0])

    # cancelall
    ca = [f for flt, f in bot.msg if f.__name__ == "cancel_all_cmd"][0]
    mine = Msg(5, "/ca")
    direct_leech.ACTIVE_TASKS["zxq"] = {"gid": "zxq", "file_name": "a", "stage": "Downloading", "source_message": mine,
                                         "user_mention": "U", "cancelled": False, "runner": None, "status_msg": None}
    await ca(None, mine)
    check("cancelall asks to confirm", "Cancel all your tasks?" in mine.replies[0][0])
    conf = Msg(5, "c", reply=mine)
    q = Query("zx_caall_yes_5", conf, uid=5)
    await find_cb(q.data)(None, q)
    check("cancelall cancels", direct_leech.ACTIVE_TASKS["zxq"]["cancelled"] and "Tasks Cancelled" in conf.edits[-1][0])
    direct_leech.ACTIVE_TASKS.pop("zxq", None)

    # help menu
    hc = [f for flt, f in bot.msg if f.__name__ == "help_cmd"][0]
    hm = Msg(1, "/help"); await hc(None, hm)
    check("help menu", "Help Guide Menu" in hm.replies[0][0])
    pm = Msg(1, "p", reply=hm)
    q = Query("bt_hg_basic_1", pm); await find_cb(q.data)(None, q)
    check("help page", "Basic Commands" in pm.edits[-1][0])
    q = Query("sx_bot_1", pm); await find_cb(q.data)(None, q)
    check("stats page", "BOT STATISTICS" in pm.edits[-1][0])

    # user settings
    us = [f for flt, f in bot.msg if f.__name__ == "usetting_cmd"][0]
    ZxConfig.OWNER_ID = 1
    m = Msg(1, "/us")
    await us(None, m)
    check("us opens", "User Settings" in m.replies[0][0])
    p = Msg(1, "p", reply=m)
    from bot.core.db_manager import DbManager
    from bot.helper import leech_opts
    cap = [f for flt, f in bot.msg if f.__name__ == "capture_user_input"][0]

    async def press(data):
        q = Query(data, p)
        await find_cb(data)(None, q)
        return p.edits[-1][0], p.edits[-1][1]["reply_markup"]

    text, kb = await press("us|leech|1")
    check("us leech menu", "Leech Settings for" in text and "Leech Type" in text)
    text, kb = await press("us|universal|1")
    check("us universal menu", "Universal Settings" in text and "MediaInfo Mode" in text)
    for key, typed, stored, expect in [
        ("lprefix", "[Tj]", "file_prefix", "[Tj]"),
        ("lsuffix", "@Tj", "file_suffix", "@Tj"),
        ("lcaption", "<b>{filename}</b> {size}", "lcaption", "{filename}"),
        ("lremname", "\\.x264:", "lremname", "x264"),
        ("ldump", "-1001234", "leech_dest", "-1001234"),
        ("lexcluded", ".nfo .txt", "lexcluded", ".nfo"),
        ("split_size", "500MB", "split_size", "500.00 MB"),
        ("ytopt", "format:best|retries:3", "ytopt", "format:best"),
    ]:
        text, kb = await press(f"us|page|{key}|1")
        text, kb = await press(f"us|edit|{key}|1")
        check(f"us edit prompt {key}", "Timeout:</b> 60 sec" in text and kb.inline_keyboard[0][0].text == "Stop Change")
        await cap(None, Msg(1, typed))
        text = p.edits[-1][0]
        check(f"us saved {key}", DbManager.get_user_data(1).get(stored) not in (None, "") and expect in text and 1 not in USER_INPUT_STATE)
    data = DbManager.get_user_data(1)
    check("pipeline name", leech_opts.final_name("Movie.x264.mkv", data) == "[Tj] Movie @Tj.mkv")
    check("pipeline caption", leech_opts.caption("a.mkv", 1048576, data) == "<b>a.mkv</b> 1.00 MB")
    check("pipeline excluded", leech_opts.excluded("readme.NFO", data) and not leech_opts.excluded("a.mkv", data))
    check("pipeline ytopt", leech_opts.ytdlp_options(data) == {"format": "best", "retries": 3})
    text, kb = await press("us|leech|1")
    labels = [b.text for row in kb.inline_keyboard for b in row]
    check("us set values show a check", "✓ Prefix" in labels and "✓ Caption" in labels and "Send As Document" in labels)
    text, kb = await press("us|doc|1")
    check("us doc toggle", DbManager.get_user_data(1)["upload_as_media"] is False and "DOCUMENT" in text)
    text, kb = await press("us|page|split_size|1")
    await press("us|esplits|1")
    check("us equal splits", DbManager.get_user_data(1)["equal_splits"] is True)
    text, kb = await press("us|edit|split_size|1")
    await cap(None, Msg(1, "5"))
    check("us split minimum", "minimum split size" in p.edits[-1][0])
    await press("us|page|split_size|1")
    await press("us|del|lprefix|1")
    check("us delete", "file_prefix" not in DbManager.get_user_data(1))
    await press("us|mediainfo|1")
    check("us mediainfo toggle", DbManager.get_user_data(1)["mediainfo"] is True)
    text, kb = await press("us|main|1")
    check("us reset button", any(b.text == "Reset Setting" for row in kb.inline_keyboard for b in row))
    await press("us|reset_all|1")
    check("us reset all", not any(k in DbManager.get_user_data(1) for k in ("lcaption", "file_suffix", "upload_as_media", "mediainfo")))
    q = Query("us|leech|1", p, uid=9); await find_cb(q.data)(None, q)
    check("us other user refused", q.answers[-1][1] is True)

    # start -> help -> full help -> page -> back -> menu -> back to start
    st = [f for flt, f in bot.msg if f.__name__ == "start_cmd"][0]
    sm = Msg(1, "/start"); await st(None, sm)
    kb = sm.replies[0][1]["reply_markup"].inline_keyboard
    check("start buttons", [[b.text for b in r] for r in kb] == [["Updates", "Group"], ["Help"]])
    sp = Msg(1, "s", reply=sm)
    for data, expect, rows in [
        ("bt_help_1", "Quick Guide", [["Full Help"], ["Back", "Close"]]),
        ("bt_full_1", "Help Guide Menu", [["Basic", "Users"], ["Mics", "Owner & Admins"], ["Back", "Close"]]),
        ("bt_hg_basic_1", "Basic Commands", [["Back", "Close"]]),
        ("bt_hg_home_1", "Help Guide Menu", [["Basic", "Users"], ["Mics", "Owner & Admins"], ["Close"]]),
        ("bt_start_1", "Powered by", [["Updates", "Group"], ["Help"]]),
    ]:
        q = Query(data, sp); await find_cb(data)(None, q)
        got = [[b.text for b in r] for r in sp.edits[-1][1]["reply_markup"].inline_keyboard]
        check(f"start flow {data}", expect in sp.edits[-1][0] and got == rows)

    # bot settings groups and private files
    bp = Msg(1, "bp", reply=Msg(1, "/bs"))
    for data, expect in [("bs|cat|session", "User Session Settings"), ("bs|cat|aria", "Aria2c Settings"),
                         ("bs|cat|short", "Shortener Settings"), ("bs|cat|io", "Import/Export"), ("bs|cat|files", "Private Files")]:
        q = Query(data, bp); await find_cb(data)(None, q)
        check(f"bs {data}", expect in bp.edits[-1][0])
    capo = [f for flt, f in bot.msg if f.__name__ == "capture_owner_input"][0]
    doc = Msg(1, "")
    doc.text = None
    doc.document = SimpleNamespace(file_name="cookies.txt")

    async def fake_download(file_name=None):
        os.makedirs(os.path.dirname(file_name), exist_ok=True)
        open(file_name, "w").write("# cookies")
        return file_name
    doc.download = fake_download
    await capo(None, doc)
    check("bs private file saved", "Cookies.txt saved" in bp.edits[-1][0] and os.path.isfile("private_files/Cookies.txt"))
    q = Query("bs|pfrm|cookies", bp); await find_cb(q.data)(None, q)
    check("bs private file deleted", not os.path.isfile("private_files/Cookies.txt"))
    q = Query("bs|edit|ARIA2_OPTIONS|aria", bp); await find_cb(q.data)(None, q)
    await capo(None, Msg(1, "split=8 max-connection-per-server=8"))
    check("bs aria saved back to group", "Aria2c Settings" in bp.edits[-1][0] and "split" in bp.edits[-1][0])
    q = Query("bs|reset|ARIA2_OPTIONS|aria", bp); await find_cb(q.data)(None, q)
    q = Query("us|close|1", p); await find_cb(q.data)(None, q)
    check("us close deletes panel and command", p.deleted and m.deleted)


asyncio.run(main())
print("ALL PASSED" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
