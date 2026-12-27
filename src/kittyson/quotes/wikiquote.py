"""ko.wikiquote.org: quotes that readers collected, a page for each person or theme. No key needed."""

import re
from urllib.parse import quote as percent

import httpx

from kittyson.credit import Credit
from kittyson.markup import plain
from kittyson.quotes.found import Found


class Wikiquote:
    """Some of the pages that speak of courage, effort and the like, other ones every time."""

    key = "wikiquote"

    URL = "https://ko.wikiquote.org/w/api.php"
    PAGES = 50          # as many as one request gives the text of
    THEMES = ("용기", "도전", "노력", "시작", "실패", "성공", "희망", "행동", "목표", "인내")
    PER_PAGE = 5        # quotes of one page, so that no page crowds out the others

    def __init__(self, client: httpx.AsyncClient):
        self._client = client

    async def find(self, longest: int) -> list[Found]:
        params = {
            "action": "query",
            "format": "json",
            "formatversion": 2,
            "generator": "search",
            "gsrsearch": " OR ".join(self.THEMES),
            "gsrnamespace": 0,
            "gsrsort": "random",
            "gsrlimit": self.PAGES,
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
        }
        r = await self._client.get(self.URL, params=params, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"wikiquote answered {r.status_code}: {r.text[:100]}")
        found: list[Found] = []
        for page in r.json().get("query", {}).get("pages", []):
            if revisions := page.get("revisions"):
                quotes = self._quotes(page["title"], revisions[0]["slots"]["main"]["content"])
                quotes = [quote for quote in quotes if len(quote.line) <= longest]
                # Those that name a theme themselves come first.
                quotes.sort(key=lambda quote: not any(theme in quote.line for theme in self.THEMES))
                found += quotes[: self.PER_PAGE]
        return found

    def _quotes(self, title: str, wikitext: str) -> list[Found]:
        """The page's quotes: each a line starting with *, with who or where in the lines under it."""
        credit = Credit(
            name=f"위키인용집 ‘{title}’",
            url=f"https://ko.wikiquote.org/wiki/{percent(title.replace(' ', '_'))}",
            license="CC BY-SA 4.0",
            license_url="https://creativecommons.org/licenses/by-sa/4.0/deed.ko",
        )
        items: list[tuple[str, list[str]]] = []
        for row in wikitext.splitlines():
            if quote := re.match(r"\*(?![*:#])(.+)", row):
                text = plain(re.sub(r"<br\s*/?>", " / ", quote[1]))
                # "the quote - who said it" on one line
                line, _, who = re.sub(r"\s+[-–—─]+\s+(?=[^-–—─]+$)", "\0", text).partition("\0")
                items.append((_tidy(line), [who] if who else []))
            elif items and re.match(r"(\*[*:#]|:)", row):
                items[-1][1].append(plain(row.lstrip("*:# ")))
            elif row.startswith("="):
                items.append(("", []))  # a new heading: what follows does not belong to the last quote
        return [
            Found(self.key, line, title, " ".join(filter(None, notes)).lstrip("-–—─ ")[:80], credit)
            for line, notes in items
            if line and " / " not in line and re.search(r"[가-힣]", line)
        ]


def _tidy(text: str) -> str:
    """Without a pair of quotation marks around it, and without a last period, like the other quotes."""
    text = re.sub(r"^[\"'“‘]([^\"'“”‘’]*)[\"'”’]$", r"\1", text.strip()).strip()
    return text[:-1] if text.endswith(".") and not text.endswith("..") else text
