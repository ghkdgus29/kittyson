import base64
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import httpx
import pytest
from claude_agent_sdk import ResultMessage
from PIL import Image

from kittyson import claude
from kittyson.cats import Candidate, Cat, ClaudeCatChecker, PhotoPicker
from kittyson.cats.check import Choice
from kittyson.credit import Credit
from kittyson.ratings import Taste
from tests.conftest import make_jpeg

DAY = date.fromordinal(739000)  # even: the first of two sources begins
NO_TASTE = Taste[Cat]()


def picture(id: str) -> bytes:
    n = sum(id.encode()) % 256
    return make_jpeg(color=(n, n, n))


class ListSource:
    def __init__(self, key: str, ids: list[str], error: Exception | None = None):
        self.key = key
        self.ids = ids
        self.error = error

    async def search(self):
        for id in self.ids:
            yield Candidate(self.key, id, f"https://photos/{id}", Credit(name=id, url="https://x"))
        if self.error:
            raise self.error


class FakeChecker:
    """Gives the answers it was given, one a call. An exception in their place is raised. Given none, it takes the first photo."""

    def __init__(self, *answers: Choice | Exception):
        self.answers = list(answers)
        self.photos: list[list[bytes]] = []
        self.examples: list[tuple[list[Path], list[Path]]] = []

    async def choose(self, photos: list[bytes], liked: list[Path], disliked: list[Path]) -> Choice:
        self.photos.append(photos)
        self.examples.append((liked, disliked))
        answer = self.answers.pop(0) if self.answers else Choice(best=0)
        if isinstance(answer, Exception):
            raise answer
        return answer


class FakeStore:
    """The photos seen so far, without a database."""

    def __init__(self, *used: str):
        self.used = set(used)
        self.skipped: list[str] = []

    async def seen(self) -> set[str]:
        return self.used | set(self.skipped)

    async def skip(self, photo_id: str) -> None:
        self.skipped.append(photo_id)


def picker(
    *sources: ListSource,
    checker: FakeChecker | None = None,
    store: FakeStore | None = None,
    missing: tuple[str, ...] = (),
) -> PhotoPicker:
    def answer(request: httpx.Request) -> httpx.Response:
        id = request.url.path[1:]
        return httpx.Response(404) if id in missing else httpx.Response(200, content=picture(id))

    client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    return PhotoPicker(client, list(sources), checker or FakeChecker(), store or FakeStore())


async def test_the_chosen_photo_with_all_that_is_known_of_it():
    store = FakeStore("1")
    checker = FakeChecker(Choice(best=1))
    photo = await picker(ListSource("a", ["1", "2", "3"]), checker=checker, store=store).pick(DAY, NO_TASTE)
    assert checker.photos == [[picture("2"), picture("3")]]  # one that was used is not asked about
    assert (photo.source, photo.id, photo.credit.name, photo.data) == ("a", "3", "3", picture("3"))
    assert store.skipped == []  # not chosen today, "2" may still be another day


async def test_the_sources_take_turns():
    p = picker(ListSource("a", ["1", "2"]), ListSource("b", ["3", "4"]))
    assert (await p.pick(DAY, NO_TASTE)).id == "1"
    assert (await p.pick(DAY + timedelta(days=1), NO_TASTE)).id == "3"


async def test_a_source_that_fails_leaves_its_day_to_the_other():
    down = ListSource("a", [], RuntimeError("no key"))
    assert (await picker(down, ListSource("b", ["3"])).pick(DAY, NO_TASTE)).id == "3"
    with pytest.raises(RuntimeError, match="a: no key; b: down"):
        await picker(down, ListSource("b", [], RuntimeError("down"))).pick(DAY, NO_TASTE)


async def test_what_was_found_before_a_source_failed_is_used():
    assert (await picker(ListSource("a", ["1"], RuntimeError("page 2"))).pick(DAY, NO_TASTE)).id == "1"


async def test_only_a_few_photos_are_asked_about_and_the_other_source_fills_in_for_missing_ones():
    many = [str(n) for n in range(10, 30)]
    checker = FakeChecker()
    await picker(ListSource("a", many), ListSource("b", ["1"]), checker=checker).pick(DAY, NO_TASTE)
    assert checker.photos == [[picture(id) for id in many[: PhotoPicker.PHOTOS]]]

    gone = tuple(many)  # the search of "a" answers, but none of its photos can be downloaded
    assert (await picker(ListSource("a", many), ListSource("b", ["1"]), missing=gone).pick(DAY, NO_TASTE)).id == "1"


async def test_photos_passed_over_are_skipped_for_good():
    store = FakeStore()
    checker = FakeChecker(Choice(best=2, passed=(0, 1)))
    photo = await picker(ListSource("a", ["1", "2", "3", "4"]), checker=checker, store=store).pick(DAY, NO_TASTE)
    assert (photo.id, store.skipped) == ("3", ["1", "2"])


async def test_without_a_cat_it_fails_and_a_retry_goes_on_to_the_next_photos():
    ids = [str(n) for n in range(1, PhotoPicker.PHOTOS + 2)]
    source, store = ListSource("a", ids), FakeStore()
    none = FakeChecker(Choice(best=None, passed=tuple(range(PhotoPicker.PHOTOS)), why="모두 사자"))
    with pytest.raises(LookupError, match="모두 사자"):
        await picker(source, checker=none, store=store).pick(DAY, NO_TASTE)
    assert (await picker(source, store=store).pick(DAY, NO_TASTE)).id == ids[-1]  # as after a restart


async def test_when_every_photo_is_used_there_is_no_cat():
    with pytest.raises(LookupError):
        await picker(ListSource("a", ["1"]), store=FakeStore("1")).pick(DAY, NO_TASTE)


async def test_when_claude_cannot_look_it_fails_and_no_photo_is_lost():
    checker, store = FakeChecker(RuntimeError("Not logged in")), FakeStore()
    with pytest.raises(RuntimeError, match="Not logged in"):
        await picker(ListSource("a", ["1", "2"]), checker=checker, store=store).pick(DAY, NO_TASTE)
    assert store.skipped == []


async def test_some_of_the_liked_and_disliked_photos_go_along_others_each_time():
    checker = FakeChecker()
    cats = [Cat(day=DAY - timedelta(days=n), source="a", photo_id=str(n)) for n in range(9)]
    cats[0].photo.parent.mkdir(parents=True)
    for one in cats[:1] + cats[2:]:  # the file of the second is gone
        one.photo.write_bytes(b"")
    for _ in range(100):
        await picker(ListSource("a", ["1"]), checker=checker).pick(DAY, Taste(cats, cats[7:]))
    there = {one.photo for one in cats} - {cats[1].photo}
    for liked, disliked in checker.examples:
        assert len(liked) == len(set(liked)) == PhotoPicker.EXAMPLES
        assert set(disliked) == {cats[7].photo, cats[8].photo}  # fewer than that: all of them
    assert {photo for liked, _ in checker.examples for photo in liked} == there


def answering(monkeypatch: pytest.MonkeyPatch, **answer) -> dict:
    seen = {}

    async def fake_query(*, prompt, options):
        seen["content"] = [message async for message in prompt][0]["message"]["content"]
        seen["options"] = options
        yield ResultMessage(
            subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=2,
            session_id="s", total_cost_usd=0.001, structured_output={"not_cats": [], "disliked": [], "why": "", **answer},
        )  # fmt: skip

    monkeypatch.setattr(claude, "query", fake_query)
    return seen


async def test_claude_is_shown_the_numbered_photos(monkeypatch: pytest.MonkeyPatch):
    seen = answering(monkeypatch, best=2, not_cats=[1], why="편안한 고양이")
    choice = await ClaudeCatChecker("haiku").choose([make_jpeg(1200, 800), make_jpeg(), make_jpeg()], [], [])
    assert choice == Choice(best=1, passed=(0,), why="편안한 고양이")

    *photos, prompt = seen["content"]
    assert [block["text"] for block in photos[::2]] == ["후보 1번:", "후보 2번:", "후보 3번:"]
    shown = Image.open(BytesIO(base64.b64decode(photos[1]["source"]["data"])))
    assert shown.size == (ClaudeCatChecker.LOOK_SIZE, ClaudeCatChecker.LOOK_SIZE)
    assert "후보 3장" in prompt["text"]
    assert seen["options"].system_prompt == ClaudeCatChecker.SYSTEM
    assert seen["options"].tools == [] and seen["options"].model == "haiku"


async def test_claude_is_shown_what_people_liked_and_disliked_first(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    photo = tmp_path / "1.jpg"
    photo.write_bytes(make_jpeg())
    seen = answering(monkeypatch, best=1, disliked=[1, 2])
    choice = await ClaudeCatChecker("haiku").choose([make_jpeg(), make_jpeg()], [photo], [photo, photo])
    assert choice == Choice(best=0, passed=(1,))  # the best of the bad ones is used, not skipped
    texts = [block["text"] for block in seen["content"] if block["type"] == "text"]
    assert texts[:3] == ["좋아한 사진 1장:", "별로라고 한 사진 2장:", "후보 1번:"]


async def test_none_of_them_a_cat_and_a_number_that_is_not_there(monkeypatch: pytest.MonkeyPatch):
    answering(monkeypatch, best=0, not_cats=[1])
    assert await ClaudeCatChecker("haiku").choose([make_jpeg(), make_jpeg()], [], []) == Choice(best=None, passed=(0, 1))
    answering(monkeypatch, best=3)
    with pytest.raises(ValueError):
        await ClaudeCatChecker("haiku").choose([make_jpeg(), make_jpeg()], [], [])
