import logging
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

import database

logger = logging.getLogger(__name__)

MAX_NAME_LENGTH = 100
MAX_CODE_LENGTH = 20
# Discord rejects messages longer than this
MAX_MESSAGE_LENGTH = 2000

# Subject names are typed by users: never let them ping @everyone or a role
NO_MENTIONS = discord.AllowedMentions.none()


def normalize(text: str) -> str:
    """Trim both ends and collapse inner runs of whitespace into one space.

    "  Data   Structures " becomes "Data Structures", so the two can't
    end up as separate subjects.
    """
    return " ".join(text.split())


def display(text: str) -> str:
    """Escape Markdown so a name like *Math* is shown as typed, not in italics."""
    return discord.utils.escape_markdown(text)


def require_guild_id(interaction: discord.Interaction) -> int:
    """Return the server id. The group is guild-only, so it is always set."""
    if interaction.guild_id is None:
        raise RuntimeError("Subject command used outside a server")
    return interaction.guild_id


class Subjects(commands.Cog):
    """The /subject command group: add, list and remove a server's subjects."""

    subject = app_commands.Group(
        name="subject",
        description="Manage this server's subjects",
        guild_only=True,
    )

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @subject.command(name="add", description="Add a subject to this server")
    @app_commands.describe(
        name=f"Subject name (max {MAX_NAME_LENGTH} characters)",
        code=f"Optional course code, e.g. CS101 (max {MAX_CODE_LENGTH} characters)",
    )
    async def add(
        self,
        interaction: discord.Interaction,
        name: str,
        code: Optional[str] = None,
    ) -> None:
        guild_id = require_guild_id(interaction)
        name = normalize(name)
        # an empty or all-spaces code counts as no code
        code = normalize(code or "") or None

        if not name:
            await interaction.response.send_message(
                "The subject name can't be empty.", ephemeral=True
            )
            return
        if len(name) > MAX_NAME_LENGTH:
            await interaction.response.send_message(
                f"The subject name is too long: {len(name)} characters, "
                f"the limit is {MAX_NAME_LENGTH}.",
                ephemeral=True,
            )
            return
        if code is not None and len(code) > MAX_CODE_LENGTH:
            await interaction.response.send_message(
                f"The subject code is too long: {len(code)} characters, "
                f"the limit is {MAX_CODE_LENGTH}.",
                ephemeral=True,
            )
            return

        subject_id = await database.add_subject(guild_id, name, code)
        if subject_id is None:
            await interaction.response.send_message(
                f"**{display(name)}** already exists on this server.",
                ephemeral=True,
                allowed_mentions=NO_MENTIONS,
            )
            return

        logger.info(
            "Subject added: guild=%s id=%s name=%r code=%r by user=%s",
            guild_id, subject_id, name, code, interaction.user.id,
        )
        label = f"**{display(name)}**"
        if code:
            label += f" ({display(code)})"
        await interaction.response.send_message(
            f"Added subject {label}.", allowed_mentions=NO_MENTIONS
        )

    @subject.command(name="list", description="Show all subjects on this server")
    async def list_subjects(self, interaction: discord.Interaction) -> None:
        guild_id = require_guild_id(interaction)
        subjects = await database.get_subjects(guild_id)

        if not subjects:
            await interaction.response.send_message(
                "There are no subjects on this server yet. "
                "Add one with `/subject add`.",
                ephemeral=True,
            )
            return

        # SQLite's ORDER BY puts every uppercase letter before any lowercase one
        # ("Physics" before "algebra"), so sort again ignoring case
        subjects.sort(key=lambda subject: subject["name"].casefold())

        lines = [f"**Subjects on this server ({len(subjects)}):**"]
        for index, subject in enumerate(subjects):
            line = f"• {display(subject['name'])}"
            if subject["code"]:
                line += f" ({display(subject['code'])})"

            # Stay under Discord's limit; embeds with pages come in a later step
            remaining = len(subjects) - index
            footer = f"…and {remaining} more."
            if len("\n".join(lines + [line, footer])) > MAX_MESSAGE_LENGTH:
                lines.append(footer)
                break
            lines.append(line)

        await interaction.response.send_message(
            "\n".join(lines), allowed_mentions=NO_MENTIONS
        )

    @subject.command(name="remove", description="Remove a subject and all its deadlines")
    @app_commands.describe(name="Exact name of the subject to remove")
    async def remove(self, interaction: discord.Interaction, name: str) -> None:
        guild_id = require_guild_id(interaction)
        name = normalize(name)

        if not name:
            await interaction.response.send_message(
                "The subject name can't be empty.", ephemeral=True
            )
            return

        removed = await database.delete_subject(guild_id, name)
        if not removed:
            await interaction.response.send_message(
                f"There is no subject called **{display(name)}** on this server. "
                "Use `/subject list` to see the exact names.",
                ephemeral=True,
                allowed_mentions=NO_MENTIONS,
            )
            return

        logger.info(
            "Subject removed: guild=%s name=%r by user=%s",
            guild_id, name, interaction.user.id,
        )
        await interaction.response.send_message(
            f"Removed subject **{display(name)}** and all of its deadlines.",
            allowed_mentions=NO_MENTIONS,
        )

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ) -> None:
        """Log any unexpected error from this cog and tell the user privately."""
        command_name = interaction.command.qualified_name if interaction.command else "unknown"
        logger.error("Unexpected error in /%s", command_name, exc_info=error)

        message = "Something went wrong. Please try again in a moment."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            # the interaction may have expired; the error is already logged
            pass


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Subjects(bot))
