import httpx
import pytest

from kittyson.markup import plain
from kittyson.quotes import Wikiquote

PAGE = """{{위키백과}}
'''용기'''에 관한 명언이 있다.

== 출처 있음 ==
* [[용기]]는 '''별'''로 [[w:길|인도]]한다.<ref>어느 책</ref> - [[세네카]]
* "크게 어려운 일을 당해도 두려워하지 않는다."
*: ─ [[장자]]
* 첫 행<br>둘째 행
* Rome wasn't built in a day.
== 관련 ==
** 앞의 말에 딸리지 않은 줄
"""


def client(answer) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(answer))


@pytest.mark.parametrize(
    ("wikitext", "text"),
    [
        ("[[프리드리히 니체|니체]]와 [[신]]", "니체와 신"),
        ("말{{llang|en|{{x}} word}}이다<ref name=a/>.<ref>쪽 3</ref>", "말이다."),
        ("[https://example.com 인터뷰]에서 ''한'' &quot;말&quot;", '인터뷰에서 한 "말"'),
    ],
)
def test_wikitext_reads_like_the_page(wikitext: str, text: str):
    assert plain(wikitext) == text


async def test_wikiquote_gives_the_quotes_with_who_said_them():
    def answer(request: httpx.Request) -> httpx.Response:
        page = {"title": "용기 (덕)", "revisions": [{"slots": {"main": {"content": PAGE}}}]}
        return httpx.Response(200, json={"query": {"pages": [page, {"title": "글 없음"}]}})

    found = await Wikiquote(client(answer)).find(36)
    assert [(one.line, one.note) for one in found] == [
        ("용기는 별로 인도한다", "세네카"),
        ("크게 어려운 일을 당해도 두려워하지 않는다", "장자"),
    ]
    assert found[0].credit.url == "https://ko.wikiquote.org/wiki/%EC%9A%A9%EA%B8%B0_%28%EB%8D%95%29"
    assert [one.line for one in await Wikiquote(client(answer)).find(12)] == ["용기는 별로 인도한다"]


async def test_wikiquote_that_refuses_is_an_error():
    with pytest.raises(RuntimeError, match="429"):
        await Wikiquote(client(lambda request: httpx.Response(429, text="slow down"))).find(36)
