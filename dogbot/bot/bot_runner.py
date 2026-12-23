import asyncio
import logging

from dogbot.images.importer import import_all_images

from .bot_instance import bot
from .loops import daily_pistouche, gamenight_tracker

logger = logging.getLogger(__name__)


@bot.event
async def on_ready():
    # on_ready fires again after a reconnection: only start everything once
    if not daily_pistouche.is_running():
        await asyncio.to_thread(import_all_images)
        daily_pistouche.start()
        gamenight_tracker.start()
        logger.info("DogBot9000 up and running (logged in as %s)", bot.user)
