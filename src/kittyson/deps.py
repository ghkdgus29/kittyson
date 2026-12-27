"""What the app is made of, built once and shared.

A route asks for what it needs by type, through FastAPI's Depends:

    async def today(weather: WeatherDep, cats: DailyCatDep, quotes: DailyQuoteDep): ...

The scheduler is given the same daily cat and daily quote, so what it makes is what the
routes read.

Tests put fakes in place of what reaches the outside: cat_picker, quote_writer and notifier
(monkeypatch on this module), and the weather (app.dependency_overrides).
"""

import secrets
from functools import lru_cache
from typing import Annotated

import httpx
from fastapi import Depends, Header, HTTPException

from kittyson import __version__
from kittyson.cats import CatStore, ClaudeCatChecker, DailyCat, PhotoPicker, Picker, Pixabay, Wikimedia
from kittyson.config import settings
from kittyson.db import Database
from kittyson.notify import Notifier, Telegram
from kittyson.quotes import (
    ClaudeQuoteWriter, DailyQuote, FoundQuoteWriter, QuoteStore, QuoteWriter, Turns, Wikiquote,
)  # fmt: skip
from kittyson.ratings import Ratings
from kittyson.scheduler import Scheduler
from kittyson.weather import WeatherService


@lru_cache
def get_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(headers={"User-Agent": f"kittyson/{__version__}"})


def cat_picker() -> Picker:
    client = get_http_client()
    sources = [Pixabay(client, settings.pixabay_key), Wikimedia(client)]
    return PhotoPicker(client, sources, ClaudeCatChecker(settings.cat_model), CatStore(get_db()))


def quote_writer() -> QuoteWriter:
    found = FoundQuoteWriter([Wikiquote(get_http_client())], settings.quote_model)
    return Turns([ClaudeQuoteWriter(settings.quote_model), found])


def notifier() -> Notifier | None:
    if settings.telegram_token and settings.telegram_chat:
        return Telegram(get_http_client(), settings.telegram_token, settings.telegram_chat)
    return None


@lru_cache
def get_weather_service() -> WeatherService:
    return WeatherService(get_http_client(), settings.lat, settings.lon, settings.tz, settings.weather_ttl_seconds)


@lru_cache
def get_db() -> Database:
    return Database(settings.database_url)


@lru_cache
def get_ratings() -> Ratings:
    return Ratings(get_db(), settings.tz)


@lru_cache
def get_daily_cat() -> DailyCat:
    return DailyCat(cat_picker(), CatStore(get_db()), get_ratings(), settings.cat_size)


@lru_cache
def get_daily_quote() -> DailyQuote:
    return DailyQuote(quote_writer(), QuoteStore(get_db()), get_ratings())


@lru_cache
def get_scheduler() -> Scheduler:
    return Scheduler([get_daily_cat(), get_daily_quote()], notifier(), settings.tz)


WeatherDep = Annotated[WeatherService, Depends(get_weather_service)]
DailyCatDep = Annotated[DailyCat, Depends(get_daily_cat)]
DailyQuoteDep = Annotated[DailyQuote, Depends(get_daily_quote)]
RatingsDep = Annotated[Ratings, Depends(get_ratings)]
SchedulerDep = Annotated[Scheduler, Depends(get_scheduler)]


def admin(authorization: Annotated[str, Header()] = "") -> None:
    """Lets only the one who knows settings.admin_token through. With no token set, nobody."""
    expected = f"Bearer {settings.admin_token}"
    if not settings.admin_token or not secrets.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(401, "the admin token is needed", headers={"WWW-Authenticate": "Bearer"})


async def startup() -> None:
    """Connect to the database, build everything before the first request, and start making the days."""
    await get_db().open()
    get_weather_service()
    get_scheduler().start()


async def shutdown() -> None:
    """Stop what is running and forget what was built. The next startup builds fresh ones."""
    await get_scheduler().stop()
    await get_http_client().aclose()
    await get_db().close()
    for built in (
        get_scheduler, get_daily_quote, get_daily_cat, get_ratings, get_db, get_weather_service,
        get_http_client,
    ):  # fmt: skip
        built.cache_clear()
