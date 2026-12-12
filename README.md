<div align="center">

```text
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

          ㊂  Z x Z o n e
       Telegram Cloud Engine

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

# ㊂ ZxZone

**A configurable Telegram bot with task controls, cloud integration, media utilities and owner-managed settings.**

<br>

[![Stars](https://img.shields.io/github/stars/Tj-Bots/ZxZone-Tg?style=for-the-badge&logo=github&label=Stars)](https://github.com/Tj-Bots/ZxZone-Tg/stargazers)
[![Forks](https://img.shields.io/github/forks/Tj-Bots/ZxZone-Tg?style=for-the-badge&logo=github&label=Forks)](https://github.com/Tj-Bots/ZxZone-Tg/network/members)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Telegram](https://img.shields.io/badge/Platform-Telegram-26A5E4?style=for-the-badge&logo=telegram&logoColor=white)
![Docker](https://img.shields.io/badge/Deploy-Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

<br>

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Tj-Bots/ZxZone-Tg/blob/main/colab/ZxZone.ipynb)

<br>

**[Features](#-features) | [Commands](#-commands) | [Configuration](#-configuration) | [Deployment](#-deployment) | [Troubleshooting](#-logs--troubleshooting)**

</div>

---

## ⌬ Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Commands](#-commands)
- [Leech Flags](#-leech-flags)
- [Status Message](#-status-message)
- [Settings Panels](#-settings-panels)
- [MediaInfo](#-mediainfo)
- [Restart Notice](#-restart-notice)
- [Access Management](#-access-management)
- [Configuration](#-configuration)
- [Run Locally](#-run-locally)
- [Deployment](#-deployment)
  - [VPS (Docker Compose)](#vps-docker-compose)
  - [Google Colab](#google-colab)
  - [Heroku](#heroku)
  - [Plain Docker](#plain-docker)
- [Project Structure](#-project-structure)
- [Logs & Troubleshooting](#-logs--troubleshooting)
- [Security Notes](#-security-notes)
- [Credits](#-credits)

---

## ⌬ Overview

**ZxZone** is a Telegram-based cloud engine built around a simple control interface, configurable task handling and owner-managed runtime options.

➲ Telegram bot interaction and command handling
➲ Task status and cancellation controls
➲ User-specific preferences
➲ Owner-only configuration controls
➲ Cloud destination configuration
➲ Media and file utility integrations
➲ Runtime logging and system monitoring

The available features depend on the configuration and enabled components of the running instance.

## ⌬ Features

| Area | Description |
|---|---|
| Telegram Interface | Start screen, command menu and interactive controls |
| Task Management | Status message with pages, confirmed cancellation |
| User Preferences | Individual settings panel |
| Owner Controls | Owner panel for every config variable, private files and import/export |
| Access Management | User and group authorization, admin management |
| Cloud Configuration | Cloud folder and index-related configuration |
| Media Utilities | MediaInfo pages on Telegraph, thumbnails, video splitting |
| Logging | Runtime log output and owner-accessible log retrieval |
| Deployment | Docker, Colab notebook and worker-based deployment files included |

## ⌬ Commands

The command suffix is configurable through `CMD_SUFFIX`. If a suffix is configured, it is added to every command and alias, such as `/l2` and `/c2_ID`.

| Command | Purpose | Access |
|---|---|---|
| `/start` | Welcome message with Updates, Group and Help buttons | Available users |
| `/help` | Help menu: Basic, Users, Mics, Owner & Admins pages | Available users |
| `/status` | Running tasks and bot stats (aliases `/s`, `/status me` for your own) | Authorized users |
| `/stats` | Bot Stats (RAM, swap, disk) and OS Stats pages | Authorized users |
| `/ping` | Check response latency and uptime | Available users |
| `/leech` | Leech a direct link or a replied file (alias `/l`) | According to bot authorization |
| `/ytdlleech` | Leech a video stream with yt-dlp (alias `/yl`) | According to bot authorization and feature settings |
| `/qbleech` | Leech a magnet or torrent link (alias `/ql`) | According to bot authorization and feature settings |
| `/usetting` | Personal settings panel (alias `/us`) | Authorized users |
| `/bsetting` | Bot settings panel (alias `/bs`) | Owner only |
| `/auth` | Authorize a user or chat | Owner only |
| `/unauth` | Remove a user or chat authorization | Owner only |
| `/addadmin` | Grant admin status to a user | Owner only |
| `/rmadmin` | Remove admin status from a user | Owner only |
| `/log` | Retrieve the runtime log when available | Owner only |
| `/restart` | Restart the bot | Owner only |
| `/cancelall` | Cancel all your tasks after a confirmation (alias `/ca`) | Task owner |
| `/t` | Reply to a photo to set it as your thumbnail | Authorized users |
| `/mediainfo` | MediaInfo of a replied file or a link, as a Telegraph page (alias `/mi`) | Authorized users |
| `/c_TASKID` | Cancel a task after a confirmation (`/cancel_TASKID` also works) | Task owner and admins |

> **Note:** The exact behavior of feature commands is controlled by the running configuration. Use the bot's `/help` response for the command menu currently registered by that instance.

## ⌬ Leech Flags

Send `/leech` alone to see the flags. They work with a link, a replied file or video, and a file sent with `/leech` in its caption.

| Flag | What it does |
|---|---|
| `-n name` | New file name |
| `-d` | Upload as document |
| `-med` | Upload as media |
| `-sp 1.5GB` | Split size for this task |

Example: `/leech https://example.com/file.mkv -n Movie.mkv -d -sp 1GB`

## ⌬ Status Message

`/status` shows every running task and the bot stats, and keeps updating every `STATUS_REFRESH_SEC` seconds (at least 5) until the tasks end. There is one status message per chat: a new `/status` replaces the old one, and the command message is deleted. With no running task it shows only the Bot Stats block and removes it with the command after 3 seconds. With more tasks than `STATUS_PAGE_LIMIT`, the Refresh button turns into page controls.

```text
╭ Name: Big.Movie.2160p.mkv
┠ [⬤⬤⬤⬤⬤○○○○○○○] 42.5%
┠ Status: Downloading
┠ Processed: 1.70 GB of 4.00 GB
┠ Speed: 12.40 MB/s
┠ ETA: 3m 4s | Elapsed: 2m 10s
┠ Engine: Direct
┠ Mode: #Leech | #Direct
┠ User: @username
╰ Cancel: /c_zx1a2b3c

⌬ Bot Stats
╭ Active Tasks: 1
┠ Ram: 21.4% | Cpu: 8.0%
┠ Uptime: 3h 12m 5s
┠ Free: 48.20 GB
╰ DL: 12.60 MB/s | Ul: 0.00 B/s
```

`STATUS_HEADER` (HTML, empty by default) is shown above the tasks when set. Set `STATUS_QUOTE=true` to wrap each task in a blockquote, and `DELETE_LINKS=true` to stop the status word from linking to the command message. Torrent tasks also show a Seeders and Leechers line. Buttons are colored through Telegram's button styles: the page and refresh buttons are blue.

## ⌬ Settings Panels

Both panels follow the layout of the Go bot (azml-go) and ZxZone-MLB: a title line `㊂ User Settings :`, a blockquote tree with the current values, and buttons below. Back and Close are on every page. Close removes the panel and the command that opened it.

### User Settings: `/usetting`

The main page shows your name, username, Telegram DC and language, with Universal Settings and Leech Settings. A green button with a check mark is a value that is set or a toggle that is on.

| Menu | Settings |
|---|---|
| Universal Settings | YT-DLP Options (`key:value\|key:value`, added to every `/ytdlleech`), YT-DLP Cookies (your `cookies.txt`), MediaInfo (a MediaInfo button under every leeched file) |
| Leech Settings | Send As Document / Media, Thumbnail (also `/t`), Leech Splits with Equal Splits, Caption (`{filename}` `{size}`), Prefix, Suffix, Regex Remname (`pattern:replacement`), Dump (chat ID), Excluded Ext (skipped files of a torrent) |

Each setting has its own page with the current value and a description. `Set` or `Change` asks for the value (Timeout 60 sec, `Stop Change` cancels) and `Delete` clears it. `Reset Setting` on the main page clears everything. Without `MONGO_URI` the settings are kept in memory until the bot stops.

### Owner Settings: `/bsetting`

Categories: Config Variables, User Session (4GB+), Private Files, Aria2c Settings, Shortener Settings and Import/Export Settings.

| Category | What it does |
|---|---|
| Config Variables | Every variable in `config_sample.py`, 10 per page and sorted by name. A variable page shows `Variable`, `Description` and the `Value` as a spoiler (masked in groups); booleans show `True` and `False` with the current one checked. Secret values show only as Set or Not Set, and your message with the new value is deleted. |
| User Session (4GB+) | Status, max split size and the masked session string, with Set Session String, Reset Session and User Transmission. |
| Private Files | Lists `Cookies.txt` (yt-dlp, for users without their own), `Token.pickle` and `rclone.conf` with a check or a cross. Send a file as a document while the menu is open to add or replace it; Delete removes it. |
| Aria2c Settings | Shows and edits `ARIA2_OPTIONS`. The direct engine of this bot does not use aria2c yet. |
| Shortener Settings | Access, token validity, domain and API key, with buttons to set each. Token checking is not built in yet. |
| Import/Export Settings | Export (in PM only) sends a JSON file of the changed, non-secret variables; Import applies such a file. |

A value saved here is stored in MongoDB (when `MONGO_URI` is set) and overrides `config.py` and the environment. Some variables, such as credentials and `CMD_SUFFIX`, need a restart to take effect; the description of each variable says so. Variables marked "Not used by this build yet" are saved but no code reads them.

## ⌬ MediaInfo

`/mediainfo` (or `/mi`) reads the first 5 MB of a replied file or a download link, runs `mediainfo` (or `ffprobe` when it is missing) and publishes the result as a Telegraph page (graph.org, with telegra.ph as a fallback). The reply has a MediaInfo button with the link. When MediaInfo is on in `/usetting` (default `SHOW_MEDIAINFO`), every leeched file gets the same button. `AUTHOR_NAME` and `AUTHOR_URL` set the author of the pages.

## ⌬ Restart Notice

After a restart the bot sends `Bot Restarted!` (`Restarted Successfully!` after `/restart`) to the owner (and to `BOT_LOG_CHANNEL` when set) with the date, time, time zone (`TIMEZONE`) and version. Tasks that were still running when the bot stopped are listed under it. After `/restart`, the notice replaces the restart message.

## ⌬ Access Management

The owner can manage access from Telegram:

➲ `/auth` authorizes the replied-to user, supplied ID, or current chat.
➲ `/unauth` removes authorization for the replied-to user, supplied ID, or current chat.
➲ `/addadmin` promotes a user by replying to them or supplying their numeric user ID.
➲ `/rmadmin` removes admin status using the same targeting method.

Only the configured owner can use these management commands.

## ⌬ Configuration

ZxZone reads configuration from `config.py` when present, otherwise it falls back to environment variables.

Sample templates are included as `config_sample.py` (for `config.py`) and `.env.example` (for environment variables). Values in `config.py` take priority over environment variables. Docker builds exclude `config.py`, so configure containers with environment variables.

### Required values

| Variable | Purpose |
|---|---|
| `BOT_TOKEN` | Telegram bot token |
| `API_ID` | Telegram application API ID |
| `API_HASH` | Telegram application API hash |
| `OWNER_ID` | Numeric Telegram ID of the owner |

`MONGO_URI` is optional; without it, user and owner setting changes will not persist across restarts. Other configuration values are grouped in `config_sample.py`. Configure only the integrations you intend to use.

> **Important:** Never commit `config.py`, bot tokens, API hashes, database credentials, session strings or provider API keys to a public repository. Store secrets in your deployment platform's protected environment settings.

## ⌬ Run Locally

### 1. Get the source

```bash
git clone https://github.com/Tj-Bots/ZxZone-Tg.git
cd ZxZone-Tg
```

### 2. Prepare Python

Use Python 3.11 or a compatible environment.

```bash
python -m venv venv
```

Activate the environment:

```bash
# Linux / macOS
source venv/bin/activate

# Windows PowerShell
venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

The project also relies on system utilities declared in the Docker image, including FFmpeg, MediaInfo, 7-Zip, aria2 and rclone.

### 4. Configure

Create `config.py` using `config_sample.py` as the reference. Add the required credentials and the settings needed for your deployment. Do not leave the sample template's initial configuration guard in place.

### 5. Start

```bash
python -m bot.main
```

Or use the included startup script on Linux:

```bash
bash start.sh
```

## ⌬ Deployment

| Platform | Configuration | Start method |
|---|---|---|
| [VPS](#vps-docker-compose) | `.env` | Docker Compose |
| [Google Colab](#google-colab) | Notebook form or Colab Secrets | One-click notebook, or `python3 -m bot.main` |
| [Heroku](#heroku) | Config Vars | `heroku.yml` |

Run only one instance per bot token at a time.

### VPS (Docker Compose)

#### 1. Install Docker

For Ubuntu or Debian, run as root (or prefix with `sudo`):

```bash
apt-get update && apt-get install -y git curl nano
curl -fsSL https://get.docker.com | sh
docker compose version
```

#### 2. Get the source and configure

```bash
git clone https://github.com/Tj-Bots/ZxZone-Tg.git zxzone
cd zxzone
cp .env.example .env
chmod 600 .env
nano .env
```

Fill in at least `API_ID`, `API_HASH`, `BOT_TOKEN` and `OWNER_ID`. Set `MONGO_URI` if settings should survive restarts.

#### 3. Build and start

```bash
docker compose up -d --build
```

#### Everyday commands

| Task | Command |
|---|---|
| Status | `docker compose ps` |
| Live console logs | `docker compose logs -f --tail=100 zxzone` |
| Bot log file | `tail -f data/logs/zxzone.log` |
| Restart | `docker compose restart zxzone` |
| Apply `.env` changes | `docker compose up -d` |
| Stop | `docker compose stop` |
| Start again | `docker compose start` |
| Remove the container (keeps `data/`) | `docker compose down` |

`docker compose restart` does not reload `.env`.

#### Update the bot

```bash
git pull
docker compose up -d --build
```

Compose does not run `update.py`, so the code changes only when you pull and rebuild. To refresh the base image and system packages as well, run `docker compose build --pull --no-cache` before `docker compose up -d`.

#### Persistent data

| Host path | Contents |
|---|---|
| `data/downloads/` | Working files for tasks |
| `data/logs/` | `zxzone.log` |
| `data/thumbnails/` | Custom user thumbnails |
| `data/user_files/` | Uploaded `Cookies.txt` and `Token.pickle` files |
| `data/private_files/` | Files uploaded by the owner in `/bsetting` |

Back up `.env` and `data/` privately. Tasks do not resume after a restart (the restart notice lists them), and an interrupted task can leave files behind. To clear them:

```bash
docker compose stop
rm -rf data/downloads/*
docker compose start
```

No ports are published. The qBittorrent WebUI listens only on `127.0.0.1` inside the container, and the bot starts and stops it as needed (`QBT_BINARY=zx_worker` is set by the image).

### Google Colab

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Tj-Bots/ZxZone-Tg/blob/main/colab/ZxZone.ipynb)

> **Restriction:** Google's [Colab FAQ](https://research.google.com/colaboratory/faq.html) disallows torrents, peer-to-peer file sharing, file hosting and media serving on managed runtimes. Keep torrents disabled there, and check that your use of the bot is permitted. A VPS is the better choice for continuous use. Colab runtimes are temporary.

#### Option A: one-click notebook (recommended)

1. Open the notebook with the badge above.
2. **Install**: run the cell once (about 1-2 minutes).
3. **Settings**: fill the required fields (`API_ID`, `API_HASH`, `BOT_TOKEN`, `OWNER_ID`) and run the cell. Empty fields fall back to the Colab **Secrets** panel.
4. **Run**: the bot starts and live logs stream under the cell (errors in red, warnings in yellow). Stop the cell to stop the bot.
5. **Update** *(optional)*: stop the Run cell, run the Update cell, then start Run again.

The notebook installs from this repository by default (`REPO` in the Install cell); change it only if you use your own fork. Values entered in the form live only in the runtime, so **do not share the notebook after filling the form**, or leave the fields empty and use the Colab **Secrets** panel instead.

#### Option B: manual cells

Add `API_ID`, `API_HASH`, `BOT_TOKEN`, `OWNER_ID` and (optionally) `MONGO_URI` in the Colab **Secrets** panel and enable notebook access for each. Then run these cells.

```python
!git clone https://github.com/Tj-Bots/ZxZone-Tg.git zxzone
%cd zxzone
!apt-get -qq update && apt-get -qq install -y ffmpeg mediainfo libmagic1 p7zip-full aria2
!pip install -q -r requirements.txt
```

```python
import os
from google.colab import userdata

for key in ("API_ID", "API_HASH", "BOT_TOKEN", "OWNER_ID"):
    os.environ[key] = userdata.get(key)
try:
    os.environ["MONGO_URI"] = userdata.get("MONGO_URI")
except userdata.SecretNotFoundError:
    pass
os.environ["DISABLE_TORRENTS"] = "true"
```

```python
!python3 -m bot.main
```

Stop the cell to stop the bot. To update, run `!git pull` inside the project folder and start the last cell again. A setting saved in MongoDB through `/bsetting` overrides the environment value, so make sure torrents are not switched back on there.

### Heroku

Heroku builds the `Dockerfile` using `heroku.yml`. Review Heroku's Acceptable Use Policy for the features you enable.

> **Auto-sync:** The Heroku start command runs `update.py`, which replaces the running code with `SYNC_REPO_URL` / `SYNC_BRANCH`. If `SYNC_REPO_URL` is not set, it pulls `https://github.com/Tj-Bots/ZxZone-Tg` (branch `main`), which can overwrite your own changes. Set it to your own repository.

```bash
heroku login
git clone https://github.com/Tj-Bots/ZxZone-Tg.git zxzone
cd zxzone
heroku create YOUR_APP_NAME
heroku stack:set container -a YOUR_APP_NAME
heroku config:set -a YOUR_APP_NAME \
  API_ID=... API_HASH=... BOT_TOKEN=... OWNER_ID=... MONGO_URI='...' \
  SYNC_REPO_URL=https://github.com/Tj-Bots/ZxZone-Tg SYNC_BRANCH=main
git push heroku main
heroku ps:scale worker=1 -a YOUR_APP_NAME
```

| Task | Command |
|---|---|
| Logs | `heroku logs --tail -a YOUR_APP_NAME` |
| Restart | `heroku ps:restart -a YOUR_APP_NAME` |
| Stop | `heroku ps:scale worker=0 -a YOUR_APP_NAME` |
| Update | `git pull && git push heroku main` |

The Heroku filesystem is temporary: downloads, thumbnails, uploaded user files and logs are lost when the dyno restarts.

### Plain Docker

```bash
docker build -t zxzone .
docker run -d --name zxzone --init --restart unless-stopped --env-file .env zxzone
```

This form has no persistent volumes. Write values in `.env` without quotes when using `docker run`.

## ⌬ Project Structure

```text
ZxZone-Tg/
|-- bot/
|   |-- core/          # config, database, client
|   |-- helper/        # status, message and button builders, utilities
|   `-- modules/       # command handlers
|-- colab/
|   `-- ZxZone.ipynb   # one-click Colab notebook
|-- tests/             # offline render and handler checks
|-- config_sample.py
|-- .env.example
|-- .dockerignore
|-- docker-compose.yml
|-- requirements.txt
|-- Dockerfile
|-- start.sh
|-- Procfile
|-- heroku.yml
`-- update.py
```

## ⌬ Logs & Troubleshooting

➲ **Bot does not start:** verify the required Telegram credentials and database configuration.
➲ **Commands do not appear:** restart the bot and check that command registration completed successfully.
➲ **A settings panel is unavailable:** confirm that the command is used by the correct account and that the account has the required access.
➲ **A task does not respond:** check the runtime log and the task's current state before retrying.
➲ **An integration is unavailable:** verify its configuration, credentials and required system dependency.
➲ **Docker build fails:** review the package installation output and confirm that the build has access to the required package sources.

The bot writes runtime output to `zxzone.log` (`data/logs/zxzone.log` with Docker Compose) and the process console.

## ⌬ Security Notes

➲ Keep all credentials private.
➲ Restrict owner and admin access to trusted accounts.
➲ Do not expose private configuration files or session data.
➲ Use only content and services you are authorized to access.
➲ Back up important configuration and database data securely.

## ⌬ Credits

<div align="center">

### Developed by

# **Obscure-n8**

**ZxZone**

Fork maintained by [Tj-Bots](https://github.com/Tj-Bots/ZxZone-Tg)

</div>

---

<div align="center">

Built with focus, continuous development and attention to detail.

</div>
