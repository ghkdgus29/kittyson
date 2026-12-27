"""Which of these pictures is a cat people would like? Asked of pictures found by a search, where a lion can turn up.

Claude is shown the photos people liked and those they disliked, and chooses among the new ones.
What a picture's description gives away was looked at before that (words.py).
"""

import asyncio
import base64
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from kittyson.claude import ask
from kittyson.images import jpeg, square


@dataclass(frozen=True)
class Choice:
    """Photos by their place in the list that was asked about, from 0."""

    best: int | None                 # None when no photo is a cat
    passed: tuple[int, ...] = ()     # not cats, or like the disliked ones: not to be asked about again
    why: str = ""


class Checker(Protocol):
    async def choose(self, photos: list[bytes], liked: list[Path], disliked: list[Path]) -> Choice:
        """`liked` and `disliked`: photo files of earlier days."""
        ...


class ClaudeCatChecker:
    """Shows Claude the pictures and asks."""

    LOOK_SIZE = 512  # what Claude is shown: the square the widget will show, smaller

    SYSTEM = """너는 kittyson 위젯의 배경으로 쓸 고양이 사진을 고른다. 번호가 붙은 후보 중에서 하나를 고른다.

규칙
- 주인공이 집고양이(다 큰 고양이나 새끼 고양이)인 사진만 고른다. 사자나 호랑이 같은 다른 동물이거나, 고양이가 없거나 거의 보이지 않는 후보는 not_cats 에 번호를 적는다.
- 후보 앞에 '좋아한 사진'이나 '별로라고 한 사진'이 있으면, 그것을 보고 사람들의 취향(표정, 자세, 거리, 밝기, 색, 배경, 분위기)을 짐작해서 가장 맞는 후보를 고른다. 별로라고 한 사진과 같은 이유로 별로일 것이 분명한 후보는 disliked 에 번호를 적는다. 확실하지 않으면 적지 않는다.
- 둘 다 없으면 번호가 가장 앞선 고양이 사진을 고르고, disliked 는 비워 둔다.
- best 에는 고른 후보의 번호를 적는다. 고양이가 있으면 반드시 하나를 고르고, 고양이가 하나도 없을 때만 0을 적는다.
- why 에는 고른 이유를 한국어 한 문장으로 적는다."""
    SCHEMA = {
        "type": "object",
        "additionalProperties": False,
        "required": ["not_cats", "disliked", "best", "why"],
        "properties": {
            "not_cats": {"type": "array", "items": {"type": "integer"}},
            "disliked": {"type": "array", "items": {"type": "integer"}},
            "best": {"type": "integer"},
            "why": {"type": "string"},
        },
    }

    def __init__(self, model: str | None):
        self._model = model

    async def choose(self, photos: list[bytes], liked: list[Path], disliked: list[Path]) -> Choice:
        content: list[dict] = []
        for title, files in (("좋아한 사진", liked), ("별로라고 한 사진", disliked)):
            if files:
                content.append({"type": "text", "text": f"{title} {len(files)}장:"})
                content += [await self._picture(await asyncio.to_thread(file.read_bytes)) for file in files]
        for number, photo in enumerate(photos, 1):
            content += [{"type": "text", "text": f"후보 {number}번:"}, await self._picture(photo)]
        content.append({"type": "text", "text": f"후보 {len(photos)}장 중에서 하나를 골라 줘."})
        return self._choice(await ask(content, system=self.SYSTEM, schema=self.SCHEMA, model=self._model), len(photos))

    @staticmethod
    def _choice(answer: dict, count: int) -> Choice:
        """Claude counts from 1, and says 0 for none."""
        best, why = int(answer["best"]), str(answer["why"])
        if best == 0:
            return Choice(best=None, passed=tuple(range(count)), why=why)
        if not 1 <= best <= count:
            raise ValueError(f"claude chose photo {best} of {count}")
        passed = {*answer["not_cats"], *answer["disliked"]} - {best}
        return Choice(best=best - 1, passed=tuple(n - 1 for n in sorted(passed) if 1 <= n <= count), why=why)

    async def _picture(self, image: bytes) -> dict:
        small = await asyncio.to_thread(self._shrink, image)  # decoding a photo is not for the event loop
        source = {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(small).decode()}
        return {"type": "image", "source": source}

    def _shrink(self, image: bytes) -> bytes:
        return jpeg(square(image, self.LOOK_SIZE), quality=80)
