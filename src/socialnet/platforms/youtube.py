from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from .. import ytdlp
from ..errors import NotFoundError, SocialNetError
from ..models import Item, Results, hashtags, iso, to_int
from .base import Platform, paginate

API = "https://www.googleapis.com/youtube/v3/"
KEY = ("YOUTUBE_API_KEY",)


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
        return {
            "get": [("api", self.api_get, KEY), ("ytdlp", self._ytdlp_get, ()),
                    ("oembed", self.oembed_get, ())],
            "posts": [("api", self.api_posts, KEY), ("ytdlp", self.ytdlp_posts, ())],
            "profile": [("api", self.api_profile, KEY), ("ytdlp", self.ytdlp_profile, ())],
            "search": [("api", self.api_search, KEY), ("ytdlp", self.ytdlp_search, ())],
            "comments": [("api", self.api_comments, KEY), ("ytdlp", self.ytdlp_comments, ())],
        }

    # --- YouTube Data API v3 ---
    def _api(self, path: str, **params):
        return self.http.json(API + path, {**params, "key": self.cred("YOUTUBE_API_KEY")})

    def _videos(self, ids: list[str]) -> list[Item]:
        items = []
        for i in range(0, len(ids), 50):
            data = self._api("videos", part="snippet,statistics", id=",".join(ids[i:i + 50]),
                             maxResults=50)
            items += [self._video(v) for v in data.get("items", [])]
        return items

    def _video(self, v: dict) -> Item:
        s, st = v["snippet"], v.get("statistics", {})
        thumbs = list((s.get("thumbnails") or {}).values())
        return Item(
            platform=self.name, type="video", id=v["id"],
            url=f"https://www.youtube.com/watch?v={v['id']}", author=s.get("channelId"),
            author_name=s.get("channelTitle"), title=s.get("title"), text=s.get("description"),
            created_at=iso(s.get("publishedAt")), likes=to_int(st.get("likeCount")),
            comments=to_int(st.get("commentCount")), views=to_int(st.get("viewCount")),
            media=[thumbs[-1]["url"]] if thumbs else [],
            tags=list(dict.fromkeys([t.lower() for t in s.get("tags", [])]
                                    + hashtags(s.get("description")))), source="api", raw=v)

    def api_get(self, url: str) -> Item:
        items = self._videos([video_id(url)])
        if not items:
            raise NotFoundError("Video tidak ditemukan atau privat")
        return items[0]

    def _channel(self, account: str) -> dict:
        tail = channel_url(account).rsplit("/", 1)[-1]
        key = "id" if re.fullmatch(r"UC[\w-]{22}", tail) else "forHandle"
        data = self._api("channels", part="snippet,statistics,contentDetails", **{key: tail})
        if not data.get("items"):
            raise NotFoundError(f"Channel tidak ditemukan: {account}")
        return data["items"][0]

    def api_profile(self, account: str) -> Item:
        c = self._channel(account)
        s, st = c["snippet"], c.get("statistics", {})
        return Item(
            platform=self.name, type="profile", id=c["id"],
            url=f"https://www.youtube.com/channel/{c['id']}",
            author=(s.get("customUrl") or "").lstrip("@") or None, author_name=s.get("title"),
            title=s.get("title"), text=s.get("description"), created_at=iso(s.get("publishedAt")),
            views=to_int(st.get("viewCount")), followers=to_int(st.get("subscriberCount")),
            source="api", raw=c)

    def api_posts(self, account: str, limit: int) -> Results:
        playlist = self._channel(account)["contentDetails"]["relatedPlaylists"]["uploads"]

        def fetch(cursor):
            d = self._api("playlistItems", part="contentDetails", playlistId=playlist,
                          maxResults=min(limit, 50), **({"pageToken": cursor} if cursor else {}))
            return [x["contentDetails"]["videoId"] for x in d.get("items", [])], d.get("nextPageToken")
        return Results(self._videos(list(paginate(fetch, limit))))

    def api_search(self, query: str, limit: int) -> Results:
        def fetch(cursor):
            d = self._api("search", part="id", type="video", q=query, maxResults=min(limit, 50),
                          **({"pageToken": cursor} if cursor else {}))
            return [x["id"]["videoId"] for x in d.get("items", [])], d.get("nextPageToken")
        return Results(self._videos(list(paginate(fetch, limit))))

    def api_comments(self, url: str, limit: int) -> Results:
        vid = video_id(url)

        def fetch(cursor):
            d = self._api("commentThreads", part="snippet", videoId=vid, textFormat="plainText",
                          maxResults=min(limit, 100), **({"pageToken": cursor} if cursor else {}))
            return d.get("items", []), d.get("nextPageToken")
        out = Results()
        for c in paginate(fetch, limit):
            s = c["snippet"]["topLevelComment"]["snippet"]
            out.append(Item(
                platform=self.name, type="comment", id=c["id"],
                url=f"https://www.youtube.com/watch?v={vid}&lc={c['id']}",
                author=(s.get("authorDisplayName") or "").lstrip("@") or None,
                author_name=s.get("authorDisplayName"), text=s.get("textOriginal") or s.get("textDisplay"),
                created_at=iso(s.get("publishedAt")), likes=to_int(s.get("likeCount")),
                comments=to_int(c["snippet"].get("totalReplyCount")),
                tags=hashtags(s.get("textOriginal")), source="api", raw=c))
        return out

    # --- tanpa kunci ---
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
        info = ytdlp.extract(self.client, channel_url(account) + "/videos",
                             extract_flat="in_playlist", playlistend=limit)
        out = Results()
        for e in info.get("entries") or []:
            if e:
                # daftar 'flat' tidak memuat nama channel di tiap video
                e = {**e, **{k: e.get(k) or info.get(k) for k in ("channel", "uploader", "uploader_id")}}
                out.append(ytdlp.to_item(e, self.name))
        return out

    def ytdlp_profile(self, account: str) -> Item:
        info = ytdlp.extract(self.client, channel_url(account) + "/videos",
                             extract_flat="in_playlist", playlistend=1)
        item = ytdlp.to_item(info, self.name)
        item.type, item.id = "profile", info.get("channel_id") or info.get("id")
        item.url = info.get("channel_url") or item.url
        item.title, item.views = info.get("channel"), None
        return item

    def ytdlp_search(self, query: str, limit: int) -> Results:
        info = ytdlp.extract(self.client, f"ytsearch{limit}:{query}", extract_flat="in_playlist")
        return Results(ytdlp.to_item(e, self.name) for e in info.get("entries") or [] if e)

    def ytdlp_comments(self, url: str, limit: int) -> Results:
        vid = video_id(url)
        link = f"https://www.youtube.com/watch?v={vid}"
        info = ytdlp.extract(self.client, link, noplaylist=True, getcomments=True, extractor_args={
            "youtube": {"max_comments": [str(limit), str(limit), "0", "0"]}})
        return Results(Item(
            platform=self.name, type="comment", id=c.get("id"), url=f"{link}&lc={c.get('id')}",
            author=(c.get("author") or "").lstrip("@") or None, author_name=c.get("author"),
            text=c.get("text"), created_at=iso(c.get("timestamp")), likes=to_int(c.get("like_count")),
            tags=hashtags(c.get("text")), source="ytdlp", raw=c)
            for c in (info.get("comments") or [])[:limit])
