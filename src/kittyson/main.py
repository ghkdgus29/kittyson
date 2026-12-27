"""FastAPI app: the screen, the JSON, today's cat, and what people think of them.

The day's cat and quote are made ahead of the day (scheduler.py), and a request reads what is
there. Only POST /api/make makes them, for when the scheduler could not.

Started the same way everywhere: `uvicorn kittyson.main:app` (see README and Dockerfile).
"""

from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from kittyson import __version__, clock, deps, logs
from kittyson.cats import NoCat
from kittyson.config import settings
from kittyson.deps import DailyCatDep, DailyQuoteDep, RatingsDep, SchedulerDep, WeatherDep
from kittyson.quotes import NoQuote, Quote
from kittyson.schemas import Today, TodayCat, TodayQuote, Vote, Widget
from kittyson.weather import WeatherService

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logs.configure()
    await deps.startup()
    try:
        yield
    finally:
        await deps.shutdown()


app = FastAPI(title="kittyson", version=__version__, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(NoCat)
@app.exception_handler(NoQuote)
async def not_made(request: Request, exc: NoCat | NoQuote):
    return JSONResponse({"error": str(exc)}, status_code=503, headers={"Cache-Control": "no-store"})


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/healthz")
async def healthz():
    return {"ok": True, "meow": "🐱"}


async def lines(now: datetime, weather: WeatherService, quote: Quote) -> Widget:
    return Widget(
        time=clock.time_str(now),
        date=clock.date_str(now),
        weekday=clock.weekday_ko(now.date()),
        weather=await weather.line(),
        quote=quote.line,
        by=quote.by,
    )


@app.get("/api/today", response_model=Today)
async def today(weather: WeatherDep, cats: DailyCatDep, quotes: DailyQuoteDep):
    """All of today but the photo: the lines to draw, the cat with its text colors, and where both are from."""
    now = clock.now(settings.tz)
    cat, quote = await cats.get(now.date()), await quotes.get(now.date())
    body = Today(
        widget=await lines(now, weather, quote),
        cat=TodayCat(day=cat.day, source=cat.source, theme=cat.theme, credit=cat.credit),
        quote=TodayQuote(day=quote.day, source=quote.source, credit=quote.credit),
    )
    return JSONResponse(body.model_dump(mode="json"), headers={"Cache-Control": "no-store"})


@app.post("/api/rating", status_code=204)
async def rate(vote: Vote, ratings: RatingsDep, cats: DailyCatDep, quotes: DailyQuoteDep):
    """Keep a vote on today's cat or quote. Any other day's is refused."""
    today = clock.today(settings.tz)
    if vote.day != today:
        raise HTTPException(404, "only today's can be rated")
    await (cats if vote.kind == "cat" else quotes).get(today)  # raises when there is none to rate
    await ratings.vote(vote.day, vote.kind, vote.voter, vote.vote)


@app.post("/api/make", dependencies=[Depends(deps.admin)])
async def make(scheduler: SchedulerDep, day: date | None = None):
    """Make today's cat and quote now, or tomorrow's. What is there already stays as it is."""
    today = clock.today(settings.tz)
    day = day or today
    if day not in (today, today + timedelta(days=1)):
        raise HTTPException(400, "only today's and tomorrow's can be made")
    failed = await scheduler.make_once(day)
    return JSONResponse({"day": day.isoformat(), "failed": failed}, status_code=502 if failed else 200)


@app.get("/cat/today.jpg", include_in_schema=False)
async def cat_today(cats: DailyCatDep):
    cat = await cats.get(clock.today(settings.tz))
    return FileResponse(cat.photo, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=300"})
