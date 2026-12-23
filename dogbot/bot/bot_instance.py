import logging

import discord

from dogbot.web.server import start_web_server

logger = logging.getLogger(__name__)


class DogBot(discord.Client):
    web_runner = None

    async def setup_hook(self) -> None:
        # The web page is started before the bot connects; a failure there does not stop the bot.
        self.web_runner = await start_web_server()

    async def close(self) -> None:
        if self.web_runner is not None:
            try:
                await self.web_runner.cleanup()
            except Exception:
                logger.exception("Could not stop the web page cleanly")
        await super().close()


# Only the guilds are needed (the channel cache): the bot sends messages and reads none.
bot = DogBot(intents=discord.Intents(guilds=True))
