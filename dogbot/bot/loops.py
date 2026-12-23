import asyncio
import logging
from datetime import date

import discord
from discord.ext import tasks

from dogbot import settings
from dogbot.gamenight.messages import gamenight_message
from dogbot.gamenight.sheet import fetch_next_gamenight
from dogbot.images.picker import pick_daily_image

from .bot_instance import bot
from .helpers import resolve_channel

logger = logging.getLogger(__name__)


@tasks.loop(time=settings.DAILY_PICTURE_TIME)
async def daily_pistouche():
    logger.info("daily_pistouche triggered")

    channel = await resolve_channel(bot, settings.DISCORD_PIC_CHANNEL, "DISCORD_PIC_CHANNEL")
    if channel is None:
        return

    pick = pick_daily_image()
    if pick is None:
        return

    try:
        await channel.send(content=pick.message, file=discord.File(pick.path))
        logger.info("Sent image successfully: %s", pick.path.name)
    except Exception:
        logger.exception("Failed to send image: %s", pick.path.name)


@tasks.loop(time=settings.GAMENIGHT_TIME)
async def gamenight_tracker():
    logger.info("gamenight_tracker triggered")

    channel = await resolve_channel(bot, settings.DISCORD_GAMENIGHT_CHANNEL, "DISCORD_GAMENIGHT_CHANNEL")
    if channel is None:
        return

    sheet_id = settings.GAMENIGHT_SHEET_ID
    if not sheet_id:
        logger.error("GAMENIGHT_SHEET_ID is not set")
        return

    try:
        next_gamenight = await asyncio.to_thread(fetch_next_gamenight, sheet_id)
    except Exception:
        logger.exception("Failed to read the game night sheet")
        return

    if next_gamenight is None:
        logger.warning("The game night cell is empty, nothing to announce")
        return

    try:
        await channel.send(content=gamenight_message(next_gamenight, date.today()))
        logger.info("Sent game night message")
    except Exception:
        logger.exception("Failed to send game night message")
