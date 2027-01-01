from __future__ import annotations

import re
import time
from urllib.parse import quote

from ..errors import CredentialsError, NotFoundError, SocialNetError
from ..models import Item, Results, hashtags, iso, to_int
from .base import Platform, paginate

KEYS = ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "SOCIALNET_USER_AGENT")
_NOTE = ("Reddit menutup akses tanpa login dan tidak menerima app baru sejak 31 Okt 2026; "
         "hanya app yang sudah disetujui, dan API publik berakhir Maret 2027. Alternatif: simpan "
         "halaman dari browser lalu `socialnet parse file.html`.")


class Reddit(Platform):
    name = "reddit"
    notes = {op: _NOTE for op in ("get", "posts", "profile", "search", "comments")}

    def __init__(self, client):
        super().__init__(client)
        self._token, self._expires = "", 0.0

    def table(self):
        return {op: [("api", getattr(self, "api_" + op), KEYS)] for op in self.notes}

    def _api(self, path: str, **params):
        if time.monotonic() >= self._expires:
            d = self.http.json("https://www.reddit.com/api/v1/access_token", method="POST",
                               data={"grant_type": "client_credentials"},
                               auth=(self.cred("REDDIT_CLIENT_ID"), self.cred("REDDIT_CLIENT_SECRET")))
            if "access_token" not in d:
                raise CredentialsError(f"Reddit menolak kredensial: {d.get('error', '?')}")
            self._token = d["access_token"]
            self._expires = time.monotonic() + d.get("expires_in", 3600) - 60
        return self.http.json(f"https://oauth.reddit.com/{path}", {**params, "raw_json": 1},
                              {"Authorization": f"Bearer {self._token}"})

    def _item(self, d: dict) -> Item:
        comment = "body" in d
        text = d.get("body") if comment else d.get("selftext")
        link = d.get("url_overridden_by_dest")
        return Item(
            platform=self.name, type="comment" if comment else "video" if d.get("is_video") else "post",
            id=d["id"], url="https://www.reddit.com" + d.get("permalink", ""), author=d.get("author"),
            title=d.get("title"), text=text or None, created_at=iso(d.get("created_utc")),
            likes=to_int(d.get("score")), comments=to_int(d.get("num_comments")),
            media=[link] if link else [],
            tags=[d["subreddit"].lower()] if d.get("subreddit") else hashtags(text),
            source="api", raw=d)

    def _listing(self, path: str, limit: int, **params) -> Results:
        def fetch(cursor):
            d = self._api(path, limit=min(limit, 100), **params,
                          **({"after": cursor} if cursor else {}))["data"]
            return [c["data"] for c in d["children"]], d.get("after")
        return Results(self._item(x) for x in paginate(fetch, limit))

    @staticmethod
    def _post_id(url: str) -> str:
        m = re.search(r"/comments/(\w+)|redd\.it/(\w+)", url)
        if not m:
            raise SocialNetError(f"Bukan URL post Reddit: {url}")
        return m.group(1) or m.group(2)

    def api_get(self, url: str) -> Item:
        rows = self._listing("api/info", 1, id=f"t3_{self._post_id(url)}")
        if not rows:
            raise NotFoundError("Post Reddit tidak ditemukan")
        return rows[0]

    def api_posts(self, account: str, limit: int) -> Results:
        """'python' atau 'r/python' untuk subreddit, 'u/nama' untuk pengguna."""
        m = re.search(r"(?:^|/)(u|user|r)/([\w-]+)", account)
        kind, name = (m.group(1), m.group(2)) if m else ("r", account)
        path = f"r/{quote(name, safe='')}/new" if kind == "r" else f"user/{name}/submitted"
        return self._listing(path, limit)

    def api_profile(self, account: str) -> Item:
        m = re.search(r"(?:^|/)(u|user|r)/([\w-]+)", account)
        kind, name = (m.group(1), m.group(2)) if m else ("r", quote(account, safe=""))
        if kind == "r":
            d = self._api(f"r/{name}/about")["data"]
            return Item(platform=self.name, type="profile", id=d.get("id"),
                        url=f"https://www.reddit.com/r/{name}/", author=d.get("display_name"),
                        title=d.get("title"), text=d.get("public_description"),
                        created_at=iso(d.get("created_utc")), followers=to_int(d.get("subscribers")),
                        source="api", raw=d)
        d = self._api(f"user/{name}/about")["data"]
        return Item(platform=self.name, type="profile", id=d.get("id"), author=d.get("name"),
                    url=f"https://www.reddit.com/user/{name}/", created_at=iso(d.get("created_utc")),
                    likes=to_int(d.get("total_karma")), source="api", raw=d)

    def api_search(self, query: str, limit: int) -> Results:
        return self._listing("search", limit, q=query, type="link", sort="new")

    def api_comments(self, url: str, limit: int) -> Results:
        data = self._api(f"comments/{self._post_id(url)}", limit=min(limit, 500))
        out, stack = Results(), list(reversed(data[1]["data"]["children"]))
        while stack and len(out) < limit:
            node = stack.pop()
            if node["kind"] != "t1":  # 'more' = komentar yang belum dimuat
                continue
            out.append(self._item(node["data"]))
            replies = node["data"].get("replies")
            if isinstance(replies, dict):
                stack.extend(reversed(replies["data"]["children"]))
        return out
