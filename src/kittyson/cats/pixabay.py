"""pixabay.com: free with an API key, searched for cat photos.

The search answers in a fixed order: the most popular first, and when those are used up, the
newest. It can hand back something that is not a cat, so only photos whose tags name one are
passed on.
"""

from collections.abc import AsyncGenerator, AsyncIterator

import httpx

from kittyson.cats.pick import Candidate
from kittyson.cats.words import described_as_cat
from kittyson.credit import Credit


class Pixabay:
    key = "pixabay"

    URL = "https://pixabay.com/api/"
    LICENSE = "Pixabay Content License"
    LICENSE_URL = "https://pixabay.com/service/license-summary/"
    ORDERS = ("popular", "latest")
    PER_PAGE = 100
    PAGES = 5          # Pixabay hands out the first 500 photos of a search, no more
    MIN_SIDE = 1024    # of the original, so the widget's square is not blown up

    def __init__(self, client: httpx.AsyncClient, api_key: str):
        self._client = client
        self._api_key = api_key

    async def search(self) -> AsyncGenerator[Candidate, None]:
        if not self._api_key:
            raise RuntimeError("no Pixabay key (KITTYSON_PIXABAY_KEY)")
        found: set[str] = set()  # a popular photo can be among the newest too
        async for hit in self._hits():
            id, tags = str(hit["id"]), hit.get("tags") or ""
            if id in found or not described_as_cat(tags):
                continue
            found.add(id)
            credit = Credit(
                name=f"{hit.get('user') or '작가 미상'} / Pixabay",
                url=hit.get("pageURL") or "https://pixabay.com",
                license=self.LICENSE,
                license_url=self.LICENSE_URL,
            )
            yield Candidate(source=self.key, id=id, url=hit["largeImageURL"], credit=credit)

    async def _hits(self) -> AsyncIterator[dict]:
        for order in self.ORDERS:
            for page in range(1, self.PAGES + 1):
                params = {
                    "key": self._api_key,
                    "q": "cat",
                    "image_type": "photo",
                    "safesearch": "true",
                    "min_width": self.MIN_SIDE,
                    "min_height": self.MIN_SIDE,
                    "order": order,
                    "per_page": self.PER_PAGE,
                    "page": page,
                }
                r = await self._client.get(self.URL, params=params, timeout=20)
                if r.status_code != 200:
                    # Not raise_for_status(): its message has the URL in it, and the URL has the key.
                    raise RuntimeError(f"pixabay search answered {r.status_code}: {r.text[:100]}")
                hits = r.json()["hits"]
                for hit in hits:
                    yield hit
                if len(hits) < self.PER_PAGE:  # the last page
                    break
