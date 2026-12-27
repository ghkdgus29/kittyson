"""The JSON the clients get. Key order here is the order they see."""

from datetime import date
from uuid import UUID

from pydantic import BaseModel

from kittyson.credit import Credit
from kittyson.ratings import Kind, Side
from kittyson.theme import Theme


class Widget(BaseModel):
    """The lines on the screen: every key here is drawn, in this order."""

    time: str
    date: str
    weekday: str
    weather: str
    quote: str
    by: str


class TodayCat(BaseModel):
    """The cat whose photo /cat/today.jpg hands out."""

    day: date       # the day it was made for. A new day here means a new photo to fetch
    source: str
    theme: Theme    # the text colors that read well over the photo
    credit: Credit | None


class TodayQuote(BaseModel):
    """Where the quote in the widget's lines is from."""

    day: date
    source: str
    credit: Credit | None  # None when Claude knew it


class Today(BaseModel):
    """Everything a client needs but the photo itself."""

    widget: Widget
    cat: TodayCat
    quote: TodayQuote


class Vote(BaseModel):
    """One device's opinion of the cat or the quote of a day."""

    kind: Kind
    day: date
    voter: UUID        # made by the app for this cat or quote alone: the same one again changes the vote
    vote: Side | None  # None takes the vote back
