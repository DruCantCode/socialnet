"""Ekstraksi metadata dari HTML yang Anda simpan sendiri dari browser (Ctrl+S)."""
from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .models import Item, hashtags, iso, to_int


class _Meta(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, list[str]] = {}
        self.ld: list[Any] = []
        self.canonical: str | None = None
        self.title = ""
        self._buf: list[str] | None = None
        self._tag = ""

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "meta" and a.get("content"):
            key = (a.get("property") or a.get("name") or "").lower()
            if key:
                self.meta.setdefault(key, []).append(a["content"])
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonical = a.get("href")
        elif (tag == "title" and not self.title) or (
                tag == "script" and a.get("type", "").lower() == "application/ld+json"):
            self._buf, self._tag = [], tag

    def handle_data(self, data):
        if self._buf is not None:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if self._buf is None or tag != self._tag:
            return
        text, self._buf = "".join(self._buf).strip(), None
        if tag == "title":
            self.title = text
            return
        try:
            data = json.loads(text)
        except ValueError:
            return
        for d in data if isinstance(data, list) else [data]:
            if isinstance(d, dict):
                graph = d.get("@graph")
                self.ld.extend(x for x in (graph if isinstance(graph, list) else [d])
                               if isinstance(x, dict))


_TYPES = {"socialmediaposting": "post", "article": "post", "blogposting": "post",
          "newsarticle": "post", "discussionforumposting": "post", "videoobject": "video",
          "profilepage": "profile", "person": "profile", "organization": "profile"}
_COUNTS = {"like": "likes", "comment": "comments", "share": "shares", "watch": "views",
           "view": "views", "follow": "followers"}


def parse_html(html: str, url: str | None = None) -> Item:
    from .client import detect_platform
    p = _Meta()
    p.feed(html)
    p.close()

    def og(*keys):
        return next((p.meta[k][0] for k in keys if p.meta.get(k)), None)

    ld = next((d for d in p.ld if _ld_type(d)), {})
    entity = ld.get("mainEntity") if isinstance(ld.get("mainEntity"), dict) else {}
    link = url or og("og:url") or p.canonical or _text(ld.get("url"))
    author = ld.get("author") or ld.get("creator")
    author = author[0] if isinstance(author, list) and author else author
    author = author if isinstance(author, dict) else {"name": author}
    text = _text(ld.get("articleBody") or ld.get("text") or ld.get("description")) or og(
        "og:description", "description", "twitter:description")
    og_type = og("og:type") or ""
    kind = _ld_type(ld) or ("video" if "video" in og_type else
                            "profile" if "profile" in og_type else "post")
    counts: dict[str, int | None] = {"comments": to_int(ld.get("commentCount"))}
    stats = ld.get("interactionStatistic") or entity.get("interactionStatistic") or []
    for s in stats if isinstance(stats, list) else [stats]:
        if not isinstance(s, dict):
            continue
        t = s.get("interactionType")
        name = str(t.get("@type") if isinstance(t, dict) else t).lower()
        for word, col in _COUNTS.items():
            if word in name:
                counts[col] = to_int(s.get("userInteractionCount"))
                break
    return Item(
        platform=detect_platform(link) or "web", type=kind, url=link,
        author=_text(author.get("alternateName") or entity.get("alternateName")),
        author_name=_text(author.get("name") or entity.get("name")),
        title=og("og:title", "twitter:title") or _text(ld.get("headline")) or p.title or None,
        text=text,
        created_at=iso(_text(ld.get("datePublished") or ld.get("uploadDate"))
                       or og("article:published_time")),
        media=list(dict.fromkeys(p.meta.get("og:video", []) + p.meta.get("og:image", []))),
        tags=hashtags(text), source="html", raw={"meta": p.meta, "json_ld": p.ld}, **counts)


def parse_file(path: str | Path, url: str | None = None) -> Item:
    return parse_html(Path(path).read_text(encoding="utf-8", errors="replace"), url)


def _ld_type(d: dict) -> str | None:
    t = d.get("@type")
    return next((_TYPES[x.lower()] for x in (t if isinstance(t, list) else [t])
                 if isinstance(x, str) and x.lower() in _TYPES), None)


def _text(v: Any) -> str | None:
    return v if isinstance(v, str) and v else None
