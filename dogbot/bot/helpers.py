import logging

from discord.ext import commands

logger = logging.getLogger(__name__)


async def resolve_channel(bot: commands.Bot, channel_id: int | None, setting_name: str):
    """The channel from the cache, or from the Discord API when it is not cached.

    Returns None (after logging why) when the id is not configured or cannot be fetched.
    """
    if channel_id is None:
        logger.error("%s is missing or is not a numeric channel id", setting_name)
        return None

    channel = bot.get_channel(channel_id)
    if channel is not None:
        logger.debug("Channel retrieved from cache: %s", channel_id)
        return channel

    logger.debug("Channel not found in cache, fetching from API...")
    try:
        channel = await bot.fetch_channel(channel_id)
    except Exception as e:
        logger.error("Failed to fetch channel %s: %s", channel_id, e)
        return None
    logger.info("Channel fetched successfully: %s", channel_id)
    return channel
