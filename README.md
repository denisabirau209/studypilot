<p align="center">
  <img src="assets/studypilot_pic.png" alt="StudyPilot logo: a robot reading an open book" width="180">
</p>

<h1 align="center">StudyPilot</h1>

<p align="center">
  A Discord bot that helps university students keep track of their subjects, deadlines and timetable on their class server.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/discord.py-2.7-5865F2?logo=discord&logoColor=white" alt="discord.py 2.7">
  <img src="https://img.shields.io/badge/status-work%20in%20progress-orange" alt="Status: work in progress">
</p>

## About

StudyPilot is a slash-command Discord bot for university students who organize their courses on a shared Discord server. Each server keeps its own list of subjects, and the database is already built for deadlines with reminders. The project is a **work in progress**: subject management works today, and deadlines, reminders and a timetable are being built next.

<!-- Demo: add a GIF of the bot in action here once it is recorded. -->

## Features

### Available now

- **Subject management**: add, list and remove a server's subjects, each with an optional course code.
- **Input validation**: extra spaces are cleaned up, empty or too-long names and codes are rejected, and duplicates are reported.
- **Clear feedback**: errors are only visible to the person who ran the command; successful changes are posted for the whole channel.
- **Per-server data**: every server has its own subjects and never sees another server's data.
- **Health check**: `/ping` reports the bot's latency.

### Planned

- **Deadlines** with automatic reminders 7 days, 2 days and 12 hours before they are due, posted in a channel chosen by each server.
- **Timetable** with support for odd/even weeks.
- **AI-powered features** (scope to be decided).

## Commands

| Command | Parameters | What it does |
|---|---|---|
| `/ping` | none | Replies with the bot's latency in milliseconds. |
| `/subject add` | `name` (required, up to 100 characters)<br>`code` (optional, up to 20 characters) | Adds a subject to the server. |
| `/subject list` | none | Lists the server's subjects alphabetically, with their codes. |
| `/subject remove` | `name` (required, exact name) | Removes a subject together with all of its deadlines. |

The `/subject` commands work only in servers, not in direct messages.

## Tech stack

- **Python 3.9+**
- **[discord.py](https://github.com/Rapptz/discord.py) 2.7**: slash commands (`app_commands`) organized in cogs
- **SQLite** through **[aiosqlite](https://github.com/omnilib/aiosqlite)**, so database calls don't block the bot
- **zoneinfo** (standard library) with **tzdata** for timezone conversion
- **python-dotenv** to load secrets from a `.env` file
- **logging** (standard library) for structured log output

## Architecture

```
studypilot/
├── main.py          Entry point: creates the bot, initializes the database, loads cogs, syncs commands
├── database.py      Data layer: every SQL query lives here, behind async functions
├── time_utils.py    Converts between local time and the UTC strings stored in the database
├── cogs/            One file per feature, loaded automatically at startup
│   ├── general.py   /ping
│   └── subjects.py  /subject add, list, remove
├── assets/          Images used by this README
├── requirements.txt
└── .env.example     Template for the environment variables
```

- **`main.py`** creates the database tables, then loads every `.py` file in `cogs/`. Adding a feature means adding a file, with no changes to `main.py`.
- **Cogs** handle the Discord side: reading the command's input, validating it and writing the reply. They never write SQL.
- **`database.py`** is the only module that talks to SQLite. Every connection goes through one shared helper.
- **`time_utils.py`** converts deadline times between the server's local time and the UTC format used for storage.

How a slash command travels through the project, using `/subject add` as an example:

```mermaid
sequenceDiagram
    actor User
    participant Discord
    participant Tree as main.py (CommandTree)
    participant Cog as cogs/subjects.py
    participant DB as database.py
    participant SQLite as studypilot.db

    User->>Discord: /subject add name:PA
    Discord->>Tree: Interaction event over the gateway
    Tree->>Cog: Subjects.add(interaction, name, code)
    Cog->>Cog: Clean up and validate the input
    Cog->>DB: add_subject(guild_id, name, code)
    DB->>SQLite: INSERT INTO subjects
    SQLite-->>DB: New row id, or a UNIQUE conflict
    DB-->>Cog: subject_id, or None if it already exists
    Cog->>Discord: interaction.response.send_message()
    Discord-->>User: Added subject PA.
```

## Design decisions

- **UTC in the database, local time on screen.** Deadline times are stored in UTC with one fixed format (`YYYY-MM-DDTHH:MM:SS+00:00`), so sorting them as text is also chronological. `time_utils.py` converts to and from local time, and the default timezone (`Europe/Bucharest`) is defined in one place.
- **Servers can't see each other's data.** Every query is filtered by `guild_id`. Deleting a deadline requires both its id and the server's id, so knowing an id from another server isn't enough.
- **Foreign keys are always on.** SQLite ignores foreign keys unless they are enabled on each connection, so the shared `get_connection()` helper always turns them on.
- **Cascade delete.** Removing a subject removes its deadlines too, via `ON DELETE CASCADE`, so no orphaned deadlines are left behind.
- **The database enforces uniqueness.** A `UNIQUE(guild_id, name)` constraint rejects duplicate subjects. The code doesn't check first and then insert, so two people adding the same subject at once can't create a duplicate.
- **Reminders are designed to survive restarts.** Each deadline has one flag per reminder (7 days, 2 days, 12 hours), so a reminder isn't sent twice after the bot restarts. The reminder loop itself isn't built yet.
- **User text is displayed safely.** Subject names are shown with Markdown escaped and mentions disabled, so a subject called `@everyone` can't ping the server.

## Getting started

You need **Python 3.9 or newer**, a Discord account, and a Discord server where you have the **Manage Server** permission (required to add a bot).

### 1. Clone the repository and install the dependencies

```bash
git clone https://github.com/denisabirau209/studypilot.git
```

```bash
cd studypilot
```

```bash
python3 -m venv venv
```

Activate the virtual environment. On macOS or Linux:

```bash
source venv/bin/activate
```

On Windows: `venv\Scripts\activate`. Then install the requirements:

```bash
pip install -r requirements.txt
```

### 2. Create the bot in the Discord Developer Portal

1. Open the [Discord Developer Portal](https://discord.com/developers/applications), click **New Application** and give it a name.
2. Open the **Bot** page and click **Reset Token**. Copy the token and keep it secret: anyone who has it can control your bot. Discord shows it only once.
3. On the same page, under **Privileged Gateway Intents**, turn on **Server Members Intent** and save. This is **required**: `main.py` requests the members intent, and without this switch the bot fails to connect with a `PrivilegedIntentsRequired` error. The other privileged intents are not needed.
4. Open **OAuth2 → URL Generator**. Under **Scopes**, select `bot` and `applications.commands`. Under **Bot Permissions**, select **View Channels** and **Send Messages**.
5. Open the generated URL in your browser, pick your server and click **Authorize**.

### 3. Configure the environment variables

Copy the template:

```bash
cp .env.example .env
```

Then fill in `.env`:

| Variable | What it is | Where to find it |
|---|---|---|
| `DISCORD_TOKEN` | The bot's secret token | The token you copied in step 2.2 |
| `GUILD_ID` | The ID of the server where the bot's commands are registered | In Discord, open **User Settings → Advanced** and turn on **Developer Mode**. Then right-click your server's icon and choose **Copy Server ID**. |

`.env` is listed in `.gitignore`, so your token is never committed.

### 4. Run the bot

From the project's root folder:

```bash
python main.py
```

The bot must be started from the root folder: it loads `cogs/` from there and creates its database file, `studypilot.db`, there on first run. You should see `Commands synced` and then `<bot name> has connected to Discord!` in the log. Type `/ping` in your server to check that it works.

Slash commands are registered only on the server set in `GUILD_ID`, so they appear there right away. They won't show up in other servers.

## Roadmap

- [x] Bot skeleton with auto-loaded cogs and `/ping`
- [x] SQLite data layer for subjects, deadlines and settings
- [x] Timezone helpers: UTC storage, local display
- [x] Subject commands: `/subject add`, `/subject list`, `/subject remove`
- [ ] Deadline commands
- [ ] Autocomplete for subject names
- [ ] Embeds for command replies
- [ ] Permission checks for commands that change data
- [ ] Reminders 7 days, 2 days and 12 hours before each deadline
- [ ] Timetable with odd/even weeks
- [ ] Tests and CI
- [ ] Docker deployment
- [ ] AI-powered features (scope to be decided)
