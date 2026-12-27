"""The cat of each day: one photo, cropped to a square, with the text colors that suit it.

Kept in the table cats, and the photo as data/cats/daily/YYYY-MM-DD.jpg. A day's cat is made
once, ahead of the day (scheduler.py), and does not change after that. No photo is used twice:
each cat keeps the id its photo has at the source, and a new photo is picked among the ids not
seen yet (pick.py), with an eye on what people thought of the earlier ones (ratings.py).
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol

from psycopg.types.json import Jsonb
from pydantic import BaseModel

from kittyson import theme as theming
from kittyson.config import settings
from kittyson.credit import Credit
from kittyson.db import Database
from kittyson.images import jpeg, square
from kittyson.ratings import Ratings, Taste
from kittyson.theme import Theme

log = logging.getLogger(__name__)


class Cat(BaseModel):
    day: date
    source: str                # where the photo came from: "pixabay", "wikimedia"
    photo_id: str              # the photo's id there
    credit: Credit | None = None
    theme: Theme = Theme()

    @property
    def photo(self) -> Path:
        return settings.cats_daily / f"{self.day}.jpg"


@dataclass(frozen=True)
class Photo:
    source: str
    id: str
    data: bytes                     # an image file, as downloaded
    credit: Credit | None = None


class Picker(Protocol):
    async def pick(self, day: date, taste: Taste[Cat]) -> Photo:
        """A cat photo not seen before. `taste`: the rated cats so far."""
        ...


class NoCat(LookupError):
    """The day has no cat: it is not made yet, or could not be made."""


class CatStore:
    def __init__(self, db: Database):
        self._db = db

    async def has(self, day: date) -> bool:
        return bool(await self._db.one("SELECT 1 FROM cats WHERE day = %(day)s", {"day": day}))

    async def get(self, day: date) -> Cat:
        """The day's cat. Raises NoCat when it has none."""
        row = await self._db.one("SELECT * FROM cats WHERE day = %(day)s", {"day": day})
        if not row:
            raise NoCat(f"no cat for {day}")
        return Cat.model_validate(row)

    async def save(self, cat: Cat) -> None:
        await self._db.run(
            """INSERT INTO cats (day, source, photo_id, credit, theme)
               VALUES (%(day)s, %(source)s, %(photo_id)s, %(credit)s, %(theme)s)""",
            cat.model_dump()
            | {"credit": cat.credit and Jsonb(cat.credit.model_dump()), "theme": Jsonb(cat.theme.model_dump())},
        )

    async def skip(self, photo_id: str) -> None:
        """Remember a photo that was looked at and passed over."""
        await self._db.run(
            "INSERT INTO skipped_photos (photo_id) VALUES (%(photo_id)s) ON CONFLICT DO NOTHING", {"photo_id": photo_id}
        )

    async def seen(self) -> set[str]:
        """Every photo id used or skipped so far."""
        rows = await self._db.all("SELECT photo_id FROM cats UNION SELECT photo_id FROM skipped_photos")
        return {row["photo_id"] for row in rows}


class DailyCat:
    name = "고양이"

    def __init__(self, picker: Picker, store: CatStore, ratings: Ratings, size: int):
        self._picker = picker
        self._store = store
        self._ratings = ratings
        self._size = size

    async def get(self, day: date) -> Cat:
        """The day's cat. Raises NoCat when it has none."""
        return await self._store.get(day)

    async def make(self, day: date) -> None:
        """Pick and save the day's cat. Does nothing when the day has one."""
        if await self._store.has(day):
            return
        photo = await self._picker.pick(day, await self._ratings.taste("cat", Cat))
        # Decoding, cropping and measuring a photo keeps a CPU busy: not on the event loop.
        cat = await asyncio.to_thread(self._crop, day, photo)
        await self._store.save(cat)  # after its photo: a saved cat always has one
        log.info("cat of %s: %s photo %s, %s text", day, cat.source, cat.photo_id, cat.theme.mode)

    def _crop(self, day: date, photo: Photo) -> Cat:
        """The day's cat, with the square cut out of the photo written to its file."""
        image = square(photo.data, self._size)
        cat = Cat(
            day=day,
            source=photo.source,
            photo_id=photo.id,
            credit=photo.credit,
            theme=theming.analyze(image),
        )
        cat.photo.parent.mkdir(parents=True, exist_ok=True)
        cat.photo.write_bytes(jpeg(image))
        return cat
