"""One-line descriptions for every ZxConfig variable, shown in /bsetting."""

SENSITIVE_WORDS = ("TOKEN", "HASH", "MONGO_URI", "PASS", "API", "KEY", "SESSION_STRING", "SECRET", "EMAIL")

INFO = {
    "API_ID": "Telegram application API ID from my.telegram.org. Needs a restart.",
    "API_HASH": "Telegram application API hash from my.telegram.org. Needs a restart.",
    "BOT_TOKEN": "Bot token from @BotFather. Needs a restart.",
    "OWNER_ID": "Numeric Telegram ID of the bot owner.",
    "MONGO_URI": "MongoDB connection string used to keep settings across restarts. Needs a restart.",
    "SESSION_STRING": "User session string for 4 GB uploads and USER_TRANSMISSION. Needs a restart.",
    "CMD_SUFFIX": "Text added to every command name, such as leech1. Needs a restart.",
    "ALLOWED_GROUPS": "Chat and user IDs allowed to use the bot, separated by spaces.",
    "ADMIN_USERS": "User IDs with admin rights, separated by spaces.",
    "CLOUD_FOLDER_ID": "Default Google Drive folder ID for cloud uploads.",
    "DIRECT_INDEX_URL": "Index site base URL used to build direct links.",
    "TEAM_DRIVE_MODE": "Use Shared Drives for cloud uploads.",
    "PREVENT_DUPLICATES": "Skip files that already exist in the cloud folder.",
    "SERVICE_ACCOUNT_MODE": "Use service accounts instead of a user token for Drive.",
    "RCLONE_DEST": "Default rclone destination path.",
    "RCLONE_ARGS": "Extra rclone flags added to every transfer.",
    "MIN_FREE_DISK_GB": "Tasks are refused when free disk space drops below this many GB.",
    "BOT_PM": "Send finished files to the user's private chat instead of the group.",
    "EL_CHANNEL": "Chat ID that receives all leeched files (dump channel).",
    "USER_TRANSMISSION": "Upload with the user session when SESSION_STRING is set.",
    "UPLOAD_AS_MEDIA": "Upload videos and audio as media instead of documents.",
    "DEFAULT_SPLIT_SIZE": "Size in bytes of one uploaded part. 2097152000 (1.95 GB) means the upload limit: 1.95 GB, or 3.91 GB with a Premium session and USER_TRANSMISSION. A smaller value is kept.",
    "EQUAL_PARTS": "Split large files into equal-sized parts.",
    "ALBUM_MODE": "Group split parts into albums.",
    "FILE_PREFIX": "Text added before every leeched file name.",
    "FILE_SUFFIX": "Text added after every leeched file name.",
    "CUSTOM_THUMB_GRID": "Default thumbnail layout for generated previews.",
    "MAX_CONCURRENT_TASKS": "Maximum tasks running at once. 0 means no limit.",
    "STATUS_PAGE_LIMIT": "Number of tasks shown on one page of /status.",
    "USER_MAX_TASKS": "Maximum tasks per user. 0 means no limit.",
    "BOT_TASKS_LIMIT": "Maximum tasks for the whole bot. 0 means no limit.",
    "GLOBAL_QUEUE": "Maximum tasks that run before new ones are queued. 0 means no queue.",
    "DL_QUEUE": "Maximum simultaneous downloads before queueing. 0 means no queue.",
    "UL_QUEUE": "Maximum simultaneous uploads before queueing. 0 means no queue.",
    "TORRENT_DEAD_TIMEOUT": "Seconds without progress before a torrent is stopped. 0 means never.",
    "YTDLP_LIMIT": "Maximum size in GB for yt-dlp tasks. 0 means no limit.",
    "ARCHIVE_LIMIT": "Maximum size in GB for archive tasks. 0 means no limit.",
    "EXTRACT_LIMIT": "Maximum size in GB for extraction tasks. 0 means no limit.",
    "UPHOSTERS_LIMIT": "Maximum size in GB for upload-host tasks. 0 means no limit.",
    "DIRECT_LIMIT": "Maximum size in GB for direct link tasks. 0 means no limit.",
    "TORRENT_LIMIT": "Maximum size in GB for torrent tasks. 0 means no limit.",
    "CLOUD_LIMIT": "Maximum size in GB for cloud tasks. 0 means no limit.",
    "MEGA_LIMIT": "Maximum size in GB for Mega tasks. 0 means no limit.",
    "PIXELDRAIN_LIMIT": "Maximum size in GB for Pixeldrain tasks. 0 means no limit.",
    "GOFILE_LIMIT": "Maximum size in GB for Gofile tasks. 0 means no limit.",
    "GOFILE_TOKEN": "Gofile account token.",
    "FILELION_API": "FileLion API key.",
    "STREAMWISH_API": "StreamWish API key.",
    "PIXELDRAIN_API": "Pixeldrain API key.",
    "BUZZHEAVIER_API": "BuzzHeavier API key.",
    "STREAMTAPE_API": "Streamtape API credentials.",
    "DOODSTREAM_API": "DoodStream API key.",
    "REAL_DEBRID_API": "Real-Debrid API token.",
    "ALLDEBRID_API": "AllDebrid API key.",
    "UPTOBOX_TOKEN": "Uptobox account token.",
    "SERVER_URL": "Public base URL of the bot's web server.",
    "SERVER_PORT": "Port of the bot's web server.",
    "WEB_AUTH_PIN": "Require a PIN on the web server.",
    "SYNC_REPO_URL": "Repository that update.py syncs the code from at startup.",
    "SYNC_BRANCH": "Branch that update.py syncs the code from.",
    "FORCE_SUB_CHANNEL": "Channel ID users must join before using the bot.",
    "VERIFY_TOKEN_ENABLED": "Require users to verify through the shortener link.",
    "TOKEN_EXPIRY_HOURS": "Hours a verification token stays valid.",
    "SHORTENER_DOMAIN": "Domain of the link shortener used for verification.",
    "SHORTENER_API_KEY": "API key of the link shortener.",
    "BOT_LOG_CHANNEL": "Chat ID that receives bot logs and the restart notice.",
    "USER_ACTIVITY_LOGS": "Log every user task to BOT_LOG_CHANNEL.",
    "STATUS_REFRESH_SEC": "Seconds between progress updates of a running task.",
    "AUTO_CLEAN_MSG_SEC": "Seconds before bot notices are deleted. 0 means keep them.",
    "RSS_INTERVAL_SEC": "Seconds between RSS feed checks.",
    "RSS_TARGET_CHAT": "Chat ID that receives RSS results.",
    "TORRENT_SEARCH_API": "Base URL of the torrent search API.",
    "MAX_SEARCH_RESULTS": "Maximum results shown by a torrent search.",
    "STATUS_HEADER": "HTML shown above the /status tasks, such as links to your channels. Empty shows nothing.",
    "SHOW_MEDIAINFO": "Add a MediaInfo button (Telegraph page) under every leeched file. Users can change it in /us.",
    "AUTHOR_NAME": "Author name of the Telegraph pages (MediaInfo).",
    "AUTHOR_URL": "Author link of the Telegraph pages (MediaInfo).",
    "STATUS_QUOTE": "Wrap every task of /status in a blockquote.",
    "DELETE_LINKS": "Hide the link from the status word to the command message.",
    "TIMEZONE": "Time zone name for the restart notice, such as Asia/Kolkata. Empty uses the server time zone.",
    "BOT_HEADER_TEXT": "Bot name shown at the top of the start message.",
    "BOT_FOOTER_TEXT": "Text shown at the bottom of bot messages.",
    "CUSTOM_START_PIC": "Image URL used on the start message.",
    "SUPPORT_GROUP_URL": "Support group link shown on the start message.",
    "UPDATES_CHANNEL_URL": "Updates channel link shown on the start message.",
    "JD_ACCOUNT_EMAIL": "JDownloader account email.",
    "JD_ACCOUNT_PASS": "JDownloader account password.",
    "MEGA_EMAIL": "Mega account email.",
    "MEGA_PASSWORD": "Mega account password.",
    "ARIA2_OPTIONS": "Extra aria2c options as key=value pairs separated by spaces. Reserved for aria2c downloads.",
    "QBT_BINARY": "qBittorrent executable name. Applied when the daemon starts.",
    "QBT_PROFILE": "qBittorrent profile folder. Applied when the daemon starts.",
    "QBT_PORT": "Local WebUI port of qBittorrent. Applied when the daemon starts.",
    "DISABLE_TORRENTS": "Turn off torrent leeching.",
    "DISABLE_LEECH": "Turn off all leech commands.",
    "DISABLE_MIRROR": "Turn off mirror commands.",
    "DISABLE_YTDLP": "Turn off yt-dlp leeching.",
    "DISABLE_CLONE": "Turn off the clone command.",
    "DISABLE_MULTI_TASKS": "Turn off multi-link tasks.",
    "DISABLE_BULK_TASKS": "Turn off bulk tasks.",
    "DISABLE_SEEDING": "Turn off seeding after torrents finish.",
    "DISABLE_DRIVE_LINK": "Hide Drive links in finished messages.",
    "DISABLE_INDEX_LINK": "Hide index links in finished messages.",
}

# Variables that the current code reads. Others are saved but unused so far.
USED = {
    "API_ID", "API_HASH", "BOT_TOKEN", "OWNER_ID", "MONGO_URI", "SESSION_STRING", "CMD_SUFFIX",
    "ALLOWED_GROUPS", "ADMIN_USERS", "CLOUD_FOLDER_ID", "MIN_FREE_DISK_GB", "BOT_PM", "EL_CHANNEL",
    "USER_TRANSMISSION", "UPLOAD_AS_MEDIA", "DEFAULT_SPLIT_SIZE", "EQUAL_PARTS", "FILE_PREFIX",
    "FILE_SUFFIX", "YTDLP_LIMIT", "DIRECT_LIMIT", "FORCE_SUB_CHANNEL", "STATUS_REFRESH_SEC",
    "STATUS_PAGE_LIMIT", "STATUS_HEADER", "SHOW_MEDIAINFO", "AUTHOR_NAME", "AUTHOR_URL", "STATUS_QUOTE", "DELETE_LINKS", "TIMEZONE",
    "BOT_HEADER_TEXT", "SUPPORT_GROUP_URL", "UPDATES_CHANNEL_URL", "DISABLE_TORRENTS", "DISABLE_LEECH",
    "DISABLE_MIRROR", "DISABLE_YTDLP", "DISABLE_CLONE", "DISABLE_SEEDING", "QBT_BINARY",
    "QBT_PROFILE", "QBT_PORT", "BOT_LOG_CHANNEL",
}


def is_sensitive(name):
    if name in ("TOKEN_EXPIRY_HOURS", "VERIFY_TOKEN_ENABLED", "STATUS_REFRESH_SEC"):
        return False
    return any(word in name for word in SENSITIVE_WORDS)


def describe(name):
    text = INFO.get(name, "No description available.")
    if name not in USED:
        text += " Not used by this build yet."
    return text


# Variables that are read once at startup.
RESTART_ONLY = {
    "API_ID", "API_HASH", "BOT_TOKEN", "MONGO_URI", "SESSION_STRING", "CMD_SUFFIX",
    "SYNC_REPO_URL", "SYNC_BRANCH", "SERVER_URL", "SERVER_PORT",
}


def mask(value):
    value = str(value)
    if len(value) <= 6:
        return "*" * len(value)
    return value[:3] + "*" * min(12, len(value) - 6) + value[-3:]
