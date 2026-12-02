import logging
import os
import discord
from discord.ext import commands
from dotenv import load_dotenv

import database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

load_dotenv() #looks for the .env file and accesses the variables
TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID"))

intents = discord.Intents.default()
intents.members = True

class StudyPilot(commands.Bot):
    def __init__(self) -> None:
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self) -> None:
        #the tables must exist before any cog can query them
        await database.init_db()
        #loads all the features from the cogs/ file
        #runs once before the bot connects
        for file in os.listdir("./cogs"):
            if file.endswith(".py") and not file.startswith("_"):
                await self.load_extension(f"cogs.{file[:-3]}")
        #command sync
        guild = discord.Object(id=GUILD_ID)
        self.tree.copy_global_to(guild=guild)
        await self.tree.sync(guild=guild)
        logger.info("Commands synced")


    async def on_ready(self) -> None:
        logger.info("%s has connected to Discord!", self.user)

bot = StudyPilot()
#log_handler=None: discord.py would otherwise add its own handler and print its logs twice
bot.run(TOKEN, log_handler=None)
