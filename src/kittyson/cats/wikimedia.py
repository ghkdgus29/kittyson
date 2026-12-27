"""commons.wikimedia.org: the cat photos its reviewers named "quality images". No key needed.

About 300 photos, the newest first. Each belongs to its photographer under a license that
allows use with the name shown, so the name and the license go along (Credit).
"""

import re
from collections.abc import AsyncGenerator

import httpx

from kittyson.cats.pick import Candidate
from kittyson.cats.words import names_big_cat
from kittyson.credit import Credit
from kittyson.markup import text_of


class Wikimedia:
    key = "wikimedia"

    URL = "https://commons.wikimedia.org/w/api.php"
    SEARCH = 'deepcat:"Quality images of cats"'  # the category and the ones below it
    LICENSES = ("CC BY", "CC0", "Public domain")  # CC BY covers CC BY-SA. Others (GFDL, FAL) ask for more than a line
    PER_PAGE = 50
    PAGES = 20
    MIN_SIDE = 1024
    WIDTH = 1920       # of the copy asked for: a 16:9 photo is then still 1080 high

    def __init__(self, client: httpx.AsyncClient):
        self._client = client

    async def search(self) -> AsyncGenerator[Candidate, None]:
        more: dict = {}
        for _ in range(self.PAGES):
            params = {
                "action": "query",
                "format": "json",
                "formatversion": 2,
                "generator": "search",
                "gsrsearch": self.SEARCH,
                "gsrnamespace": 6,  # files
                "gsrsort": "create_timestamp_desc",
                "gsrlimit": self.PER_PAGE,
                "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata",
                "iiurlwidth": self.WIDTH,
                "iiextmetadatafilter": "ObjectName|ImageDescription|Artist|LicenseShortName|LicenseUrl",
                "iiextmetadatalanguage": "en",
                **more,
            }
            r = await self._client.get(self.URL, params=params, timeout=20)
            if r.status_code != 200:
                raise RuntimeError(f"wikimedia search answered {r.status_code}: {r.text[:100]}")
            answer = r.json()
            if "error" in answer:
                raise RuntimeError(f"wikimedia search failed: {answer['error'].get('info')}")
            for page in sorted(answer.get("query", {}).get("pages", []), key=lambda page: page["index"]):
                if candidate := self._candidate(page):
                    yield candidate
            more = answer.get("continue")
            if not more:
                break

    def _candidate(self, page: dict) -> Candidate | None:
        """The photo, or None when it is too small, not a photo, or not free enough."""
        info = next(iter(page.get("imageinfo") or []), None)
        if not info or info["mime"] != "image/jpeg" or min(info["width"], info["height"]) < self.MIN_SIDE:
            return None
        meta = {name: text_of(str(entry["value"])) for name, entry in info["extmetadata"].items()}
        license = meta.get("LicenseShortName", "")
        words = f"{meta.get('ObjectName')} {meta.get('ImageDescription')}"
        if not license.startswith(self.LICENSES) or names_big_cat(words):
            return None
        # Some write a whole notice in place of their name: "This photo was taken by … . Feel free to …"
        artist = re.sub(r"^(this )?photo (was )?taken by ", "", meta.get("Artist", ""), flags=re.I).split(" . ")[0]
        return Candidate(
            source=self.key,
            id=f"wikimedia-{page['pageid']}",  # Pixabay's ids are bare numbers too
            url=info.get("thumburl") or info["url"],
            credit=Credit(
                name=f"{artist[:60] or '작가 미상'} / Wikimedia Commons",
                url=info["descriptionurl"],
                license=license,
                license_url=meta.get("LicenseUrl", ""),
            ),
        )
