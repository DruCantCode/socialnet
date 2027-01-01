from __future__ import annotations

import html
import re

from ..errors import NotFoundError, SocialNetError
from ..models import Item, Results, hashtags, iso, to_int
from .base import Platform, paginate

API = "https://api.x.com/2/"
KEYS = ("X_BEARER_TOKEN",)
TWEET = {"tweet.fields": "created_at,public_metrics,author_id,conversation_id,entities,lang",
         "expansions": "author_id,attachments.media_keys",
         "user.fields": "username,name,public_metrics",
         "media.fields": "url,preview_image_url"}


class Twitter(Platform):
    name = "twitter"
    _note = "X API berbayar per pemakaian; lihat console.x.com."
    notes = {"posts": _note, "profile": _note, "search": _note + " Hanya post 7 hari terakhir.",
             "comments": _note + " Hanya balasan 7 hari terakhir."}

    def table(self):
        return {"get": [("api", self.api_get, KEYS), ("oembed", self.oembed_get, ())],
                "posts": [("api", self.api_posts, KEYS)],
                "profile": [("api", self.api_profile, KEYS)],
                "search": [("api", self.api_search, KEYS)],
                "comments": [("api", self.api_comments, KEYS)]}

    def _api(self, path: str, **params) -> dict:
        d = self.http.json(API + path, params,
                           {"Authorization": f"Bearer {self.cred('X_BEARER_TOKEN')}"})
        if "data" not in d and d.get("errors"):
            raise NotFoundError(f"X: {d['errors'][0].get('detail', 'tidak ditemukan')}")
        return d

    @staticmethod
    def _id(url: str) -> str:
        m = re.search(r"/status(?:es)?/(\d+)", url)
        if not m:
            raise SocialNetError(f"Bukan URL post X: {url}")
        return m.group(1)

    def _items(self, d: dict, type_: str = "post") -> list[Item]:
        inc = d.get("includes", {})
        users = {u["id"]: u for u in inc.get("users", [])}
        media = {m["media_key"]: m.get("url") or m.get("preview_image_url") for m in inc.get("media", [])}
        rows = d.get("data") or []
        out = []
        for t in rows if isinstance(rows, list) else [rows]:
            u, pm = users.get(t.get("author_id"), {}), t.get("public_metrics", {})
            keys = (t.get("attachments") or {}).get("media_keys", [])
            out.append(Item(
                platform=self.name, type=type_, id=t["id"],
                url=f"https://x.com/{u.get('username', 'i')}/status/{t['id']}",
                author=u.get("username"), author_name=u.get("name"), text=t.get("text"),
                created_at=iso(t.get("created_at")), likes=to_int(pm.get("like_count")),
                comments=to_int(pm.get("reply_count")), shares=to_int(pm.get("retweet_count")),
                views=to_int(pm.get("impression_count")),
                followers=to_int(u.get("public_metrics", {}).get("followers_count")),
                media=[media[k] for k in keys if media.get(k)], tags=hashtags(t.get("text")),
                source="api", raw=t))
        return out

    def api_get(self, url: str) -> Item:
        return self._items(self._api(f"tweets/{self._id(url)}", **TWEET))[0]

    def oembed_get(self, url: str) -> Item:
        tid = self._id(url)
        d = self.http.json("https://publish.twitter.com/oembed",
                           {"url": url, "omit_script": "true", "dnt": "true"})
        m = re.search(r"<p[^>]*>(.*?)</p>", d.get("html") or "", re.S)
        text = re.sub(r"<br\s*/?>", "\n", m.group(1)) if m else ""
        text = html.unescape(re.sub(r"<[^>]+>", "", text)).strip()
        return Item(platform=self.name, type="post", id=tid, url=d.get("url") or url,
                    author=(d.get("author_url") or "").rstrip("/").rsplit("/", 1)[-1] or None,
                    author_name=d.get("author_name"), text=text or None, tags=hashtags(text),
                    source="oembed", raw=d)

    def _user(self, account: str) -> dict:
        m = re.search(r"(?:twitter|x)\.com/(\w+)", account)
        user = m.group(1) if m else account.lstrip("@")
        if not re.fullmatch(r"\w{1,15}", user):
            raise SocialNetError(f"Username X tidak valid: {account}")
        return self._api(f"users/by/username/{user}", **{
            "user.fields": "created_at,description,public_metrics,profile_image_url"})["data"]

    def api_profile(self, account: str) -> Item:
        u = self._user(account)
        return Item(platform=self.name, type="profile", id=u["id"], author=u["username"],
                    url=f"https://x.com/{u['username']}", author_name=u.get("name"),
                    title=u.get("name"), text=u.get("description"), created_at=iso(u.get("created_at")),
                    followers=to_int(u.get("public_metrics", {}).get("followers_count")),
                    media=[u["profile_image_url"]] if u.get("profile_image_url") else [],
                    source="api", raw=u)

    def _pages(self, path: str, limit: int, floor: int, type_: str = "post", **params) -> Results:
        def fetch(cursor):
            d = self._api(path, **TWEET, **params, max_results=max(floor, min(limit, 100)),
                          **({"pagination_token": cursor} if cursor else {}))
            return self._items(d, type_), d.get("meta", {}).get("next_token")
        return Results(paginate(fetch, limit))

    def api_posts(self, account: str, limit: int) -> Results:
        return self._pages(f"users/{self._user(account)['id']}/tweets", limit, 5)

    def api_search(self, query: str, limit: int) -> Results:
        return self._pages("tweets/search/recent", limit, 10, query=query)

    def api_comments(self, url: str, limit: int) -> Results:
        return self._pages("tweets/search/recent", limit, 10, "comment",
                           query=f"conversation_id:{self._id(url)} is:reply")
