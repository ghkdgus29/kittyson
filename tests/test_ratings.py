from datetime import date
from uuid import UUID, uuid4

import pytest

from kittyson import clock
from kittyson.db import Database
from kittyson.quotes import Quote, QuoteStore
from kittyson.ratings import Ratings, Side

DAYS = [date(2026, 11, n) for n in (8, 9, 10, 11)]
A, B, C = uuid4(), uuid4(), uuid4()


async def test_a_voter_has_one_vote_which_can_be_changed_and_taken_back(db: Database, ratings: Ratings):
    async def after(voter: UUID, side: Side | None) -> dict[str, int]:
        await ratings.vote(DAYS[0], "cat", voter, side)
        return {row["side"]: row["n"] for row in await db.all("SELECT side, count(*) AS n FROM votes GROUP BY side")}

    assert await after(A, "up") == {"up": 1}
    assert await after(A, "up") == {"up": 1}  # sent again: the answer to the first may have been lost
    assert await after(B, "up") == {"up": 2}
    assert await after(A, "down") == {"up": 1, "down": 1}
    assert await after(A, None) == {"up": 1}
    assert await after(C, None) == {"up": 1}  # nobody can take back a vote of another


async def test_taste_is_the_majority_newest_first_and_a_tie_says_nothing(db: Database, ratings: Ratings):
    for day in DAYS[:3]:
        await QuoteStore(db).save(Quote(day=day, line="말", by="누구"))
    for day in DAYS:  # the last has votes but no quote
        await ratings.vote(day, "quote", A, "up")
    await ratings.vote(DAYS[1], "quote", B, "down")

    async def rated() -> tuple[list[date], list[date]]:
        taste = await ratings.taste("quote", Quote)
        return [quote.day for quote in taste.liked], [quote.day for quote in taste.disliked]

    assert await rated() == ([DAYS[2], DAYS[0]], [])
    await ratings.vote(DAYS[1], "quote", C, "down")
    await ratings.vote(DAYS[0], "cat", B, "down")  # not about the quote
    assert await rated() == ([DAYS[2], DAYS[0]], [DAYS[1]])


async def test_taste_goes_up_to_yesterday(db: Database, ratings: Ratings, monkeypatch: pytest.MonkeyPatch):
    for day in DAYS:
        await QuoteStore(db).save(Quote(day=day, line="말", by="누구"))
        await ratings.vote(day, "quote", A, "up")
    monkeypatch.setattr(clock, "today", lambda tz: DAYS[2])  # which can still be voted on
    assert [quote.day for quote in (await ratings.taste("quote", Quote)).liked] == [DAYS[1], DAYS[0]]
