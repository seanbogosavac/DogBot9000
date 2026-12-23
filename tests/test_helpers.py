
from dogbot.bot.helpers import resolve_channel
from tests.conftest import run


class FakeBot:
    def __init__(self, cached=None, fetched=None, fetch_error=None):
        self.cached, self.fetched, self.fetch_error = cached, fetched, fetch_error
        self.fetch_calls = 0

    def get_channel(self, channel_id):
        return self.cached

    async def fetch_channel(self, channel_id):
        self.fetch_calls += 1
        if self.fetch_error:
            raise self.fetch_error
        return self.fetched


def test_a_cached_channel_is_used_without_calling_the_api():
    bot = FakeBot(cached="cached")
    assert run(resolve_channel(bot, 1, "X")) == "cached"
    assert bot.fetch_calls == 0


def test_an_uncached_channel_is_fetched():
    bot = FakeBot(fetched="fetched")
    assert run(resolve_channel(bot, 1, "X")) == "fetched"
    assert bot.fetch_calls == 1


def test_a_failing_fetch_gives_none():
    assert run(resolve_channel(FakeBot(fetch_error=RuntimeError("404")), 1, "X")) is None


def test_an_unconfigured_channel_gives_none_without_calling_the_api():
    bot = FakeBot(fetched="fetched")
    assert run(resolve_channel(bot, None, "X")) is None
    assert bot.fetch_calls == 0
