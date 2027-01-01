from __future__ import annotations

import re

from .. import ytdlp
from ..models import Item, Results, hashtags
from .base import Platform


class TikTok(Platform):
    name = "tiktok"
    notes = {
        "profile": "Pakai posts() untuk daftar video sebuah akun.",
        "search": "TikTok hanya membuka pencarian lewat Research API untuk peneliti yang disetujui.",
        "comments": "TikTok hanya membuka komentar lewat Research API untuk peneliti yang disetujui.",
    }

    def table(self):
        return {"get": [("ytdlp", self._ytdlp_get, ()), ("oembed", self.oembed_get, ())],
                "posts": [("ytdlp", self.ytdlp_posts, ())]}

    def oembed_get(self, url: str) -> Item:
        d = self.http.json("https://www.tiktok.com/oembed", {"url": url})
        m = re.search(r"/(?:video|photo)/(\d+)", url)
        return Item(platform=self.name, type="video",
                    id=d.get("embed_product_id") or (m.group(1) if m else None), url=url,
                    author=d.get("author_unique_id")
                    or (d.get("author_url") or "").rsplit("@", 1)[-1] or None,
                    author_name=d.get("author_name"), title=d.get("title"), text=d.get("title"),
                    media=[d["thumbnail_url"]] if d.get("thumbnail_url") else [],
                    tags=hashtags(d.get("title")), source="oembed", raw=d)

    def ytdlp_posts(self, account: str, limit: int) -> Results:
        m = re.search(r"tiktok\.com/@([\w.\-]+)", account)
        user = m.group(1) if m else account.lstrip("@")
        info = ytdlp.extract(self.client, f"https://www.tiktok.com/@{user}",
                             extract_flat="in_playlist", playlistend=limit)
        return Results(ytdlp.to_item({"uploader": user, **e}, self.name)
                       for e in info.get("entries") or [] if e)
