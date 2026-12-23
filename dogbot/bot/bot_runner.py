import logging

from dogbot.web.server import start_web_server

from .bot_instance import bot
from .loops import daily_pistouche, gamenight_tracker

logger = logging.getLogger(__name__)


@bot.event
async def setup_hook():
    await start_web_server()


@bot.event
async def on_ready():
    # on_ready fires again after a reconnection: only start everything once
    if not daily_pistouche.is_running():
        daily_pistouche.start()
        gamenight_tracker.start()
        logger.info("DogBot9000 up and running (logged in as %s)", bot.user)
