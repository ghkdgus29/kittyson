"""Picks a day's photo out of what the sources found.

Each source (pixabay.py, wikimedia.py) searches in an order of its own. The next few photos
not seen yet are downloaded, beginning with a different source each day. Claude is shown
them next to the photos people liked and those they disliked, and chooses one (check.py).
While nothing is rated it is simply the first that is a cat.

What is not a cat, or would be disliked for the reason others were, is skipped for good. The
other photos that were not chosen are there again the next time.
"""

import logging
import random
from collections.abc import AsyncGenerator
from contextlib import aclosing
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol

import httpx

from kittyson.cats.check import Checker
from kittyson.cats.daily import Cat, CatStore, Photo
from kittyson.credit import Credit
from kittyson.ratings import Taste

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Candidate:
    """A photo a source found, not downloaded yet."""

    source: str
    id: str        # unique among all sources
    url: str
    credit: Credit


class Source(Protocol):
    key: str

    def search(self) -> AsyncGenerator[Candidate, None]:
        """Every photo there is, best first, always in the same order. Asks for more as it is read on."""
        ...


class PhotoPicker:
    PHOTOS = 5    # new photos Claude chooses among
    EXAMPLES = 5  # liked photos, and disliked ones, that Claude is shown

    def __init__(self, client: httpx.AsyncClient, sources: list[Source], checker: Checker, store: CatStore):
        self._client = client
        self._sources = sources
        self._checker = checker
        self._store = store

    async def pick(self, day: date, taste: Taste[Cat]) -> Photo:
        photos = await self._download(await self._candidates(day, await self._store.seen()))
        if not photos:
            raise LookupError("no new photo could be had")
        choice = await self._checker.choose(
            [photo.data for photo in photos], self._examples(taste.liked), self._examples(taste.disliked)
        )
        for n in choice.passed:
            await self._store.skip(photos[n].id)
        if choice.best is None:
            raise LookupError(f"no cat among the {len(photos)} photos looked at: {choice.why}")
        log.info("chose 1 of %s photos, passed over %s: %s", len(photos), len(choice.passed), choice.why)
        return photos[choice.best]

    async def _candidates(self, day: date, seen: set[str]) -> list[Candidate]:
        """The next photos of every source, those of the day's first source first. One that fails is left out."""
        turn = day.toordinal() % len(self._sources)
        found: list[Candidate] = []
        errors: list[str] = []
        for source in self._sources[turn:] + self._sources[:turn]:
            new: list[Candidate] = []
            try:
                async with aclosing(source.search()) as search:
                    async for candidate in search:
                        if candidate.id not in seen:
                            new.append(candidate)
                        if len(new) == self.PHOTOS:
                            break
            except Exception as exc:
                log.warning("%s search failed: %r", source.key, exc)
                errors.append(f"{source.key}: {exc}")
            found += new
        if errors and not found:
            raise RuntimeError("; ".join(errors))
        return found

    async def _download(self, candidates: list[Candidate]) -> list[Photo]:
        """The first PHOTOS that can be downloaded."""
        photos: list[Photo] = []
        for one in candidates:
            try:
                r = await self._client.get(one.url, timeout=20, follow_redirects=True)
                r.raise_for_status()
            except httpx.HTTPError as exc:
                log.warning("%s photo %s not downloaded: %s", one.source, one.id, exc)
                continue
            photos.append(Photo(source=one.source, id=one.id, data=r.content, credit=one.credit))
            if len(photos) == self.PHOTOS:
                break
        return photos

    def _examples(self, cats: list[Cat]) -> list[Path]:
        """Photos of some of the cats, others each time, so that the older ones count as well."""
        photos = [cat.photo for cat in cats if cat.photo.exists()]
        return random.sample(photos, min(len(photos), self.EXAMPLES))
