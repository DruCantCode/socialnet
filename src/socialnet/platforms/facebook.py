from __future__ import annotations

import re
from urllib.parse import quote, urlsplit

from ..errors import SocialNetError
from ..models import Item, Results, hashtags, iso, to_int
from .base import paginate
from .meta import MetaPlatform, next_cursor

KEYS = ("FACEBOOK_ACCESS_TOKEN",)


class Facebook(MetaPlatform):
    name = "facebook"
    token = "FACEBOOK_ACCESS_TOKEN"
    _note = ("Page access token untuk halaman yang Anda kelola, atau app dengan "
             "Page Public Content Access untuk halaman publik lain.")
    notes = {"posts": _note, "profile": _note, "comments": _note + " Argumennya ID post atau URL.",
             "search": "Graph API tidak menyediakan pencarian post publik."}

    def table(self):
        return {"get": [("ytdlp", self._ytdlp_get, ())],
                "posts": [("api", self.api_posts, KEYS)],
                "profile": [("api", self.api_profile, KEYS)],
                "comments": [("api", self.api_comments, KEYS)]}

    def _page(self, account: str) -> str:
        if account.startswith(("http://", "https://")):
            account = urlsplit(account).path.strip("/").split("/")[0]
        return quote(account.lstrip("@"), safe="")

    def api_posts(self, account: str, limit: int) -> Results:
        fields = ("id,message,created_time,permalink_url,full_picture,shares,from,"
                  "reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0)")

        def fetch(cursor):
            d = self.graph(f"{self._page(account)}/posts", fields=fields, limit=min(limit, 100),
                           **({"after": cursor} if cursor else {}))
            return d.get("data", []), next_cursor(d)

        def total(p, key):
            return to_int(((p.get(key) or {}).get("summary") or {}).get("total_count"))
        return Results(Item(
            platform=self.name, type="post", id=p["id"], url=p.get("permalink_url"),
            author=(p.get("from") or {}).get("id"), author_name=(p.get("from") or {}).get("name"),
            text=p.get("message"), created_at=iso(p.get("created_time")), likes=total(p, "reactions"),
            comments=total(p, "comments"), shares=to_int((p.get("shares") or {}).get("count")),
            media=[p["full_picture"]] if p.get("full_picture") else [],
            tags=hashtags(p.get("message")), source="api", raw=p) for p in paginate(fetch, limit))

    def api_profile(self, account: str) -> Item:
        d = self.graph(self._page(account), fields="id,name,username,about,link,followers_count")
        return Item(platform=self.name, type="profile", id=d["id"], url=d.get("link"),
                    author=d.get("username"), author_name=d.get("name"), title=d.get("name"),
                    text=d.get("about"), followers=to_int(d.get("followers_count")),
                    source="api", raw=d)

    def api_comments(self, url: str, limit: int) -> Results:
        m = re.search(r"/(\d+)/posts/(?:[^/]+/)?(\d+)", url)
        q = re.search(r"story_fbid=(\d+).*?[?&]id=(\d+)", url)
        if m:
            post = f"{m.group(1)}_{m.group(2)}"
        elif q:
            post = f"{q.group(2)}_{q.group(1)}"
        else:
            raise SocialNetError("ID post tidak terbaca. Pakai https://www.facebook.com/"
                                 "<page_id>/posts/<post_id> (ID ada di kolom 'id' hasil posts(), "
                                 "formatnya <page_id>_<post_id>)")

        def fetch(cursor):
            d = self.graph(f"{post}/comments", limit=min(limit, 100),
                           fields="id,message,created_time,like_count,comment_count,from,permalink_url",
                           **({"after": cursor} if cursor else {}))
            return d.get("data", []), next_cursor(d)
        return Results(Item(
            platform=self.name, type="comment", id=c["id"], url=c.get("permalink_url"),
            author=(c.get("from") or {}).get("id"), author_name=(c.get("from") or {}).get("name"),
            text=c.get("message"), created_at=iso(c.get("created_time")),
            likes=to_int(c.get("like_count")), comments=to_int(c.get("comment_count")),
            tags=hashtags(c.get("message")), source="api", raw=c) for c in paginate(fetch, limit))
