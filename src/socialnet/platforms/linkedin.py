from __future__ import annotations

import re

from ..errors import SocialNetError
from ..models import Item, Results, hashtags, iso
from .base import Platform, paginate

KEYS = ("LINKEDIN_ACCESS_TOKEN", "LINKEDIN_API_VERSION")
_SAVE = ("LinkedIn melarang scraping. Simpan halamannya dari browser (Ctrl+S), lalu pakai "
         "parse_file() atau `socialnet parse file.html`.")


class LinkedIn(Platform):
    name = "linkedin"
    notes = {"get": _SAVE, "profile": _SAVE, "search": _SAVE, "comments": _SAVE,
             "posts": "Hanya Company Page yang Anda kelola, lewat Community Management API. "
                      "LINKEDIN_API_VERSION berformat YYYYMM."}

    def table(self):
        return {"posts": [("api", self.api_posts, KEYS)]}

    def api_posts(self, account: str, limit: int) -> Results:
        m = re.fullmatch(r"(?:urn:li:organization:)?(\d+)", account)
        if not m:
            raise SocialNetError("Pakai ID organisasi LinkedIn, mis. 1234567")
        headers = {"Authorization": f"Bearer {self.cred('LINKEDIN_ACCESS_TOKEN')}",
                   "LinkedIn-Version": self.cred("LINKEDIN_API_VERSION"),
                   "X-Restli-Protocol-Version": "2.0.0", "X-RestLi-Method": "FINDER"}
        size = min(limit, 100)

        def fetch(start):
            d = self.http.json("https://api.linkedin.com/rest/posts", {
                "author": f"urn:li:organization:{m.group(1)}", "q": "author",
                "count": size, "start": start or 0, "sortBy": "LAST_MODIFIED"}, headers)
            rows = d.get("elements", [])
            return rows, (start or 0) + size if len(rows) == size else None
        return Results(Item(
            platform=self.name, type="post", id=p["id"],
            url=f"https://www.linkedin.com/feed/update/{p['id']}/", author=p.get("author"),
            text=p.get("commentary"),
            created_at=iso((p.get("publishedAt") or p.get("createdAt") or 0) / 1000 or None),
            tags=hashtags(re.sub(r"\{hashtag\|\\?#\|([^}]+)\}", r"#\1", p.get("commentary") or "")),
            source="api", raw=p) for p in paginate(fetch, limit))
