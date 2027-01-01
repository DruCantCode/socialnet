from __future__ import annotations

import re

from ..errors import NotFoundError, SocialNetError
from ..models import Item, Results, hashtags, iso, to_int
from .base import paginate
from .meta import MetaPlatform, next_cursor

KEYS = ("INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_USER_ID")
MEDIA = "id,caption,media_type,media_url,permalink,timestamp,like_count,comments_count"


class Instagram(MetaPlatform):
    name = "instagram"
    token = "INSTAGRAM_ACCESS_TOKEN"
    _note = ("Butuh akun Instagram Business/Creator Anda sendiri; akun yang dibaca juga harus "
             "akun profesional (Business Discovery).")
    notes = {"posts": _note, "profile": _note,
             "search": "Pencarian hashtag butuh Instagram Public Content Access; "
                       "maksimal 30 hashtag unik per 7 hari.",
             "comments": "Graph API hanya membuka komentar di media milik akun sendiri."}

    def table(self):
        return {"get": [("ytdlp", self._ytdlp_get, ())],
                "posts": [("api", self.api_posts, KEYS)],
                "profile": [("api", self.api_profile, KEYS)],
                "search": [("api", self.api_search, KEYS)]}

    def _discover(self, account: str, fields: str) -> dict:
        m = re.search(r"instagram\.com/([\w.]+)", account)
        user = m.group(1) if m else account.lstrip("@")
        if not re.fullmatch(r"[\w.]{1,30}", user):
            raise SocialNetError(f"Username Instagram tidak valid: {account}")
        d = self.graph(self.cred("INSTAGRAM_USER_ID"),
                       fields=f"business_discovery.username({user}){{{fields}}}")
        if "business_discovery" not in d:
            raise NotFoundError(f"Akun profesional tidak ditemukan: {user}")
        return d["business_discovery"]

    def _item(self, m: dict, user: str | None) -> Item:
        return Item(
            platform=self.name, type="video" if m.get("media_type") == "VIDEO" else "post",
            id=m["id"], url=m.get("permalink"), author=user, text=m.get("caption"),
            created_at=iso(m.get("timestamp")), likes=to_int(m.get("like_count")),
            comments=to_int(m.get("comments_count")), views=to_int(m.get("view_count")),
            media=[m["media_url"]] if m.get("media_url") else [],
            tags=hashtags(m.get("caption")), source="api", raw=m)

    def api_posts(self, account: str, limit: int) -> Results:
        user = {}

        def fetch(cursor):
            after = f".after({cursor})" if cursor else ""
            d = self._discover(account, f"username,media{after}.limit({min(limit, 50)})"
                                        f"{{{MEDIA},view_count}}")
            user["name"] = d.get("username")
            media = d.get("media") or {}
            # Business Discovery memberi cursor tanpa paging.next
            return media.get("data", []), ((media.get("paging") or {}).get("cursors") or {}).get("after")
        return Results(self._item(m, user["name"]) for m in paginate(fetch, limit))

    def api_profile(self, account: str) -> Item:
        d = self._discover(account, "id,username,name,biography,followers_count,media_count,"
                                    "profile_picture_url")
        return Item(platform=self.name, type="profile", id=d.get("id"), author=d.get("username"),
                    url=f"https://www.instagram.com/{d.get('username')}/", author_name=d.get("name"),
                    title=d.get("name"), text=d.get("biography"),
                    followers=to_int(d.get("followers_count")),
                    media=[d["profile_picture_url"]] if d.get("profile_picture_url") else [],
                    source="api", raw=d)

    def api_search(self, query: str, limit: int) -> Results:
        tag = query.lstrip("#")
        if not re.fullmatch(r"\w+", tag):
            raise SocialNetError("Instagram hanya mendukung pencarian satu hashtag tanpa spasi")
        me = self.cred("INSTAGRAM_USER_ID")
        found = self.graph("ig_hashtag_search", user_id=me, q=tag).get("data") or []
        if not found:
            raise NotFoundError(f"Hashtag tidak ditemukan: #{tag}")

        def fetch(cursor):
            d = self.graph(f"{found[0]['id']}/top_media", user_id=me, fields=MEDIA,
                           limit=min(limit, 50), **({"after": cursor} if cursor else {}))
            return d.get("data", []), next_cursor(d)
        return Results(self._item(m, None) for m in paginate(fetch, limit))
