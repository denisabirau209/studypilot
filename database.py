from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncIterator

import aiosqlite

DB_PATH = "studypilot.db"


@asynccontextmanager
async def get_connection() -> AsyncIterator[aiosqlite.Connection]:
    """Open a database connection with foreign key enforcement enabled."""
    async with aiosqlite.connect(DB_PATH) as db:
        # SQLite ignores foreign keys unless explicitly enabled, per connection
        await db.execute("PRAGMA foreign_keys = ON")
        yield db


async def init_db() -> None:
    """Create tables if they don't exist. Called once at startup."""
    async with get_connection() as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS subjects (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                name     TEXT    NOT NULL,
                code     TEXT,
                UNIQUE(guild_id, name)
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS deadlines (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id   INTEGER NOT NULL,
                subject_id INTEGER NOT NULL,
                title      TEXT    NOT NULL,
                due_at     TEXT    NOT NULL,  -- UTC, ISO 8601, so text sorting is chronological
                added_by   INTEGER NOT NULL,
                notif_7d   INTEGER DEFAULT 0,  -- idempotency flags: prevent duplicate
                notif_2d   INTEGER DEFAULT 0,  -- reminders after a restart
                notif_12h  INTEGER DEFAULT 0,
                FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                guild_id            INTEGER PRIMARY KEY,
                reminder_channel_id INTEGER
            )
        """)

        await db.commit()


# subjects

async def add_subject(guild_id: int, name: str, code: str | None = None) -> int | None:
    """Add a subject. Returns its id, or None if it already exists."""
    async with get_connection() as db:
        try:
            cursor = await db.execute(
                "INSERT INTO subjects (guild_id, name, code) VALUES (?, ?, ?)",
                (guild_id, name, code)
            )
            await db.commit()
            return cursor.lastrowid
        except aiosqlite.IntegrityError:
            return None


async def get_subjects(guild_id: int) -> list[dict]:
    """All subjects for a guild, alphabetically."""
    async with get_connection() as db:
        db.row_factory = aiosqlite.Row  # access columns by name instead of index
        cursor = await db.execute(
            "SELECT * FROM subjects WHERE guild_id = ? ORDER BY name",
            (guild_id,)
        )
        return [dict(r) for r in await cursor.fetchall()]


async def get_subject_by_name(guild_id: int, name: str) -> dict | None:
    """Look up a subject by exact name. None if not found."""
    async with get_connection() as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM subjects WHERE guild_id = ? AND name = ?",
            (guild_id, name)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def delete_subject(guild_id: int, name: str) -> bool:
    """Delete a subject and all its deadlines. True if one was removed, False if not found."""
    async with get_connection() as db:
        cursor = await db.execute(
            "DELETE FROM subjects WHERE guild_id = ? AND name = ?",
            (guild_id, name)
        )
        await db.commit()
        return cursor.rowcount > 0

# deadlines

async def add_deadline(guild_id: int, subject_id: int, title: str,
                       due_at: str, added_by: int) -> int:
    """Add a deadline. Returns its id.

    due_at must be in UTC, formatted as YYYY-MM-DDTHH:MM:SS+00:00.
    Use time_utils.local_to_utc() to build it from a local time.
    """
    async with get_connection() as db:
        cursor = await db.execute(
            """INSERT INTO deadlines (guild_id, subject_id, title, due_at, added_by)
               VALUES (?, ?, ?, ?, ?)""",
            (guild_id, subject_id, title, due_at, added_by)
        )
        await db.commit()
        return cursor.lastrowid


async def get_deadlines(guild_id: int, upcoming_only: bool = True) -> list[dict]:
    """Deadlines for a guild, with the subject name joined in."""
    # The JOIN avoids an N+1 query: one call instead of one per deadline.
    query = """
        SELECT d.*, s.name AS subject
        FROM deadlines d
        JOIN subjects s ON d.subject_id = s.id
        WHERE d.guild_id = ?
    """
    params: list[int | str] = [guild_id]
    if upcoming_only:
        # same format as the stored values, so comparing as text is correct
        query += " AND d.due_at >= ?"
        params.append(datetime.now(timezone.utc).isoformat(timespec="seconds"))
    query += " ORDER BY d.due_at"

    async with get_connection() as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(query, params)
        return [dict(r) for r in await cursor.fetchall()]


async def delete_deadline(guild_id: int, deadline_id: int) -> bool:
    """Delete a deadline. True if one was removed, False if not found."""
    async with get_connection() as db:
        # guild_id in the WHERE acts as an authorization check:
        # knowing an id from another server isn't enough to delete it
        cursor = await db.execute(
            "DELETE FROM deadlines WHERE id = ? AND guild_id = ?",
            (deadline_id, guild_id)
        )
        await db.commit()
        return cursor.rowcount > 0


# settings

async def set_reminder_channel(guild_id: int, channel_id: int) -> None:
    """Set the channel reminders are posted to. Insert or update in one atomic call."""
    async with get_connection() as db:
        await db.execute(
            """INSERT INTO settings (guild_id, reminder_channel_id) VALUES (?, ?)
               ON CONFLICT(guild_id) DO UPDATE SET reminder_channel_id = ?""",
            (guild_id, channel_id, channel_id)
        )
        await db.commit()


async def get_reminder_channel(guild_id: int) -> int | None:
    """Configured channel id, or None if the guild hasn't set one up."""
    async with get_connection() as db:
        cursor = await db.execute(
            "SELECT reminder_channel_id FROM settings WHERE guild_id = ?",
            (guild_id,)
        )
        row = await cursor.fetchone()
        return row[0] if row else None