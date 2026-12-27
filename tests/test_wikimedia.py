import httpx
import pytest

from kittyson.cats import Wikimedia


def page(n: int, index: int, license: str = "CC BY-SA 4.0", size: int = 3000, title: str = "Tabby cat", **info) -> dict:
    meta = {
        "ObjectName": title, "ImageDescription": "<p>Asleep &amp; warm</p>", "LicenseShortName": license,
        "Artist": '<a href="//commons.wikimedia.org/wiki/User:Kim">Kim</a>', "LicenseUrl": "https://creativecommons.org/x",
    }  # fmt: skip
    image = {
        "width": size, "height": size, "mime": "image/jpeg", "url": f"https://up/{n}.jpg", "thumburl": f"https://thumb/{n}.jpg",
        "descriptionurl": f"https://commons.wikimedia.org/wiki/File:{n}.jpg",
        "extmetadata": {name: {"value": value} for name, value in meta.items()}, **info,
    }  # fmt: skip
    return {"pageid": n, "index": index, "imageinfo": [image]}


def source(*answers: httpx.Response) -> tuple[Wikimedia, list[httpx.Request]]:
    requests: list[httpx.Request] = []
    left = list(answers)

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return left.pop(0)

    return Wikimedia(httpx.AsyncClient(transport=httpx.MockTransport(answer))), requests


async def test_a_photo_comes_with_its_photographer_and_its_license():
    wikimedia, _ = source(httpx.Response(200, json={"query": {"pages": [page(7, 1)]}}))
    [found] = [candidate async for candidate in wikimedia.search()]
    assert (found.id, found.url) == ("wikimedia-7", "https://thumb/7.jpg")
    assert found.credit.model_dump() == {
        "name": "Kim / Wikimedia Commons", "url": "https://commons.wikimedia.org/wiki/File:7.jpg",
        "license": "CC BY-SA 4.0", "license_url": "https://creativecommons.org/x",
    }  # fmt: skip


async def test_photos_come_in_the_order_of_the_search_page_after_page():
    wikimedia, requests = source(
        httpx.Response(200, json={"query": {"pages": [page(1, 2), page(2, 1)]}, "continue": {"gsroffset": 2}}),
        httpx.Response(200, json={"query": {"pages": [page(3, 3)]}}),
    )
    assert [candidate.id async for candidate in wikimedia.search()] == ["wikimedia-2", "wikimedia-1", "wikimedia-3"]
    assert "gsroffset" not in requests[0].url.params and requests[1].url.params["gsroffset"] == "2"


async def test_what_is_small_not_a_photo_not_free_enough_or_a_lion_is_left_out():
    pages = [
        page(1, 1, size=1000), page(2, 2, mime="image/png"), page(3, 3, license="GFDL 1.2"), page(4, 4, title="A lion"),
        page(5, 5, license="CC0"), {"pageid": 6, "index": 6},
    ]  # fmt: skip
    wikimedia, _ = source(httpx.Response(200, json={"query": {"pages": pages}}))
    assert [candidate.id async for candidate in wikimedia.search()] == ["wikimedia-5"]


@pytest.mark.parametrize(
    "answer", [httpx.Response(429, text="too many"), httpx.Response(200, json={"error": {"info": "too many"}})]
)
async def test_a_refused_search_is_an_error(answer: httpx.Response):
    wikimedia, _ = source(answer)
    with pytest.raises(RuntimeError, match="too many"):
        [candidate async for candidate in wikimedia.search()]
