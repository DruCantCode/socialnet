from __future__ import annotations

import re

from ..errors import NotFoundError, SocialNetError
from ..models import Item, Results, hashtags, iso, to_int
from .base import Platform, paginate
from .meta import next_cursor

API = "https://graph.threads.com/"
KEYS = ("THREADS_ACCESS_TOKEN",)
FIELDS = "id,text,media_type,media_url,permalink,timestamp,username,topic_tag"


class Threads(Platform):
    name = "threads"
    notes = {"get": "Butuh izin threads_basic dan threads_profile_discovery.",
             "posts": "Butuh izin threads_basic dan threads_profile_discovery.",
             "profile": "Butuh izin threads_basic dan threads_profile_discovery.",
             "search": "Butuh izin threads_keyword_search; sebelum app disetujui hanya mencari post sendiri.",
             "comments": "Threads API hanya membuka balasan di post milik sendiri."}

    def table(self):
        return {"get": [("api", self.api_get, KEYS)],
                "posts": [("api", self.api_posts, KEYS)],
                "profile": [("api", self.api_profile, KEYS)],
                "search": [("api", self.api_search, KEYS)]}

    def _api(self, path: str, **params) -> dict:
        return self.http.json(f"{API}v1.0/{path}",
                              {**params, "access_token": self.cred("THREADS_ACCESS_TOKEN")})

    def api_get(self, url: str) -> Item:
        # API tidak bisa mencari lewat URL, jadi cocokkan dengan 100 post terbaru akunnya.
        m = re.search(r"/@([\w.]+)/post/([\w-]+)", url)
        if not m:
            raise SocialNetError(f"Bukan URL post Threads: {url}")
        for item in self.api_posts(m.group(1), 100):
            if f"/post/{m.group(2)}" in (item.url or ""):
                return item
        raise NotFoundError("Post tidak ada di 100 post terbaru akun tersebut")

    def _list(self, path: str, limit: int, **params) -> Results:
        def fetch(cursor):
            d = self._api(path, fields=FIELDS, limit=min(limit, 100), **params,
                          **({"after": cursor} if cursor else {}))
            return d.get("data", []), next_cursor(d)
        return Results(Item(
            platform=self.name, type="post", id=p["id"], url=p.get("permalink"),
            author=p.get("username"), text=p.get("text"), created_at=iso(p.get("timestamp")),
            media=[p["media_url"]] if p.get("media_url") else [],
            tags=list(dict.fromkeys(hashtags(p.get("text"))
                                    + ([p["topic_tag"].lower()] if p.get("topic_tag") else []))),
            source="api", raw=p) for p in paginate(fetch, limit))

    @staticmethod
    def _user(account: str) -> str:
        m = re.search(r"threads\.(?:net|com)/@([\w.]+)", account)
        return m.group(1) if m else account.lstrip("@")

    def api_posts(self, account: str, limit: int) -> Results:
        return self._list("profile_posts", limit, username=self._user(account))

    def api_search(self, query: str, limit: int) -> Results:
        mode = {"search_mode": "TAG"} if query.startswith("#") else {}
        return self._list("keyword_search", limit, q=query.lstrip("#"), **mode)

    def api_profile(self, account: str) -> Item:
        d = self._api("profile_lookup", username=self._user(account))
        return Item(platform=self.name, type="profile", id=d.get("id"), author=d.get("username"),
                    url=f"https://www.threads.com/@{d.get('username')}", author_name=d.get("name"),
                    title=d.get("name"), text=d.get("biography"),
                    followers=to_int(d.get("follower_count")), likes=to_int(d.get("likes_count")),
                    views=to_int(d.get("views_count")), source="api", raw=d)
