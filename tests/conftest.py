from datetime import date
from io import BytesIO
from pathlib import Path

import psycopg
import pytest
from PIL import Image

from kittyson.cats import Cat, Photo
from kittyson.config import settings
from kittyson.db import Database
from kittyson.quotes import Quote
from kittyson.ratings import Ratings, Taste

SERVER = "postgresql://kittyson:kittyson@localhost:5433"  # docker-compose.dev.yml
TEST_DB = f"{SERVER}/kittyson_test"


def make_jpeg(w: int = 640, h: int = 480, color=(200, 120, 60)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (w, h), color).save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture(autouse=True)
def nothing_real(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """No test may reach Claude, a photo source, Telegram or the real data, whatever this machine's .env holds.
    A test that needs an answer puts its own fake in."""

    def refuse(**kwargs):
        raise AssertionError("a test tried to call Claude")

    monkeypatch.setattr("kittyson.claude.query", refuse)
    monkeypatch.setattr(settings, "database_url", TEST_DB)
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "pixabay_key", "")
    monkeypatch.setattr(settings, "admin_token", "")
    monkeypatch.setattr(settings, "telegram_token", "")
    monkeypatch.setattr(settings, "telegram_chat", "")


@pytest.fixture
def jpeg_bytes() -> bytes:
    return make_jpeg()


class FakePicker:
    """Hands out the photos it was given, one a call. An exception in their place is raised.
    Given none, it has a new photo every time."""

    def __init__(self, *answers: Photo | Exception):
        self.answers = list(answers)
        self.endless = not answers
        self.tastes: list[Taste[Cat]] = []  # what each call was told of the rated cats

    async def pick(self, day: date, taste: Taste[Cat]) -> Photo:
        self.tastes.append(taste)
        if self.endless:
            return Photo(source="fake", id=str(len(self.tastes)), data=make_jpeg())
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


class FakeWriter:
    """Writes the quotes it was given, one a call. An exception in their place is raised.
    Given none, it writes the same quote every time."""

    LINE = "수요일의 반은 이미 내 편이다"
    BY = "아무개"

    def __init__(self, *answers: str | Exception):
        self.answers = list(answers)
        self.endless = not answers
        self.calls: list[tuple[date, list[Quote], Taste[Quote]]] = []

    async def write(self, day: date, past: list[Quote], taste: Taste[Quote]) -> Quote:
        self.calls.append((day, past, taste))
        answer = self.LINE if self.endless else self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return Quote(day=day, line=answer, by=self.BY)


@pytest.fixture(scope="session")
def test_db() -> None:
    """A database of the tests' own, next to the one the app uses on this machine."""
    try:
        with psycopg.connect(f"{SERVER}/postgres", autocommit=True, connect_timeout=5) as conn:
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname = 'kittyson_test'").fetchone():
                conn.execute("CREATE DATABASE kittyson_test")
    except psycopg.OperationalError as exc:
        pytest.exit(f"PostgreSQL is needed: docker compose -f docker-compose.dev.yml up -d --wait\n{exc}", 1)


@pytest.fixture
def empty_db(test_db: None) -> None:
    with psycopg.connect(TEST_DB, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS cats, skipped_photos, quotes, votes")


@pytest.fixture
async def db(empty_db: None):
    db = Database(TEST_DB)
    await db.open()
    yield db
    await db.close()


@pytest.fixture
def ratings(db: Database) -> Ratings:
    return Ratings(db, settings.tz)
