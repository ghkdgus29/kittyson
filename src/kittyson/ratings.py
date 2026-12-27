"""What people thought of each day's cat and quote, and what follows from it.

A vote is anonymous. The app makes a random id for each day's cat and for each day's quote, and
sends it with the vote, so that voting again changes the vote and does not add one.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Literal, LiteralString
from uuid import UUID

from pydantic import BaseModel

from kittyson import clock
from kittyson.db import Database

Kind = Literal["cat", "quote"]
Side = Literal["up", "down"]

TABLES: dict[Kind, LiteralString] = {"cat": "cats", "quote": "quotes"}


@dataclass(frozen=True)
class Taste[T]:
    """The cats or the quotes people liked, and those they did not, newest first."""

    liked: list[T] = field(default_factory=list)
    disliked: list[T] = field(default_factory=list)


class Ratings:
    def __init__(self, db: Database, tz: str):
        self._db = db
        self._tz = tz

    async def vote(self, day: date, kind: Kind, voter: UUID, side: Side | None) -> None:
        """Keep the vote, in place of the voter's earlier one. None takes that one back."""
        vote = {"day": day, "kind": kind, "voter": voter, "side": side}
        if side:
            await self._db.run(
                """INSERT INTO votes (day, kind, voter, side) VALUES (%(day)s, %(kind)s, %(voter)s, %(side)s)
                   ON CONFLICT (day, kind, voter) DO UPDATE SET side = excluded.side""",
                vote,
            )
        else:
            await self._db.run("DELETE FROM votes WHERE day = %(day)s AND kind = %(kind)s AND voter = %(voter)s", vote)

    async def taste[T: BaseModel](self, kind: Kind, model: type[T]) -> Taste[T]:
        """The cats or the quotes, up to yesterday's, that got more votes of one side than of the other.
        Today's can still be voted on, and a tie says nothing."""
        rows = await self._db.all(
            f"""SELECT rated.*, sum(CASE votes.side WHEN 'up' THEN 1 ELSE -1 END) AS score
                FROM {TABLES[kind]} AS rated JOIN votes ON votes.day = rated.day AND votes.kind = %(kind)s
                WHERE rated.day < %(today)s
                GROUP BY rated.day
                ORDER BY rated.day DESC""",
            {"kind": kind, "today": clock.today(self._tz)},
        )
        return Taste(
            liked=[model.model_validate(row) for row in rows if row["score"] > 0],
            disliked=[model.model_validate(row) for row in rows if row["score"] < 0],
        )
