from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from .. import ytdlp
from ..errors import SocialNetError
from ..models import Item, Results, hashtags, iso, to_int
from .base import Platform


def video_id(url: str) -> str:
    parts = urlsplit(url)
    path = [p for p in parts.path.split("/") if p]
    vid = parse_qs(parts.query).get("v", [""])[0]
    if not vid and path and (parts.hostname or "").endswith("youtu.be"):
        vid = path[0]
    if not vid and len(path) > 1 and path[0] in ("shorts", "live", "embed", "v"):
        vid = path[1]
    if not re.fullmatch(r"[\w-]{11}", vid):
        raise SocialNetError(f"Bukan URL video YouTube: {url}")
    return vid


def channel_url(account: str) -> str:
    if account.startswith(("http://", "https://")):
        from ..client import detect_platform
        if detect_platform(account) != "youtube":
            raise SocialNetError(f"Bukan URL YouTube: {account}")
        return re.sub(r"/(videos|shorts|streams|featured|about)/?$", "", account.rstrip("/"))
    if re.fullmatch(r"UC[\w-]{22}", account):
        return f"https://www.youtube.com/channel/{account}"
    return f"https://www.youtube.com/@{account.lstrip('@')}"


class YouTube(Platform):
    name = "youtube"

    def table(self):
        return {"get": [("ytdlp", self._ytdlp_get), ("oembed", self.oembed_get)],
                "posts": [("ytdlp", self.ytdlp_posts)],
                "profile": [("ytdlp", self.ytdlp_profile)],
                "search": [("ytdlp", self.ytdlp_search)],
                "comments": [("ytdlp", self.ytdlp_comments)]}

    def oembed_get(self, url: str) -> Item:
        vid = video_id(url)
        link = f"https://www.youtube.com/watch?v={vid}"
        d = self.http.json("https://www.youtube.com/oembed", {"url": link, "format": "json"})
        return Item(platform=self.name, type="video", id=vid, url=link,
                    author=(d.get("author_url") or "").rsplit("/", 1)[-1].lstrip("@") or None,
                    author_name=d.get("author_name"), title=d.get("title"),
                    media=[d["thumbnail_url"]] if d.get("thumbnail_url") else [],
                    source="oembed", raw=d)

    def ytdlp_posts(self, account: str, limit: int) -> Results:
        info = ytdlp.extract(self.client, self.name, channel_url(account) + "/videos",
                             extract_flat="in_playlist", playlistend=limit)
        out = Results()
        for e in info.get("entries") or []:
            if e:
                # daftar 'flat' tidak memuat nama channel di tiap video
                e = {**e, **{k: e.get(k) or info.get(k) for k in ("channel", "uploader", "uploader_id")}}
                out.append(ytdlp.to_item(e, self.name))
        return out

    def ytdlp_profile(self, account: str) -> Item:
        info = ytdlp.extract(self.client, self.name, channel_url(account) + "/videos",
                             extract_flat="in_playlist", playlistend=1)
        item = ytdlp.to_item(info, self.name)
        item.type, item.id = "profile", info.get("channel_id") or info.get("id")
        item.url = info.get("channel_url") or item.url
        item.title, item.views = info.get("channel"), None
        return item

    def ytdlp_search(self, query: str, limit: int) -> Results:
        info = ytdlp.extract(self.client, self.name, f"ytsearch{limit}:{query}", extract_flat="in_playlist")
        return Results(ytdlp.to_item(e, self.name) for e in info.get("entries") or [] if e)

    def ytdlp_comments(self, url: str, limit: int) -> Results:
        vid = video_id(url)
        link = f"https://www.youtube.com/watch?v={vid}"
        info = ytdlp.extract(self.client, self.name, link, noplaylist=True, getcomments=True, extractor_args={
            "youtube": {"max_comments": [str(limit), str(limit), "0", "0"]}})
        return Results(Item(
            platform=self.name, type="comment", id=c.get("id"), url=f"{link}&lc={c.get('id')}",
            author=(c.get("author") or "").lstrip("@") or None, author_name=c.get("author"),
            text=c.get("text"), created_at=iso(c.get("timestamp")), likes=to_int(c.get("like_count")),
            tags=hashtags(c.get("text")), source="ytdlp", raw=c)
            for c in (info.get("comments") or [])[:limit])
