from datetime import date, timedelta
from uuid import uuid4

import pytest
from claude_agent_sdk import ResultMessage

from kittyson import claude
from kittyson.config import settings
from kittyson.credit import Credit
from kittyson.db import Database
from kittyson.quotes import (
    ClaudeQuoteWriter, DailyQuote, Found, FoundQuoteWriter, NoQuote, Quote, QuoteStore, Turns, write,
)  # fmt: skip
from kittyson.ratings import Ratings, Taste
from tests.conftest import FakeWriter

DAY = date(2026, 11, 11)
WRITTEN = FakeWriter.LINE
BY = FakeWriter.BY


NO_TASTE = Taste[Quote]()


def daily(db: Database, writer: FakeWriter) -> DailyQuote:
    return DailyQuote(writer, QuoteStore(db), Ratings(db, settings.tz))


def quote(day: date, line: str, by: str = BY) -> Quote:
    return Quote(day=day, line=line, by=by)


def test_a_quote_keeps_a_plain_line_and_drops_wrapping_quotes():
    q = Quote(day=DAY, line=f'  "{WRITTEN}"\n', by=f" {BY} ")
    assert (q.line, q.by) == (WRITTEN, BY)


@pytest.mark.parametrize("bad", ["", "   ", "첫 줄\n둘째 줄", '말 "속" 따옴표', "가" * (Quote.LIMITS["line"] + 1)])
def test_a_line_that_would_not_sit_well_is_refused(bad: str):
    with pytest.raises(ValueError):
        Quote(day=DAY, line=bad, by=BY)


@pytest.mark.parametrize("bad", ["", "니체, 우상의 황혼 (1889년)", "이름\n둘째 줄"])
def test_a_name_that_is_not_just_a_short_name_is_refused(bad: str):
    with pytest.raises(ValueError):
        Quote(day=DAY, line=WRITTEN, by=bad)


def test_the_prompt_carries_the_day_and_the_recent_quotes():
    prompt = ClaudeQuoteWriter("haiku").prompt(DAY, [quote(date(2026, 11, 10), "어제 나온 명언", "어제 사람")], NO_TASTE)
    assert "2026-11-11 수요일" in prompt and "- 어제 나온 명언 (어제 사람)" in prompt


def test_both_writers_have_the_same_rules_and_their_own():
    for writer in (ClaudeQuoteWriter, FoundQuoteWriter):
        assert "실제 인물" in writer.SYSTEM and "동기부여" in writer.SYSTEM
    assert "명언 전체를 옮긴다" in ClaudeQuoteWriter.SYSTEM and f"{ClaudeQuoteWriter.ASK_CHARS}자 이내" in ClaudeQuoteWriter.SYSTEM
    assert ClaudeQuoteWriter.ASK_CHARS <= Quote.LIMITS["line"]


async def test_a_quote_comes_back_from_the_database_as_it_was_saved(db: Database):
    saved = Quote(day=DAY, line=WRITTEN, by=BY, source="wikiquote", credit=CREDIT)
    await QuoteStore(db).save(saved)
    assert await QuoteStore(db).get(DAY) == saved


async def test_a_day_has_no_quote_until_its_own_is_made(db: Database):
    writer = FakeWriter(WRITTEN)
    quotes = daily(db, writer)
    with pytest.raises(NoQuote, match="no quote for 2026-11-11"):
        await quotes.get(DAY)  # reading makes nothing
    assert writer.calls == []

    await quotes.make(DAY)
    await quotes.make(DAY)
    assert await quotes.get(DAY) == quote(DAY, WRITTEN)
    assert len(writer.calls) == 1

    # A restart keeps the day's quote.
    assert await daily(db, FakeWriter()).get(DAY) == quote(DAY, WRITTEN)


async def test_writer_is_told_the_quotes_of_earlier_days_only_newest_first(db: Database):
    store = QuoteStore(db)
    for day, line in ((9, "그저께 문장"), (10, "어제 문장"), (12, "내일 문장")):
        await store.save(quote(date(2026, 11, day), line))
    writer = FakeWriter("오늘 문장")

    await daily(db, writer).make(DAY)
    assert writer.calls == [(DAY, [quote(date(2026, 11, 10), "어제 문장"), quote(date(2026, 11, 9), "그저께 문장")], NO_TASTE)]


async def test_a_quote_that_cannot_be_written_or_does_not_fit_is_not_saved(db: Database):
    too_long = "가" * (Quote.LIMITS["line"] + 1)
    quotes = daily(db, FakeWriter(RuntimeError("no token"), too_long, "세 번째에 온 문장"))

    with pytest.raises(RuntimeError):
        await quotes.make(DAY)
    with pytest.raises(ValueError):
        await quotes.make(DAY)
    assert not await QuoteStore(db).has(DAY)

    await quotes.make(DAY)
    assert (await quotes.get(DAY)).line == "세 번째에 온 문장"


def result(**over) -> ResultMessage:
    fields = dict(
        subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=2,
        session_id="s", total_cost_usd=0.001, structured_output={"quote": WRITTEN, "author": BY},
    )
    return ResultMessage(**{**fields, **over})


async def test_claude_quote_writer_reads_the_structured_answer(monkeypatch: pytest.MonkeyPatch):
    seen = {}

    async def fake_query(*, prompt, options):
        seen["prompt"], seen["options"] = prompt, options
        yield result()

    monkeypatch.setattr(claude, "query", fake_query)
    assert await ClaudeQuoteWriter("haiku").write(DAY, [], NO_TASTE) == quote(DAY, WRITTEN)
    assert "2026-11-11 수요일" in seen["prompt"]
    assert seen["options"].system_prompt == ClaudeQuoteWriter.SYSTEM
    assert seen["options"].tools == [] and seen["options"].model == "haiku"


async def test_claude_quote_writer_raises_when_there_is_no_answer(monkeypatch: pytest.MonkeyPatch):
    async def fake_query(*, prompt, options):
        yield result(is_error=True, structured_output=None, result="Invalid API key")

    monkeypatch.setattr(claude, "query", fake_query)
    with pytest.raises(RuntimeError, match="Invalid API key"):
        await ClaudeQuoteWriter("haiku").write(DAY, [], NO_TASTE)


async def test_the_writer_is_told_what_was_liked_and_the_prompt_says_so(db: Database):
    store = QuoteStore(db)
    for day, line, vote in ((8, "좋은 문장", "up"), (9, "나쁜 문장", "down"), (10, "그냥 문장", None)):
        await store.save(quote(date(2026, 11, day), line))
        await Ratings(db, settings.tz).vote(date(2026, 11, day), "quote", uuid4(), vote)
    writer = FakeWriter()
    await daily(db, writer).make(DAY)
    taste = writer.calls[0][2]
    assert ([q.line for q in taste.liked], [q.line for q in taste.disliked]) == (["좋은 문장"], ["나쁜 문장"])

    prompt = ClaudeQuoteWriter("haiku").prompt(DAY, [], taste)
    assert f"사람들이 좋아한 명언\n- 좋은 문장 ({BY})\n" in prompt
    assert f"사람들이 별로라고 한 명언\n- 나쁜 문장 ({BY})\n" in prompt


def test_of_many_rated_quotes_some_are_told_others_each_time():
    liked = [quote(DAY - timedelta(days=n), f"{n}번째 문장") for n in range(100)]
    prompts = [ClaudeQuoteWriter("haiku").prompt(DAY, [], Taste(liked=liked)) for _ in range(5)]
    assert all(prompt.count("번째 문장") == write.RATED for prompt in prompts)
    assert len(set(prompts)) > 1


CREDIT = Credit(name="위키인용집 ‘용기’", url="https://example.com")


def found(line: str, note: str = "니체") -> Found:
    return Found("wikiquote", line, "용기", note, CREDIT)


class FakeFinder:
    key = "fake"

    def __init__(self, *answer: Found, error: Exception | None = None):
        self.answer, self.error = list(answer), error

    async def find(self, longest: int) -> list[Found]:
        if self.error:
            raise self.error
        return self.answer


def answering(monkeypatch: pytest.MonkeyPatch, **answer) -> list[str]:
    prompts = []

    async def fake_ask(prompt, **kwargs):
        prompts.append(prompt)
        return answer

    monkeypatch.setattr(write, "ask", fake_ask)
    return prompts


async def test_a_found_quote_is_picked_by_number_and_kept_as_it_was_found(monkeypatch: pytest.MonkeyPatch):
    prompts = answering(monkeypatch, number=2, author="니체")
    finders = [
        FakeFinder(error=RuntimeError("down")),
        FakeFinder(found("이미 나온 말"), found("별로였던 말"), found("가" * 37), found("짝 없는 '따옴표'"), found("첫째"), found("둘째")),
    ]
    past = [quote(DAY - timedelta(days=n), f"{n}일 전 문장") for n in range(1, 200)]
    past += [quote(date(2026, 1, 2), "이미, 나온 말!"), quote(date(2026, 1, 1), "별로였던 말")]  # long ago, a comma apart
    got = await FoundQuoteWriter(finders, "haiku").write(DAY, past, NO_TASTE)
    assert got == Quote(day=DAY, line="둘째", by="니체", source="wikiquote", credit=CREDIT)
    assert prompts[0].endswith("목록\n1. 첫째 | 실린 곳: 용기 | 설명: 니체\n2. 둘째 | 실린 곳: 용기 | 설명: 니체\n")


@pytest.mark.parametrize(
    ("line", "new"),
    [
        ("시작이 반이다", False), ("시작이, 반이다!", False), ("시작이 반", False),
        ("시작이 반이다. 그러니 시작하라", False), ("시작은 반이다", True),
    ],
)  # fmt: skip
def test_a_quote_is_new_unless_one_holds_the_other(line: str, new: bool):
    assert write._is_new(line, [quote(DAY, "다른 말"), quote(DAY, "시작이 반이다")]) is new
    assert write._is_new(line, [])


async def test_claude_is_told_the_recent_quotes_and_its_answer_is_compared_with_all(monkeypatch: pytest.MonkeyPatch):
    past = [quote(DAY - timedelta(days=n), f"{n}일 전 문장") for n in range(1, 200)]
    writer = ClaudeQuoteWriter("haiku")
    prompts = answering(monkeypatch, quote="199일 전, 문장", author=BY)
    with pytest.raises(LookupError, match="there before"):
        await writer.write(DAY, past, NO_TASTE)
    assert prompts[0].count("일 전 문장") == write.RECENT and "- 1일 전 문장" in prompts[0]

    answering(monkeypatch, quote="새 문장", author=BY)
    assert await writer.write(DAY, past, NO_TASTE) == quote(DAY, "새 문장")


@pytest.mark.parametrize("number", [0, 2, -1])
async def test_when_no_found_quote_will_do_there_is_none(monkeypatch: pytest.MonkeyPatch, number: int):
    answering(monkeypatch, number=number, author="")
    with pytest.raises(LookupError):
        await FoundQuoteWriter([FakeFinder(found("첫째"))], "haiku").write(DAY, [], NO_TASTE)


async def test_when_nothing_is_found_claude_is_not_asked():
    with pytest.raises(RuntimeError, match="down"):
        await FoundQuoteWriter([FakeFinder(error=RuntimeError("down"))], "haiku").write(DAY, [], NO_TASTE)


async def test_the_writers_take_turns_and_stand_in_for_each_other():
    first, second = FakeWriter("하나", "하나"), FakeWriter("둘", RuntimeError("down"))
    turns = Turns([first, second])
    even = DAY if DAY.toordinal() % 2 == 0 else DAY + timedelta(days=1)
    assert (await turns.write(even, [], NO_TASTE)).line == "하나"
    assert (await turns.write(even + timedelta(days=1), [], NO_TASTE)).line == "둘"
    assert (await turns.write(even + timedelta(days=3), [], NO_TASTE)).line == "하나"
    with pytest.raises(RuntimeError, match="a; .*b"):
        await Turns([FakeWriter(RuntimeError("a")), FakeWriter(RuntimeError("b"))]).write(even, [], NO_TASTE)
