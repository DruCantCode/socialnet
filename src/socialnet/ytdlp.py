"""Jembatan ke yt-dlp (metadata saja, tidak mengunduh video)."""
from __future__ import annotations

import io
from typing import Any

from . import cookies
from .errors import BlockedError, LoginRequiredError, NotFoundError, RateLimitError, SocialNetError
from .models import Item, hashtags, iso, to_int


class _Quiet:
    def debug(self, msg): pass
    info = warning = error = debug


def extract(client, platform: str, url: str, **options) -> dict[str, Any]:
    import yt_dlp
    opts = {"quiet": True, "no_warnings": True, "logger": _Quiet(), "skip_download": True,
            "ignore_no_formats_error": True, "socket_timeout": client.timeout,
            "sleep_interval_requests": client.delay, "cachedir": False, **options}
    jar = client.cookies.get(platform)
    if jar:
        opts["cookiefile"] = io.StringIO(jar)  # tetap di memori, tidak ditulis ke disk
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.sanitize_info(ydl.extract_info(url, download=False))
    except yt_dlp.utils.YoutubeDLError as e:
        raise _error(str(e), platform, jar) from None
    if not info:
        raise NotFoundError("yt-dlp tidak menemukan data")
    return info


def _error(text: str, platform: str, jar: str | None) -> SocialNetError:
    text = text.removeprefix("ERROR: ").split("; please report")[0][:400]
    low = text.lower()
    if "429" in low:
        return RateLimitError(text)
    if "log in" in low or "login" in low or "cookies" in low or "sign in" in low:
        if not jar:
            hint = f'isi cookie login: SocialNet(cookies={{"{platform}": "..."}})'
        elif not cookies.has_login(platform, jar):
            hint = (f"cookie '{cookies.LOGIN_COOKIE[platform]}' tidak ada; pastikan sudah login dan "
                    "salin header Cookie dari tab Network")
        else:
            hint = "cookie ditolak, mungkin kedaluwarsa; salin ulang dari browser"
        return LoginRequiredError(f"{platform} meminta login, {hint}. ({text.split(' Use --cookies')[0]})")
    if "rate-limit" in low or "rate limit" in low:
        return RateLimitError(text)
    if "403" in low or "blocked" in low:
        return BlockedError(text)
    if "404" in low or "unavailable" in low or "private" in low or "not exist" in low:
        return NotFoundError(text)
    return SocialNetError(text)


def to_item(info: dict[str, Any], platform: str) -> Item:
    text = info.get("description")
    author = info.get("uploader_id") or info.get("channel") or info.get("uploader")
    if platform == "tiktok":  # di TikTok, 'uploader' adalah username; uploader_id berupa angka
        author = info.get("uploader") or info.get("uploader_id")
    thumbs = info.get("thumbnails") or []
    thumb = info.get("thumbnail") or (thumbs[-1].get("url") if thumbs else None)
    tags = [t.lower() for t in info.get("tags") or [] if isinstance(t, str)]
    raw = {k: v for k, v in info.items()
           if k not in ("formats", "requested_formats", "automatic_captions", "subtitles",
                        "comments", "entries", "http_headers", "thumbnails", "heatmap",
                        "cookies", "requested_downloads")}
    return Item(
        platform=platform, type="video", id=info.get("id"),
        url=info.get("webpage_url") or info.get("url"),
        author=str(author).lstrip("@") if author else None,
        author_name=info.get("channel") or info.get("uploader"),
        title=info.get("title"), text=text,
        created_at=iso(info.get("timestamp") or info.get("upload_date")),
        likes=to_int(info.get("like_count")), comments=to_int(info.get("comment_count")),
        shares=to_int(info.get("repost_count")), views=to_int(info.get("view_count")),
        followers=to_int(info.get("channel_follower_count")), media=[thumb] if thumb else [],
        tags=list(dict.fromkeys(tags + hashtags(text))), source="ytdlp", raw=raw)
