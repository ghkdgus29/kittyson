"""Quotes that others collected, for FoundQuoteWriter (write.py) to pick from.

What is found (wikiquote.py) is raw: some of it is dull, wrongly attributed or too
long. The picking is up to the writer, which is why nothing from there is ever shown unseen.
"""

from dataclasses import dataclass
from typing import Protocol

from kittyson.credit import Credit


@dataclass(frozen=True)
class Found:
    source: str
    line: str
    title: str   # the page it is on: who said it, or what it is about
    note: str    # what stands next to it: who said it, or in which work
    credit: Credit


class Finder(Protocol):
    key: str

    async def find(self, longest: int) -> list[Found]:
        """Quotes of at most `longest` characters."""
        ...
