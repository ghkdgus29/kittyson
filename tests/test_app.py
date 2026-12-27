import asyncio
import re
import time
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from kittyson import clock, deps
from kittyson.cats import CatStore, DailyCat, Photo
from kittyson.config import settings
from kittyson.db import Database
from kittyson.main import app
from kittyson.quotes import DailyQuote, QuoteStore
from kittyson.ratings import Ratings
from tests.conftest import FakePicker, FakeWriter, make_jpeg

WIDGET_KEYS = ["time", "date", "weekday", "weather", "quote", "by"]
WEATHER = "☁️ 11° ↑14 ↓6"


class FakeWeather:
    async def line(self) -> str:
        return WEATHER


def today() -> date:
    return clock.today(settings.tz)


def make(day: date, quote: bool = True) -> None:
    """Make the day's cat and quote, as the scheduler would have before a request."""

    async def both():
        db = Database(settings.database_url)
        await db.open()
        ratings = Ratings(db, settings.tz)
        await DailyCat(FakePicker(), CatStore(db), ratings, 64).make(day)
        if quote:
            await DailyQuote(FakeWriter(), QuoteStore(db), ratings).make(day)
        await db.close()

    asyncio.run(both())


def rows(sql: str) -> list[tuple]:
    with psycopg.connect(settings.database_url) as conn:
        return conn.execute(sql).fetchall()


def nothing_can_be_made(monkeypatch: pytest.MonkeyPatch) -> None:
    down = [RuntimeError("down")] * 2  # late in the evening the scheduler asks for two days
    monkeypatch.setattr(deps, "cat_picker", lambda: FakePicker(*down))
    monkeypatch.setattr(deps, "quote_writer", lambda: FakeWriter(*down))


@pytest.fixture
def data(empty_db: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """An empty database and data folder, and fakes in place of all that reaches outside."""
    monkeypatch.setattr(deps, "cat_picker", FakePicker)
    monkeypatch.setattr(deps, "quote_writer", FakeWriter)
    monkeypatch.setattr(deps, "notifier", lambda: None)
    app.dependency_overrides[deps.get_weather_service] = FakeWeather
    yield tmp_path
    app.dependency_overrides.clear()


@pytest.fixture
def client(data: Path):
    make(today())
    with TestClient(app) as c:
        yield c


def test_today_is_the_lines_and_the_cat_in_one_answer(client: TestClient):
    r = client.get("/api/today")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert list(body) == ["widget", "cat", "quote"]

    widget = body["widget"]
    assert list(widget) == WIDGET_KEYS
    assert re.fullmatch(r"\d{2}:\d{2}:\d{2}", widget["time"])
    assert widget["date"] == today().isoformat()
    assert widget["weather"] == WEATHER
    assert (widget["quote"], widget["by"]) == (FakeWriter.LINE, FakeWriter.BY)

    cat = body["cat"]
    assert list(cat) == ["day", "source", "theme", "credit"]  # which photos were used or skipped stays on the server
    assert (cat["day"], cat["source"]) == (today().isoformat(), "fake")
    theme = cat["theme"]
    assert theme["mode"] in ("light", "dark")
    for key in ("punct", "key", "str", "halo"):
        assert re.fullmatch(r"#[0-9a-f]{6}", theme[key])
    assert 0 < theme["halo_alpha"] <= 1


def test_cat_photo_is_a_jpeg(client: TestClient):
    r = client.get("/cat/today.jpg")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"
    assert r.content[:2] == b"\xff\xd8"


def test_a_day_without_a_cat_is_an_error_even_with_one_the_day_before(data: Path, monkeypatch: pytest.MonkeyPatch):
    make(today() - timedelta(days=1))
    nothing_can_be_made(monkeypatch)
    with TestClient(app) as client:
        for path in ("/api/today", "/cat/today.jpg"):
            r = client.get(path)
            assert (r.status_code, r.json()) == (503, {"error": f"no cat for {today()}"})
            assert r.headers["cache-control"] == "no-store"
        assert vote(client) == 503
    assert rows("SELECT count(*) FROM cats") == [(1,)]  # a request makes nothing


def test_a_day_without_a_quote_is_an_error_too(data: Path, monkeypatch: pytest.MonkeyPatch):
    make(today() - timedelta(days=1))
    make(today(), quote=False)
    nothing_can_be_made(monkeypatch)
    with TestClient(app) as client:
        r = client.get("/api/today")
        assert (r.status_code, r.json()) == (503, {"error": f"no quote for {today()}"})
        assert r.headers["cache-control"] == "no-store"
        assert vote(client, kind="quote") == 503
        assert client.get("/cat/today.jpg").status_code == 200  # the cat is there


def test_started_with_nothing_the_app_makes_today_by_itself(data: Path):
    with TestClient(app) as client:
        for _ in range(200):
            r = client.get("/api/today")
            if r.status_code == 200:
                break
            time.sleep(0.01)
        body = r.json()
        assert body["cat"]["day"] == today().isoformat()
        assert body["widget"]["quote"] == FakeWriter.LINE


def vote(client: TestClient, **over) -> int:
    """A vote of someone new, unless `voter` says who."""
    body = {"kind": "cat", "day": today().isoformat(), "voter": str(uuid4()), "vote": "up", **over}
    return client.post("/api/rating", json=body).status_code


def saved() -> dict[tuple[str, str], int]:
    return {(kind, side): n for kind, side, n in rows("SELECT kind, side, count(*) FROM votes GROUP BY kind, side")}


def test_votes_on_the_cat_and_the_quote_are_summed(client: TestClient):
    assert client.get("/api/today").json()["quote"] == {"day": today().isoformat(), "source": "claude", "credit": None}
    assert [vote(client), vote(client), vote(client, vote="down"), vote(client, kind="quote", vote="down")] == [204] * 4
    assert saved() == {("cat", "up"): 2, ("cat", "down"): 1, ("quote", "down"): 1}


def test_a_vote_can_be_changed_and_taken_back(client: TestClient):
    me = str(uuid4())
    vote(client, voter=me)
    vote(client, voter=me, vote="down")
    assert saved() == {("cat", "down"): 1}
    vote(client, voter=me, vote=None)
    assert saved() == {}


def test_only_todays_can_be_rated(client: TestClient):
    yesterday, tomorrow = today() - timedelta(days=1), today() + timedelta(days=1)
    make(yesterday)
    make(tomorrow)
    assert vote(client, day=tomorrow.isoformat()) == 404
    assert vote(client, day=yesterday.isoformat()) == 404
    assert vote(client, kind="dog") == 422 and vote(client, vote="sideways") == 422
    assert vote(client, day="../../etc") == 422 and vote(client, voter="me") == 422


def test_a_day_that_failed_can_be_made_by_hand(data: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "admin_token", "secret")
    monkeypatch.setattr(deps.Scheduler, "start", lambda self: None)  # only what is made by hand
    photo = Photo(source="fake", id="1", data=make_jpeg())
    monkeypatch.setattr(deps, "cat_picker", lambda: FakePicker(RuntimeError("down"), photo))
    token = {"Authorization": "Bearer secret"}
    with TestClient(app) as client:
        r = client.post("/api/make", headers=token)
        assert (r.status_code, r.json()) == (502, {"day": str(today()), "failed": {"고양이": "RuntimeError: down"}})
        assert client.get("/api/today").status_code == 503
        for _ in range(2):  # the second finds everything there: the picker has no photo left to give
            r = client.post("/api/make", headers=token)
            assert (r.status_code, r.json()) == (200, {"day": str(today()), "failed": {}})
        assert client.get("/api/today").json()["cat"]["day"] == str(today())
        for days in (-1, 2):
            assert client.post(f"/api/make?day={today() + timedelta(days=days)}", headers=token).status_code == 400


def test_nobody_without_the_token_can_have_a_day_made(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    def status(**headers) -> int:
        return client.post("/api/make", headers=headers).status_code

    assert status() == status(authorization="Bearer ") == 401  # no token is set
    monkeypatch.setattr(settings, "admin_token", "secret")
    assert status() == status(authorization="Bearer wrong") == status(authorization="secret") == 401
    assert status(authorization="Bearer secret") == 200


def test_index_and_static(client: TestClient):
    assert "kittyson" in client.get("/").text
    assert "/api/today" in client.get("/static/app.js").text
    assert client.get("/healthz").json()["ok"] is True


def test_dependencies_are_built_once_and_dropped_on_shutdown(data: Path):
    built = (
        deps.get_scheduler, deps.get_daily_cat, deps.get_daily_quote, deps.get_ratings, deps.get_weather_service,
        deps.get_http_client, deps.get_db,
    )  # fmt: skip
    with TestClient(app):
        assert deps.get_daily_cat() is deps.get_daily_cat()
        assert deps.get_scheduler() is deps.get_scheduler()
        assert all(get.cache_info().currsize == 1 for get in built)
    assert all(get.cache_info().currsize == 0 for get in built)
