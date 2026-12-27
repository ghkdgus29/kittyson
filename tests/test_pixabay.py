import httpx
import pytest

from kittyson.cats import Candidate, Pixabay
from kittyson.cats.words import described_as_cat

KEY = "pixabay-key"


def photo(n: int, tags: str = "cat, pet, tabby") -> dict:
    return {
        "id": n, "tags": tags, "user": "누구", "largeImageURL": f"https://pixabay.com/get/{n}.jpg",
        "pageURL": f"https://pixabay.com/photos/{n}/",
    }  # fmt: skip


def source(popular: list[dict], latest: list[dict] | None = None) -> tuple[Pixabay, list[httpx.Request]]:
    """A source on a fake Pixabay: the search answers with `popular` or `latest`, a page at a time."""
    requests: list[httpx.Request] = []
    found = {"popular": popular, "latest": latest or []}

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        params = request.url.params
        start = (int(params["page"]) - 1) * int(params["per_page"])
        hits = found[params["order"]][start : start + int(params["per_page"])]
        return httpx.Response(200, json={"totalHits": 500, "hits": hits})

    return Pixabay(httpx.AsyncClient(transport=httpx.MockTransport(answer)), KEY), requests


async def read(source: Pixabay) -> list[Candidate]:
    return [candidate async for candidate in source.search()]


@pytest.mark.parametrize(
    ("text", "cat"),
    [
        ("A fluffy gray cat lounging on a warm, white blanket", True),
        ("Two kittens asleep in a basket", True),
        ("Close-up of a male lion stretching, showcasing its majestic mane", False),
        ("A big cat: a tiger resting in the grass", False),
        ("cat, kitten, pet", True),
        ("animal, tiger, big cat", False),
        ("Wooden bench in a park", False),
        ("A caterpillar on a leaf", False),  # 'cat' inside another word
        ("", False),
    ],
)
def test_a_description_names_a_cat_or_does_not(text: str, cat: bool):
    assert described_as_cat(text) is cat


async def test_searches_the_most_popular_cat_photos_with_the_key():
    p, requests = source([photo(1)])
    [found] = await read(p)
    assert (found.source, found.id, found.url) == ("pixabay", "1", "https://pixabay.com/get/1.jpg")
    assert (found.credit.name, found.credit.url) == ("누구 / Pixabay", "https://pixabay.com/photos/1/")

    search = requests[0].url.params
    assert search["key"] == KEY
    assert search["q"] == "cat" and search["image_type"] == "photo"
    assert (search["order"], search["page"]) == ("popular", "1")


async def test_a_photo_not_described_as_a_cat_is_left_out():
    p, _ = source([photo(1, "lion, big cat, mane"), photo(2), photo(3, "")])
    assert [found.id for found in await read(p)] == ["2"]


async def test_goes_on_to_the_next_page_and_then_to_the_newest_photos(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(Pixabay, "PER_PAGE", 2)
    p, requests = source([photo(n) for n in (1, 2, 3, 4, 5)], latest=[photo(5), photo(6)])
    ids, asked = [], []
    async for found in p.search():
        ids.append(found.id)
        asked.append(len(requests))
    assert ids == ["1", "2", "3", "4", "5", "6"]  # 5 is in both lists, and comes once
    assert asked == [1, 1, 2, 2, 3, 4]  # a page is asked for only when it is needed


async def test_a_refused_search_does_not_put_the_key_in_the_error():
    refuse = httpx.MockTransport(lambda request: httpx.Response(400, text="Invalid or missing API key"))
    with pytest.raises(RuntimeError) as failure:
        await read(Pixabay(httpx.AsyncClient(transport=refuse), KEY))
    assert "400" in str(failure.value) and KEY not in str(failure.value)


async def test_without_a_key_nothing_is_asked():
    def no_request(request: httpx.Request) -> httpx.Response:
        raise AssertionError("asked without a key")

    with pytest.raises(RuntimeError, match="KITTYSON_PIXABAY_KEY"):
        await read(Pixabay(httpx.AsyncClient(transport=httpx.MockTransport(no_request)), ""))
