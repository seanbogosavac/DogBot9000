import logging
from collections.abc import Awaitable, Callable
from datetime import date, datetime, time

import discord
from discord.ext import tasks

from dogbot import settings, state
from dogbot.gamenight.messages import gamenight_message
from dogbot.gamenight.sheet import fetch_next_gamenight
from dogbot.images.picker import mark_posted, pick_daily_image

from .bot_instance import bot
from .helpers import resolve_channel, send_alert

logger = logging.getLogger(__name__)

PICTURE_JOB = "picture"
GAMENIGHT_JOB = "gamenight"


def now() -> datetime:
    return datetime.now(settings.TIMEZONE)


def today() -> date:
    return now().date()


async def post_daily_picture() -> None:
    if state.last_post_date(PICTURE_JOB) == today():
        logger.info("The picture of the day was already posted")
        return

    channel = await resolve_channel(bot, settings.DISCORD_PIC_CHANNEL, "DISCORD_PIC_CHANNEL")
    if channel is None:
        return

    # A picture that cannot be sent (e.g. too big for Discord) must not ruin the day: try another.
    failed: set[str] = set()
    for _ in range(settings.POST_ATTEMPTS):
        pick = pick_daily_image(skip=failed)
        if pick is None:
            await send_alert(bot, "No picture to post today: the picture folder is empty.")
            return
        try:
            await channel.send(content=pick.message, file=discord.File(pick.path))
        except Exception:
            logger.exception("Failed to send image: %s", pick.path.name)
            failed.add(pick.path.name)
            continue
        logger.info("Sent image successfully: %s", pick.path.name)
        mark_posted(pick)
        state.record_post(PICTURE_JOB, today())
        return

    await send_alert(bot, f"The picture of the day could not be sent ({', '.join(sorted(failed))}). See the logs.")


async def post_gamenight() -> None:
    if state.last_post_date(GAMENIGHT_JOB) == today():
        logger.info("The game night message was already posted")
        return

    channel = await resolve_channel(bot, settings.DISCORD_GAMENIGHT_CHANNEL, "DISCORD_GAMENIGHT_CHANNEL")
    if channel is None:
        return

    sheet_id = settings.GAMENIGHT_SHEET_ID
    if not sheet_id:
        logger.error("GAMENIGHT_SHEET_ID is not set")
        return

    try:
        next_gamenight = await fetch_next_gamenight(sheet_id)
    except Exception:
        logger.exception("Failed to read the game night sheet")
        await send_alert(bot, "The game night sheet could not be read. See the logs.")
        return

    if next_gamenight is None:
        logger.warning("The game night cell is empty, nothing to announce")
        await send_alert(bot, "The game night cell of the sheet is empty: nothing to announce today.")
        return

    try:
        await channel.send(content=gamenight_message(next_gamenight, today()))
    except Exception:
        logger.exception("Failed to send game night message")
        await send_alert(bot, "The game night message could not be sent. See the logs.")
        return
    logger.info("Sent game night message")
    state.record_post(GAMENIGHT_JOB, today())


@tasks.loop(time=settings.DAILY_PICTURE_TIME)
async def daily_pistouche():
    logger.info("daily_pistouche triggered")
    await post_daily_picture()


@tasks.loop(time=settings.GAMENIGHT_TIME)
async def gamenight_tracker():
    logger.info("gamenight_tracker triggered")
    await post_gamenight()


async def catch_up_missed_posts() -> None:
    """Post what was missed while the bot was down (e.g. a redeployment over the posting time).

    Only a day that follows a previous post is caught up, so the first start of a fresh install
    does not post on its own.
    """
    current = now()
    jobs: list[tuple[str, time, Callable[[], Awaitable[None]]]] = [
        (PICTURE_JOB, settings.DAILY_PICTURE_TIME, post_daily_picture),
        (GAMENIGHT_JOB, settings.GAMENIGHT_TIME, post_gamenight),
    ]
    for job, scheduled, post in jobs:
        last = state.last_post_date(job)
        if last is not None and last < current.date() and current.time() >= scheduled.replace(tzinfo=None):
            logger.info("Catching up the missed %s post (last one on %s)", job, last)
            await post()
