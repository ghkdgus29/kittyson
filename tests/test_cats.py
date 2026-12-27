from datetime import date
from uuid import uuid4

import pytest
from PIL import Image

from kittyson.cats import CatStore, DailyCat, NoCat, Photo
from kittyson.config import settings
from kittyson.credit import Credit
from kittyson.db import Database
from kittyson.images import square
from kittyson.ratings import Ratings
from tests.conftest import FakePicker, make_jpeg

DAY = date(2026, 11, 11)
YESTERDAY = date(2026, 11, 10)


def daily(db: Database, picker: FakePicker, size: int = 64) -> DailyCat:
    return DailyCat(picker, CatStore(db), Ratings(db, settings.tz), size)


def test_square_crops_center_to_size():
    img = square(make_jpeg(640, 480), 256)
    assert img.size == (256, 256)


async def test_a_made_cat_is_a_square_photo_and_a_row(db: Database, jpeg_bytes: bytes):
    cats = daily(db, FakePicker(Photo(source="fake", id="42", data=jpeg_bytes)), size=128)
    await cats.make(DAY)
    cat = await cats.get(DAY)
    assert (cat.day, cat.source, cat.photo_id) == (DAY, "fake", "42")
    assert cat.photo == settings.data_dir / "cats" / "daily" / "2026-11-11.jpg"
    assert Image.open(cat.photo).size == (128, 128)


async def test_a_day_is_made_once_and_stays_the_same_after_a_restart(db: Database):
    picker = FakePicker()
    cats = daily(db, picker)
    await cats.make(DAY)
    await cats.make(DAY)
    assert len(picker.tastes) == 1

    again = daily(db, picker)
    await again.make(DAY)
    assert len(picker.tastes) == 1 and await again.get(DAY) == await cats.get(DAY)


async def test_the_theme_is_read_off_the_photo(db: Database):
    cats = daily(db, FakePicker(Photo(source="fake", id="1", data=make_jpeg(color=(250, 250, 250)))))
    await cats.make(DAY)
    assert (await cats.get(DAY)).theme.mode == "dark"  # a white photo wants dark letters


async def test_every_photo_used_or_skipped_so_far_is_known(db: Database):
    store, cats = CatStore(db), daily(db, FakePicker())
    assert await store.seen() == set()
    await cats.make(YESTERDAY)
    await cats.make(DAY)
    for photo_id in ("8", "9", "9", "1"):  # one again, and one that was used after all
        await store.skip(photo_id)
    assert await store.seen() == {"1", "2", "8", "9"}


async def test_a_day_without_a_cat_is_an_error_whatever_the_days_around_it_have(db: Database):
    cats = daily(db, FakePicker(Photo(source="fake", id="1", data=make_jpeg()), RuntimeError("down")))
    await cats.make(YESTERDAY)
    with pytest.raises(RuntimeError):
        await cats.make(DAY)

    with pytest.raises(NoCat, match="no cat for 2026-11-11"):
        await cats.get(DAY)
    assert (await cats.get(YESTERDAY)).photo.exists()


async def test_where_the_photo_is_from_and_whom_it_is_from_is_kept(db: Database, jpeg_bytes: bytes):
    credit = Credit(name="누구 / 어디", url="https://example.com/1", license="CC BY 4.0")
    cats = daily(db, FakePicker(Photo(source="wikimedia", id="c1", data=jpeg_bytes, credit=credit)))
    await cats.make(DAY)
    cat = await cats.get(DAY)
    assert (cat.source, cat.credit) == ("wikimedia", credit)


async def test_the_picker_is_told_which_cats_were_liked(db: Database, ratings: Ratings):
    picker = FakePicker()
    cats = daily(db, picker)
    days = [date(2026, 11, n) for n in (8, 9, 10)]
    for day, kind, side in zip(days, ("cat", "cat", "quote"), ("up", "down", "up"), strict=True):
        await cats.make(day)
        await ratings.vote(day, kind, uuid4(), side)

    await cats.make(DAY)
    taste = picker.tastes[-1]
    assert (taste.liked, taste.disliked) == ([await cats.get(days[0])], [await cats.get(days[1])])
