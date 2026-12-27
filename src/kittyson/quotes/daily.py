"""The quote of each day: one motivating line, with who said it.

Kept in the table quotes. A day's quote is made once, ahead of the day (scheduler.py), and does
not change after that. No quote comes twice: the writer (write.py) gets all the earlier ones, and
which of them people liked or not (ratings.py).
"""

import logging
from datetime import date
from typing import ClassVar, Protocol

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ValidationInfo, field_validator

from kittyson.credit import Credit
from kittyson.db import Database
from kittyson.ratings import Ratings, Taste

log = logging.getLogger(__name__)


class Quote(BaseModel):
    """A whole quote and the name of who said it, each short enough to sit well on the watch."""

    # Characters. On the 46 mm watch a quote this long takes three rows and a name this long one,
    # with the letters still at about 15 pt (17 pt for a quote of up to 27). A longer quote runs onto a fourth row, a longer name onto a second.
    LIMITS: ClassVar[dict[str, int]] = {"line": 36, "by": 9}

    day: date
    line: str
    by: str
    source: str = "claude"         # "claude": from Claude's own knowledge. Else where it was found
    credit: Credit | None = None   # the page it was found on

    @field_validator("line", "by")
    @classmethod
    def _plain_and_short(cls, text: str, info: ValidationInfo) -> str:
        text = text.strip().strip("\"'“”‘’").strip()
        assert info.field_name  # only None outside a model
        limit = cls.LIMITS[info.field_name]
        if not text or "\n" in text or '"' in text:
            raise ValueError(f"not a plain single line: {text!r}")
        if len(text) > limit:
            raise ValueError(f"{len(text)} characters, over {limit}: {text!r}")
        return text


class QuoteWriter(Protocol):
    async def write(self, day: date, past: list[Quote], taste: Taste[Quote]) -> Quote:
        """The day's quote, one not in `past`: the quotes of all the days before, newest first.
        Raises when there is none, or when it would not sit well in the widget (ValueError)."""
        ...


class NoQuote(LookupError):
    """The day has no quote: it is not made yet, or could not be made."""


class QuoteStore:
    def __init__(self, db: Database):
        self._db = db

    async def has(self, day: date) -> bool:
        return bool(await self._db.one("SELECT 1 FROM quotes WHERE day = %(day)s", {"day": day}))

    async def get(self, day: date) -> Quote:
        """The day's quote. Raises NoQuote when it has none."""
        row = await self._db.one("SELECT * FROM quotes WHERE day = %(day)s", {"day": day})
        if not row:
            raise NoQuote(f"no quote for {day}")
        return Quote.model_validate(row)

    async def before(self, day: date) -> list[Quote]:
        """The quotes of all the days before `day`, newest first."""
        rows = await self._db.all("SELECT * FROM quotes WHERE day < %(day)s ORDER BY day DESC", {"day": day})
        return [Quote.model_validate(row) for row in rows]

    async def save(self, quote: Quote) -> None:
        await self._db.run(
            """INSERT INTO quotes (day, line, by, source, credit)
               VALUES (%(day)s, %(line)s, %(by)s, %(source)s, %(credit)s)""",
            quote.model_dump() | {"credit": quote.credit and Jsonb(quote.credit.model_dump())},
        )


class DailyQuote:
    name = "명언"

    def __init__(self, writer: QuoteWriter, store: QuoteStore, ratings: Ratings):
        self._writer = writer
        self._store = store
        self._ratings = ratings

    async def get(self, day: date) -> Quote:
        """The day's quote. Raises NoQuote when it has none."""
        return await self._store.get(day)

    async def make(self, day: date) -> None:
        """Have the day's quote written and save it. Does nothing when the day has one."""
        if await self._store.has(day):
            return
        past = await self._store.before(day)
        quote = await self._writer.write(day, past, await self._ratings.taste("quote", Quote))
        await self._store.save(quote)
        log.info("quote of %s: %s (%s), from %s", day, quote.line, quote.by, quote.source)
